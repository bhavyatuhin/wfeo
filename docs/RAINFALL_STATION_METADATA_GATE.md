# Provider-confirmed rainfall station metadata gate

**Purpose:** capture the authoritative station and measurement semantics required before a provider telemetry series can enter event-series review.

The blank CSV at `data/templates/rainfall_station_metadata_template.csv` is a schema only. It contains no station metadata and must not be treated as a completed record.

## Validate a provider response

```bash
python scripts/validate_rainfall_station_metadata.py \
  --input data/field/rainfall_station_metadata.csv \
  --output reports/rainfall_station_metadata_audit.json \
  --strict
```

The validator requires official station identity and coordinates, IANA timezone, timestamp convention, measurement quantity and units, nominal sample interval, missing/negative/duplicate semantics, quality-flag definition, sensor type and model, calibration and maintenance references, operating period and relocation history, source/version and citation terms, verification identity/time and a traceable evidence reference. An `other` measurement quantity requires a provider definition.

Conditional rules:
- `interval_accumulation` requires a positive explicit accumulation interval.
- `cumulative_counter` requires provider-confirmed counter reset behaviour.
- `verified_at` must include a UTC offset.
- Station IDs are unique within each study area; Savar and Bhayli remain separate.
- `source_url` must be an absolute HTTP(S) URL.

## What a pass means

A pass means **metadata ready for event-series review only**. It does not validate individual rainfall records, event completeness, calibration, spatial representativeness or catchment forcing. The validator always reports zero forcing candidates. Separate event-specific data QA and independent cross-checks remain mandatory.

## Current Bhayli provider questions

The full-archive audit screened 126,222 records across 80 station-location identities within 100 km. It found 16 stations with duplicate timestamp rows and conflicting values, 37 negative records across 13 stations, and 52,375 records above the 100 mm review trigger across 44 stations. 79 of 80 stations did not meet the provisional hourly-cadence screen.

- Padra_1: 3,573/4,164 records exceed the review trigger; median 496.3 mm, maximum 496.8 mm; only 71.7% of timestamp intervals fall in the 45–75 minute band.
- Vadodara_1: no records exceed the review trigger, but only 50.46% of intervals fall in the 45–75 minute band and the record is sparse across its full date span.
- Anklav_1: nine records exceed the review trigger; maximum 893 mm; only 58.49% of intervals fall in the 45–75 minute band.

These are source-record diagnostics, not conclusions about sensor failure or physical rainfall. The provider must explain output quantity, units, accumulation convention, clock/timezone, cadence, duplicates, negative values, quality flags and instrument history. No candidate station is currently accepted as event forcing.

## Submission status

This is a prepared research request and metadata schema only. No provider request has been submitted. Any external request should be sent through an appropriate institution or supervising adult with the necessary authority and contact details.
