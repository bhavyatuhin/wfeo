# Metadata and quality clarification request — Gujarat hourly rainfall telemetry

**Purpose:** Confirm station metadata and measurement semantics for the Gujarat SW-GW hourly rainfall telemetry already archived in this repository.

## Candidate stations for review

The existing repository station inventory identifies the following nearby candidate stations relative to the Bhayli study centre. These are proximity leads only; they are not assumed to be hydrologically representative.

| Station | District | Coordinates | Distance from Bhayli centre | Inventory records (2021–2025 extract) |
|---|---|---:|---:|---:|
| Padra_1 | Vadodara | 22.240933 N, 73.085284 E | 6.986 km | 4,164 |
| Vadodara_1 | Vadodara | 22.300000 N, 73.250000 E | 12.701 km | 546 |
| Anklav_1 | Anand | 22.2950351 N, 72.9985711 E | 13.220 km | 731 |

The source inventory includes extreme values and irregular/duplicate timestamps across the wider station set. These records require provider clarification and station-level QA before being used as event forcing. Do not interpret an inventory maximum as a validated rainfall intensity.

## Requested clarifications

- Confirm the station IDs, exact coordinates, elevation and operating periods.
- Define whether each value is an instantaneous intensity, interval accumulation, cumulative counter, or another telemetry quantity.
- Confirm nominal sampling/recording interval and why timestamps may occur at non-hour boundaries.
- Explain repeated timestamps, negative values, reset behaviour, missing values and any known sensor faults.
- Provide original quality flags, calibration/maintenance history, station relocations and data corrections.
- Confirm timezone and whether timestamps mark interval start, interval end or receipt time.
- Confirm the status of the 1991–2020 and 2021–2025 files, citation, redistribution and publication permissions.

## Existing source archive

National Water Data Portal dataset: https://nwdp.nwic.gov.in/dataset/rainfall-telemetry-hourly-gujarat-surface-water-groundwater-department

The exact download URLs, download dates, file sizes and SHA-256 digests are recorded in `data/raw/rainfall/gujarat_sw_gw/manifest.json`. The project has a station inventory and temporal-quality audit, but this does not replace the provider's instrument metadata or quality-control record.

## Draft message

Subject: Clarification request for Gujarat SW-GW hourly rainfall telemetry metadata

Dear Gujarat Surface Water and Groundwater Department,

We are using your published rainfall telemetry dataset for a research case study in Bhayli, Vadodara. We would appreciate confirmation of the metadata and measurement semantics for nearby stations Padra_1, Vadodara_1 and Anklav_1.

In particular, please clarify the nominal accumulation interval, timestamp convention, time zone, non-hour timestamp handling, duplicate records, negative values, counter resets, missing-value codes, quality flags, instrument calibration and station operating history. We would also appreciate confirmation of whether the values are interval rainfall accumulations or another telemetry measure, and the permitted research citation and redistribution terms.

Thank you for your assistance.

Sincerely,

[Research team / institution]
[Supervising adult / institutional contact]
[Contact email]
