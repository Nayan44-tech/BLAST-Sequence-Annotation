# SARS-CoV-2 Sequence Similarity Search and Annotation

## Aim
Search a public nucleotide database with a query sequence using NCBI BLASTN, save the search output, and interpret representative best matches.

## Query
- FASTA ID: `NC_045512.2_excerpt`
- Source: first 210 nucleotides of the SARS-CoV-2 Wuhan-Hu-1 reference genome (NCBI RefSeq accession NC_045512.2).
- Query length: 210 nt.
- Important limitation: this is a short excerpt, not the complete 29,903-nt reference genome.

## Search parameters recorded
- Tool: NCBI BLASTN
- Program shown in report: BLASTN
- Database shown in report: `nt` (Nucleotide collection)
- Search strategy selected on the BLAST page: highly similar sequences (megablast)
- Organism filter: none
- Query length: 210 nt
- BLAST request ID: `K4HWW99C014`
- Other parameters: left at NCBI defaults; not independently changed or recorded.

## Files
- `query_sequence.fasta`: query used for the search.
- `results/blast_hit_table.csv`: original NCBI BLAST hit table download.
- `results/blast_alignment.txt`: original NCBI BLAST text report and alignments.
- `annotation_table.csv`: annotation of eight representative top matches.

## Main results and interpretation
The leading hits have 100% query coverage, 100.00% identity, 210/210 matching bases, zero gaps, and an E-value of approximately 7.41e-103. The top records include SARS-CoV-2 sequences labelled as BA.2 and BA.5 clones, clinical/isolate records from different locations, and a synthetic construct.

These results strongly support that the query fragment matches SARS-CoV-2 nucleotide records. However, the query is only 210 nt long and the same fragment occurs in many records. Therefore, it cannot uniquely identify a particular isolate, geographic origin, or variant/lineage. A longer sequence, ideally the complete genome or informative variable regions, would be needed for lineage-level conclusions.

## How to reproduce
1. Open https://blast.ncbi.nlm.nih.gov/Blast.cgi
2. Choose Nucleotide BLAST (blastn).
3. Paste the contents of `query_sequence.fasta`.
4. Select the `nt` nucleotide database.
5. Choose highly similar sequences (megablast); leave the organism filter blank.
6. Submit the search.
7. Download the hit table as CSV and the full report as Text.
8. Compare the new output with the files in `results/` and update the annotation table if results change.

## Software and data source
- NCBI BLAST: https://blast.ncbi.nlm.nih.gov/Blast.cgi
- NCBI RefSeq query record: https://www.ncbi.nlm.nih.gov/nuccore/NC_045512.2
