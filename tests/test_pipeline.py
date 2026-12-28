import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_pipeline.py"
spec = importlib.util.spec_from_file_location("run_pipeline", SCRIPT)
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


class PipelineParsingTests(unittest.TestCase):
    def test_read_fasta(self):
        query_id, sequence = pipeline.read_fasta(pipeline.QUERY_FASTA)
        self.assertEqual(query_id, "NC_045512.2_excerpt")
        self.assertEqual(len(sequence), 210)

    def test_parse_tabular_hits(self):
        sample = (
            "# BLASTN 2.15.0+\n"
            "query_1\tSUBJECT.1\t99.500\t200\t1\t0\t1\t200\t5\t204\t1e-90\t350\n"
        )
        hits = pipeline.parse_tabular_hits(sample)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["subject_accession"], "SUBJECT.1")
        self.assertEqual(hits[0]["percent_identity"], "99.500")

    def test_parse_ignores_non_tabular_lines(self):
        self.assertEqual(pipeline.parse_tabular_hits("No hits found\n"), [])


if __name__ == "__main__":
    unittest.main()
