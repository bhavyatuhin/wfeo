# Savar rainfall and river-stage acquisition workflow

**Status:** agency catalogues checked; no underlying hydrological observations have been acquired and no request has been submitted.

## 1. Confirmed catalogue leads

The BWDB Hydroinformatics & Flood Forecasting Circle publishes separate availability catalogues for rainfall, manual water level, real-time water level and discharge. The current Savar-area leads are recorded in `data/reference/savar_bwdb_station_availability.csv`.

| Product | Station | River / variable | Catalogue coverage | Key caveat |
|---|---|---|---|---|
| Manual rainfall | CL31 Savar | Rainfall | 1962-04-01 to 2026-09-30 | Catalogue does not state sub-daily resolution or completeness |
| Manual water level | SW69 Savar | Dhaleswari | 1945-04-01 to 2026-09-30 | Manual and real-time catalogue coordinates differ |
| Manual water level | SW14.5 Nayarahat | Bangshi | 1964-04-01 to 2026-09-30 | Real-time entry is named Noarhat and has different coordinates |
| Real-time water level | SW69 Savar | Dhaleswari | 2022-10-12 to 2026-10-16 | Separate catalogue record; do not merge without identity confirmation |
| Real-time water level | SW14.5 Noarhat | Bangshi | 2022-10-12 to 2023-08-17 | Coverage ends earlier than the manual catalogue |
| Manual discharge | SW14.5 Nayarhat | Bangshi | 1979-08-17 to 2026-09-21 | Ask for rating curves and measurement metadata |

These are catalogue availability ranges, not downloaded observations, and the date ranges do not prove that every day or hour is present. The BWDB catalogue includes missing-data-year information; obtain that matrix before selecting event windows.

## 2. Priority request sequence

1. **BWDB CL31 Savar rainfall:** request daily rainfall for the selected event periods and ask whether hourly or other sub-daily data exist. Daily data alone may be too coarse to resolve storm timing and intensity for event-scale runoff analysis.
2. **BWDB SW69 Savar / Dhaleswari:** request manual and real-time water-level records, preferably 3-hourly where available, plus station identity, gauge zero, vertical datum, benchmark history, missing-data years and the manual/real-time coordinate reconciliation.
3. **BWDB SW14.5 Nayarahat/Noarhat / Bangshi:** request water level and discharge records, station identity reconciliation, missing-data years, rating curves, cross-section/survey references and discharge measurement metadata.
4. **BMD independent rainfall cross-check:** use the official Climate Data Portal to identify available stations and variables around Savar, then request daily/3-hourly data or finer resolution where available. Ask BMD to clarify historical-period eligibility because the portal's note says “Apply only for 3 months before from current date”; do not interpret this ambiguous wording as confirmed access to older periods.

## 3. Published request and rate information

- BWDB's hydrology portal lists manual and real-time surface-water water level, rainfall and discharge availability, online data requests, data rates and sample data. The published rate page lists 3-hourly water level at Tk 500 per station-year, daily high-low tidal water level at Tk 400 per station-year, and daily rainfall at Tk 200 per station-year. Confirm current rates, any taxes, missing-data handling and the exact product before budgeting.
- BMD's portal provides a climate/weather data-purchase workflow with data type, basis, time period, variables, station selection, purpose, scenario, resolution and statistics. It states a minimum delivery time of five working days or more. The published rate table lists a 15% VAT/TAX note. Confirm current charges, historical eligibility and permissions before submitting a request.
- BMD's terms state that use, distribution, dissemination and publication are restricted to the stated purpose. Obtain explicit written permission for the project's intended use and for any public release of derived or source data.

## 4. Required request contents

For each selected station and event window, request:

- Original records, exact units, time basis, timestamp timezone and timestamp convention.
- Sampling/aggregation interval and whether each value is instantaneous, interval accumulation, daily total, gauge stage or discharge.
- Station ID, official name, coordinates, elevation, datum, gauge zero and operating/relocation history.
- Missing-data years, quality flags, corrections, duplicate handling and instrument calibration/maintenance history.
- For stage/discharge: gauge datum conversion, benchmark ties, rating curves, rating-curve validity dates, discharge measurements and cross-section references.
- Citation, research-use, redistribution and publication terms.
- Machine-readable format and data dictionary.

## 5. Ingestion and scientific guardrails

- Store the agency catalogue snapshot separately from raw observations.
- Preserve each agency product and station identity; never merge manual and real-time records solely because the station ID matches.
- Keep Savar and Bhayli data in separate study-area namespaces.
- Preserve original units, timestamps, source file, source URL, retrieval date, license/terms and SHA-256 digest.
- Do not turn daily rainfall into hourly intensity by dividing by 24 unless the provider explicitly confirms the required temporal interpretation.
- Do not treat river stage as local flood depth, road-surface water depth or drainage level.
- Do not infer discharge from stage without an applicable, time-valid rating curve.
- No rainfall-runoff or inundation model is activated by catalogue availability alone.

## 6. Submission status

This is a prepared acquisition workflow. No BMD or BWDB request has been submitted, no payment has been made and no new observations have been downloaded. External requests should be sent through an appropriate institution or supervising adult with authority to accept the data terms.
