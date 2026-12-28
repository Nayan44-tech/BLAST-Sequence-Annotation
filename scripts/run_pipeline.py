#!/usr/bin/env python3
"""Run a reproducible remote NCBI BLASTN search and summarize the hits.

Usage from the repository root:
    python3 scripts/run_pipeline.py

Only Python's standard library is required. The search itself needs internet access.
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# USER PARAMETERS: edit settings here, rather than inside the pipeline.
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
QUERY_FASTA = ROOT / "query_sequence.fasta"
RESULTS_DIR = ROOT / "results"
NCBI_URL = "https://blast.ncbi.nlm.nih.gov/Blast.cgi"
PROGRAM = "blastn"
DATABASE = "nt"
MEGABLAST = "on"
EXPECT_VALUE = "10"
HITLIST_SIZE = "50"
POLL_INTERVAL_SECONDS = 60  # NCBI guidance: do not poll a RID more often than once/minute.
MAX_WAIT_MINUTES = 60
TOOL_NAME = "blast_sequence_annotation_pipeline"
NCBI_EMAIL = os.environ.get("NCBI_EMAIL", "")  # Optional; recommended by NCBI for API users.

# Keep every major stage as a separate, inspectable intermediate file.
SUBMISSION_JSON = RESULTS_DIR / "submission_metadata.json"
RAW_STATUS_TXT = RESULTS_DIR / "blast_status.txt"
RAW_HITS_TSV = RESULTS_DIR / "blast_hits_raw.tsv"
SUMMARY_CSV = RESULTS_DIR / "hit_summary.csv"
RUN_REPORT = RESULTS_DIR / "pipeline_report.txt"

FIELDS = [
    "query_id", "subject_accession", "percent_identity", "alignment_length",
    "mismatches", "gap_opens", "query_start", "query_end", "subject_start",
    "subject_end", "evalue", "bit_score",
]


def request_ncbi(params: dict[str, str], *, timeout: int = 120) -> str:
    """Send one form-encoded request to the NCBI BLAST URL API."""
    payload = urllib.parse.urlencode(params).encode("utf-8")
    request = urllib.request.Request(
        NCBI_URL,
        data=payload,
        headers={
            "User-Agent": f"{TOOL_NAME}/1.0 (Python urllib)",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def read_fasta(path: Path) -> tuple[str, str]:
    if not path.is_file():
        raise FileNotFoundError(f"Query FASTA not found: {path}")
    lines = path.read_text(encoding="utf-8").splitlines()
    headers = [line[1:].strip() for line in lines if line.startswith(">")]
    sequence = "".join(line.strip() for line in lines if line and not line.startswith(">"))
    if len(headers) != 1:
        raise ValueError("Expected exactly one FASTA record with one header.")
    if not sequence or not re.fullmatch(r"[ACGTUNacgtun]+", sequence):
        raise ValueError("FASTA sequence is empty or contains unsupported characters.")
    return headers[0].split()[0], sequence.upper()


def parse_rid(response: str) -> tuple[str, int]:
    rid_match = re.search(r"\bRID\s*=\s*([A-Z0-9-]+)", response)
    rtoe_match = re.search(r"\bRTOE\s*=\s*(\d+)", response)
    if not rid_match:
        raise RuntimeError("NCBI did not return a BLAST request ID. Response saved for diagnosis.")
    return rid_match.group(1), int(rtoe_match.group(1)) if rtoe_match else 60


def save_metadata(data: dict) -> None:
    SUBMISSION_JSON.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def submit_search(fasta_text: str) -> tuple[str, int]:
    params = {
        "CMD": "Put", "PROGRAM": PROGRAM, "DATABASE": DATABASE,
        "QUERY": fasta_text, "MEGABLAST": MEGABLAST,
        "EXPECT": EXPECT_VALUE, "HITLIST_SIZE": HITLIST_SIZE,
        "TOOL": TOOL_NAME,
    }
    if NCBI_EMAIL:
        params["EMAIL"] = NCBI_EMAIL
    response = request_ncbi(params)
    (RESULTS_DIR / "submission_response.txt").write_text(response, encoding="utf-8")
    rid, estimated_seconds = parse_rid(response)
    metadata = {
        "rid": rid,
        "submitted_utc": datetime.now(timezone.utc).isoformat(),
        "program": PROGRAM,
        "database": DATABASE,
        "megablast": MEGABLAST,
        "expect_value": EXPECT_VALUE,
        "hitlist_size": HITLIST_SIZE,
        "query_fasta": QUERY_FASTA.name,
        "query_length_nt": len(read_fasta(QUERY_FASTA)[1]),
        "tool": TOOL_NAME,
    }
    save_metadata(metadata)
    return rid, estimated_seconds


def wait_for_results(rid: str, estimated_seconds: int) -> str:
    """Poll status at >=60-second intervals, then fetch tabular alignments."""
    deadline = time.monotonic() + MAX_WAIT_MINUTES * 60
    time.sleep(max(POLL_INTERVAL_SECONDS, estimated_seconds))
    while time.monotonic() < deadline:
        status = request_ncbi({"CMD": "Get", "FORMAT_OBJECT": "SearchInfo", "RID": rid})
        RAW_STATUS_TXT.write_text(status, encoding="utf-8")
        if "Status=WAITING" in status:
            time.sleep(POLL_INTERVAL_SECONDS)
            continue
        if "Status=FAILED" in status or "Status=UNKNOWN" in status:
            raise RuntimeError(f"NCBI BLAST job did not complete. See {RAW_STATUS_TXT.name}.")
        if "Status=READY" in status:
            if "ThereAreHits=yes" not in status:
                raise RuntimeError("BLAST completed, but no matching hits were reported.")
            break
        time.sleep(POLL_INTERVAL_SECONDS)
    else:
        raise TimeoutError(f"BLAST did not finish within {MAX_WAIT_MINUTES} minutes.")

    # Fetch the tabular report after the job is ready.
    return request_ncbi({
        "CMD": "Get", "RID": rid, "FORMAT_TYPE": "Text",
        "ALIGNMENT_VIEW": "Tabular", "DESCRIPTIONS": HITLIST_SIZE,
        "ALIGNMENTS": HITLIST_SIZE,
    })


def parse_tabular_hits(raw_text: str) -> list[dict[str, str]]:
    """Convert BLAST's standard 12-column tabular rows to named records."""
    rows: list[dict[str, str]] = []
    for line in raw_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        columns = line.split("\t")
        if len(columns) != 12:
            continue
        rows.append(dict(zip(FIELDS, columns)))
    return rows


