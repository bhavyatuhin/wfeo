# Bhayli Gujarat telemetry: conservative station QA v2

**Status:** station-level technical screening only. This workflow does not certify a gauge, event series, or rainfall forcing.

## Why v2 is necessary

The archived inventory identifies substantial duplicate timestamp counts and negative readings, while some nearby station records contain unusually large values. The previous audit used the median to collapse duplicate timestamps for rolling totals and assumed hourly bins. That is useful as an exploratory summary but can conceal conflicting source records and can create false hourly accumulation estimates when the provider's timestamp cadence or measurement semantics are unclear.

Version 2 therefore retains the raw record count and timestamps as supplied, audits duplicates without reducing them, and reports the observed timestamp cadence. It deliberately does not calculate rolling rainfall totals, sum records, infer a timezone, or promote a station to model forcing.

## Run

The source CSVs are stored with Git LFS. Ensure both LFS objects are hydrated before running:

```bash
python scripts/audit_bhayli_rainfall_quality.py
```

Optional screening radius and output directory:

```bash
python scripts/audit_bhayli_rainfall_quality.py --radius-km 100 \
  --output-dir data/processed/bhayli/engineering/rainfall_station_qa_v2
```

The output directory is immutable by default: the script refuses to overwrite an existing audit. Outputs are `station_qa.csv` and `audit_summary.json`.

## QA fields and interpretation

- Duplicate timestamp rows and duplicate groups with conflicting values are reported separately. No duplicate is averaged, median-reduced, or silently dropped.
- Timestamp interval counts and the share of intervals between 45 and 75 minutes describe observed cadence; they do not prove the sensor's accumulation window.
- Missing, negative, unparsed, and greater-than-100 mm records are separate review flags. The 100 mm threshold is a conservative investigation trigger, not a physical impossibility limit or automatic correction.
- Hourly-slot coverage is descriptive only. It is not instrument uptime and does not establish complete rainfall capture.
- Timestamp timezone and rainfall accumulation semantics remain explicitly unknown until the provider confirms them.
- All station-period files are grouped by station identity and coordinates before duplicate screening, so duplicates spanning the two downloaded source files are not hidden by file boundaries.

## Promotion gate

The audit always reports zero forcing candidates. A station can only be considered in a separately reviewed event-series workflow after obtaining provider-confirmed station ID and coordinates, sensor/instrument type, units, accumulation interval, timestamp timezone/clock convention, missing-value semantics, quality flags, calibration and maintenance history, and source terms. Event completeness, independent cross-checks, spatial representativeness, and Savar/Bhayli separation remain mandatory.

No rainfall-runoff, inundation, road-depth, or passability inference is produced by this audit.


## Reproducible full-archive execution

The GitHub Actions workflow `.github/workflows/bhayli-telemetry-station-qa.yml` checks out both Git LFS archives, verifies that the LFS pointers were hydrated, runs the v2 station audit, and publishes `station_qa.csv`, `station_identity_review.csv` and `audit_summary.json` as a 90-day workflow artifact. It runs when the audit script or source archives change on `main`, and it also supports manual execution with a configurable screening radius. This workflow does not commit or alter the raw archives.


## Full-archive run findings (2026-12-09)

Workflow run [48341621702](https://github.com/bhavyatuhin/wfeo/actions/runs/48341621702) successfully hydrated both source archives and generated artifact `bhayli-telemetry-station-qa-v2`.

The audit screened 126,222 records across 80 station-location identities within 100 km. It found 16 stations with duplicate timestamp rows (all 16 also have conflicting duplicate-value groups), 37 negative records across 13 stations, 52,375 records above the 100 mm review trigger across 44 stations, and 79 stations below the 90% hourly-cadence screen. No station was promoted to forcing.

Nearest-station results do not justify choosing a gauge by proximity: Padra_1 (6.986 km) has 3,573/4,164 records above the review trigger; Vadodara_1 (12.701 km) has no such extreme records but only 50.46% of timestamp intervals in the 45–75 minute band and sparse temporal coverage; Anklav_1 (13.220 km) has nine review-trigger records and a maximum of 893 mm. Provider-confirmed timestamp timezone, units, accumulation semantics and instrument metadata remain missing. See the Research Status section for the full station-by-station decision.


## Station-label coordinate reconciliation (2026-12-09)

The v2 audit now writes `station_identity_review.csv` alongside `station_qa.csv`. It flags a normalized station-name/district label when the source records contain more than one coordinate pair (rounded to six decimal places), and records the source files for review.

This is deliberately not an automatic station merge or relocation decision. The underlying station-location groups remain separate in `station_qa.csv`; coordinate variants require provider confirmation before they can be reconciled. A station label reused at multiple locations may represent relocation, a naming collision, metadata inconsistency or another provider convention. The review output does not decide which explanation is correct.
