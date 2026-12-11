# Bhayli Census crosswalk integrity audit

The Census 2011 catalog identity for Bhayli (OG) Ward 26 is recorded in
`data/validation/bhayli_census_2011_ward_crosswalk.csv`. This validator makes
that record machine-checkable while keeping catalog metadata separate from
actual workbook extraction.

Run from the repository root:

```bash
uv run --project backend python scripts/audit_bhayli_census_crosswalk.py \
  --crosswalk-csv data/validation/bhayli_census_2011_ward_crosswalk.csv \
  --output data/processed/bhayli/census_2011_crosswalk_audit
```

The audit enforces the exact catalog identifiers and a single-record crosswalk.
Population or household values are rejected unless the original workbook is
marked archived, a 64-character SHA-256 is recorded, and the status explicitly
says `verified_official_workbook_extraction`. If male and female totals are
both supplied, their sum must equal the total population.

A passing audit is only a structural integrity check. It does not authenticate
the workbook, prove the extracted row, or establish that the historical ward
matches the project's study circle. Those remain separate evidence gates.
