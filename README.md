# Reproducible SARS-CoV-2 BLASTN Pipeline

## Aim
This Level 3 build turns the earlier manual NCBI BLASTN sequence search into a one-command pipeline. It reads the included 210-nt FASTA query, submits a remote BLASTN/megablast search against NCBI `nt`, waits for completion, keeps intermediate files, and writes a final hit summary.

## Requirements
- Python 3.9 or newer
- Internet access
- No third-party Python packages are required (Python standard library only)
- NCBI BLAST web service availability

## Run from a clean checkout
```bash
python3 scripts/run_pipeline.py
```

The script must be run from any directory; it locates files relative to itself. The search is live, so hit order and database contents can change over time. NCBI's public BLAST service may take several minutes to return results.

Optional: set an email address for NCBI contact information before running:
```bash
export NCBI_EMAIL="your-email@example.com"
python3 scripts/run_pipeline.py
```

## Parameters
All main search parameters are grouped at the top of `scripts/run_pipeline.py`: query path, NCBI endpoint, program, database, megablast setting, E-value, hit-list size, polling interval, and maximum wait time. Edit those values in one place.

## Pipeline stages and intermediate files
1. **Read input** — validates `query_sequence.fasta` and records the query ID and length.
2. **Submit search** — sends the FASTA query to NCBI BLAST and saves `results/submission_response.txt` plus `results/submission_metadata.json` (including the request ID and search parameters).
3. **Wait and retrieve** — checks the NCBI job status at intervals of at least 60 seconds; saves the last status in `results/blast_status.txt` and the returned tabular BLAST report in `results/blast_hits_raw.tsv`.
4. **Summarize** — parses the 12-column tabular report and writes `results/hit_summary.csv` with query coverage, plus `results/pipeline_report.txt`.

All generated intermediate and final files are kept in `results/` for inspection and reproducibility.

## Existing analysis and interpretation
The query is the first 210 nucleotides of the SARS-CoV-2 Wuhan-Hu-1 reference genome (RefSeq `NC_045512.2`). The previous manual BLAST result showed 100% identity and 100% query coverage for several records. This short conserved fragment can support a SARS-CoV-2 sequence match, but it cannot uniquely identify an isolate, geographic origin, or lineage. A fresh run may return a different hit order because the public database changes.

The original manual BLAST downloads are retained as `results/blast_hit_table.csv` and `results/blast_alignment.txt`; the new automated run writes separate files so the original evidence is not overwritten.

## Data source and API
- Query reference: https://www.ncbi.nlm.nih.gov/nuccore/NC_045512.2
- NCBI BLAST: https://blast.ncbi.nlm.nih.gov/Blast.cgi
- NCBI BLAST Common URL API documentation: https://blast.ncbi.nlm.nih.gov/doc/blast-help/urlapi.html

The pipeline makes one search submission and polls the resulting request ID no more frequently than once per minute, following NCBI's public-service guidance. This is intended for occasional student-scale runs, not bulk submissions.
