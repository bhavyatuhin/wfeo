# Metadata and quality clarification request — Gujarat hourly rainfall telemetry

**Purpose:** obtain authoritative station and measurement metadata for the Gujarat SW-GW hourly rainfall telemetry archived in this repository.

**Submission status:** prepared draft only; no request has been sent.

## Candidate stations for review

Distances are straight-line from the Bhayli study centre. Proximity does not establish hydrologic representativeness.

| Station | District | Coordinates | Distance | Records in 2021–2025 extract | QA findings |
|---|---|---:|---:|---:|---|
| Padra_1 | Vadodara | 22.240933 N, 73.085284 E | 6.986 km | 4,164 | 3,573 records above 100 mm review trigger; median 496.3 mm, maximum 496.8 mm; 71.7% of intervals in 45–75 minute band |
| Vadodara_1 | Vadodara | 22.300000 N, 73.250000 E | 12.701 km | 546 | No values above 100 mm review trigger; median 1.5 mm, maximum 54.5 mm; 50.46% of intervals in 45–75 minute band; sparse temporal coverage |
| Anklav_1 | Anand | 22.2950351 N, 72.9985711 E | 13.220 km | 731 | Nine records above 100 mm review trigger; median 1.5 mm, maximum 893 mm; 58.49% of intervals in 45–75 minute band |

The full 100 km screen covered 126,222 records across 80 station-location identities. It found duplicate timestamp rows at 16 stations, conflicting values in all 16 affected stations, 37 negative records across 13 stations, and 52,375 records above the 100 mm review trigger across 44 stations. 79 of 80 stations did not meet the provisional hourly-cadence screen.

**Interpretation:** the 100 mm threshold is a review trigger, not a physical impossibility limit or automatic correction. Timestamp spacing is not proof of the sensor accumulation interval. No cause is inferred for high values, negative values or duplicates. No station is currently accepted as rainfall forcing.

## Requested provider clarifications

For Padra_1, Vadodara_1 and Anklav_1, please provide:

1. Official station IDs, names, coordinates, elevation, operating periods and relocation history.
2. Sensor type, manufacturer/model, measurement principle, installation/maintenance history, calibration records and known outages.
3. Exact quantity represented by `Telemetry Hourly Rainfall (mm)`: interval accumulation, instantaneous intensity, cumulative counter, or another quantity.
4. Units, numeric scale, rounding, saturation/clipping limits, sentinel values and whether values around 496 mm or 893 mm can represent encoded status/counter values rather than interval rainfall.
5. Nominal sampling/reporting interval; whether timestamps mark interval start, interval end, observation time or server receipt time.
6. IANA timezone, clock handling, timestamp precision and expected cadence.
7. Accumulation window and reset behaviour, including missing intervals and delayed uploads.
8. Duplicate timestamp policy: retransmissions, revisions, multiple sensors or corrections. Please provide the canonical record rule without deleting original values.
9. Meaning of negative readings, missing-value codes, quality flags and provider-side corrections.
10. Data completeness information, citation requirements, research-use terms and redistribution/publication permissions.

For the wider archive, please also provide the station metadata catalogue and quality-control definitions for the 1991–2020 and 2021–2025 files.

## Existing source archive

National Water Data Portal dataset: https://nwdp.nwic.gov.in/dataset/rainfall-telemetry-hourly-gujarat-surface-water-groundwater-department

Exact download URLs, dates, sizes and SHA-256 digests are recorded in `data/raw/rainfall/gujarat_sw_gw/manifest.json`. The reproducible station QA workflow is `.github/workflows/bhayli-telemetry-station-qa.yml`.

## Draft message

Subject: Technical clarification request — Gujarat SW-GW rainfall telemetry station metadata and QA

Dear Gujarat Surface Water and Groundwater Department,

We are reviewing the published Gujarat SW-GW rainfall telemetry dataset for a research case study around Bhayli, Vadodara. We would appreciate the official metadata and measurement definitions for Padra_1, Vadodara_1 and Anklav_1, together with the wider station catalogue and quality-control documentation.

Our preliminary source-record audit found repeated timestamp conflicts, negative values and many unusually large values in the downloaded archive. We have not corrected or reclassified these records. We specifically need to understand whether the reported field is interval rainfall, an intensity, a cumulative counter or another telemetry quantity, and how timestamps, missing intervals, duplicates, negative values, counter resets and quality flags should be interpreted.

Could you please provide the relevant station metadata, sensor/instrument specifications, units and accumulation conventions, timestamp timezone/convention, quality-control definitions, calibration/maintenance history, and permitted research citation and redistribution terms?

Thank you for your assistance.

Sincerely,

[Research team / institution]
[Supervising adult / institutional contact]
[Contact email]