def write_outputs(raw_text: str, rows: list[dict[str, str]], query_id: str, query_length: int) -> None:
    RAW_HITS_TSV.write_text(raw_text, encoding="utf-8")
    with SUMMARY_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS + ["query_coverage_percent"])
        writer.writeheader()
        for row in rows:
            out = dict(row)
            out["query_coverage_percent"] = f"{100 * int(row['alignment_length']) / query_length:.2f}"
            writer.writerow(out)

    top = rows[0] if rows else None
    report_lines = [
        "NCBI BLASTN pipeline report",
        f"Run completed (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"Query: {query_id}",
        f"Query length: {query_length} nt",
        f"Program/database: {PROGRAM}/{DATABASE}",
        f"Megablast: {MEGABLAST}",
        f"Hits parsed: {len(rows)}",
    ]
    if top:
        report_lines.extend([
            f"Top accession: {top['subject_accession']}",
            f"Top-hit identity: {top['percent_identity']}%",
            f"Top-hit alignment length: {top['alignment_length']} nt",
            f"Top-hit E-value: {top['evalue']}",
            "Interpretation: similarity supports a sequence match; a short fragment alone does not establish a unique isolate or lineage.",
        ])
    else:
        report_lines.append("No tabular hit rows were parsed.")
    RUN_REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    query_id, sequence = read_fasta(QUERY_FASTA)
    fasta_text = QUERY_FASTA.read_text(encoding="utf-8").strip()
    print(f"[1/4] Read query: {query_id} ({len(sequence)} nt)")
    print(f"[2/4] Submit {PROGRAM} search against {DATABASE}...")
    rid, estimated_seconds = submit_search(fasta_text)
    print(f"      NCBI request ID: {rid}; estimated wait: {estimated_seconds}s")
    print("[3/4] Wait for NCBI and retrieve tabular results...")
    raw_text = wait_for_results(rid, estimated_seconds)
    rows = parse_tabular_hits(raw_text)
    print(f"[4/4] Save intermediate files and summary ({len(rows)} hits)...")
    write_outputs(raw_text, rows, query_id, len(sequence))
    print("Pipeline finished. Main output: results/hit_summary.csv")
    print("Run report: results/pipeline_report.txt")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
