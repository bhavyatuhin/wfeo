# Ground observations and rainfall evidence acquisition

**Milestone status (2026-12-09):** schema and QA tooling are being added. No new gauge, road-depth, velocity or drainage-survey observations are claimed by this milestone. Empty templates are not data.

## 1. Evidence model

Keep these evidence streams distinct and link them only through an explicit event ID and documented time/location support:

| Evidence | Evidence class | Spatial/temporal support | Permitted use |
|---|---|---|---|
| Calibrated rain gauge / agency station record | `agency_gauge_record` | Point station; stated accumulation interval | Event rainfall forcing after station metadata and quality review |
| Trained field rain gauge reading | `field_gauge_observed` | Point station; explicit interval | Event rainfall forcing after instrument and observer QA |
| Radar pixel | `radar_estimate` | Native pixel and scan time | Spatial rainfall pattern / cross-check |
| Satellite rainfall grid | `satellite_estimate` | Native grid cell and product timestep | Regional event chronology / spatial cross-check |
| Reanalysis grid | `reanalysis_estimate` | Native grid cell and model timestep | Background context / cross-check |
| Media statement | `media_reported` | Described place and time window | Event discovery only; never gauge calibration |

A gridded value must retain its cell centre, grid resolution, product version, accumulation period and quality information. A point request that resolves to one coarse grid cell is one model/grid estimate, not multiple independent measurements. Never silently interpolate one station to the study polygon.

## 2. Rainfall data priorities

### Savar, Bangladesh

1. **Bangladesh Meteorological Department (BMD) station records** — request hourly or finer rainfall for stations with documented IDs, coordinates, instrument type, quality flags and accumulation convention. The BMD Climate Data Portal describes station/time-period selection and fees; check its current request-window restriction and reuse terms before relying on it: https://dataportal.bmd.gov.bd/
2. **Bangladesh Agricultural Research Council (BARC) climate portal** — daily rainfall is attributed to BMD; verify station names, coordinates, period coverage and download terms for the nearest relevant stations: https://barcapps.gov.bd/climate/rainfall
3. **BWDB / FFWC** — obtain rainfall and river-stage time series only for stations with verified hydrologic relevance. SW69 Savar is a tidal Dhaleswari river-stage gauge, not a rain gauge, drain sensor or road-depth observation: https://hydrology.bwdb.gov.bd/
4. **NASA GPM IMERG Final Run** — research-oriented half-hourly precipitation estimates on an approximately 0.1-degree grid; use the product's documented units and quality fields. This is far too coarse for street-level rainfall gradients and is not a rain-gauge observation: https://gpm.nasa.gov/data/imerg
5. **CHIRPS v3** — 0.05-degree gridded rainfall blending satellite infrared estimates and in-situ station inputs, with preliminary and final products. Its daily/pentad products are useful for event context and longer-term rainfall analysis, not sub-hourly convective intensity or street-scale forcing: https://www.chc.ucsb.edu/data/chirps3
6. **ERA5-Land** — hourly reanalysis at 0.1-degree resolution. Retain the exact grid cell and accumulation/de-accumulation convention; it is model/reanalysis precipitation, not a station measurement: https://confluence.ecmwf.int/pages/viewpage.action?pageId=699689224

The October 2023 Savar event register currently contains qualitative road-waterlogging reporting, regional Dhaka media-reported rainfall, and ECMWF IFS model output. The regional media totals overlap and are not Savar gauge observations. Keep those classifications unchanged until original station records are obtained.

### Bhayli, Vadodara, India

1. **Gujarat Surface Water and Groundwater Department (GSW-GW) hourly telemetry** — the repository already contains source downloads for 1991–2020 and 2021–2025 under `data/raw/rainfall/gujarat_sw_gw/`. The existing station quality audit is a starting point. For event use, retain the exact station, coordinates, local timestamp convention, duplicate/gap checks and source manifest. Do not select a station solely because it falls within an arbitrary radius.
2. **Vadodara Municipal Corporation rainfall sensors** — the municipal rainfall and water-level pages are acquisition leads, not yet a validated time series. Obtain stable station IDs, coordinates, sensor type, sampling/aggregation interval, quality flags, missing-value semantics and export provenance before ingesting: https://vmc.gov.in/RainFallLevelSensor.aspx and https://vmc.gov.in/WaterLevelSensor.aspx
3. **NASA GPM IMERG Final Run, CHIRPS v3 and ERA5-Land** — use as independent regional context and cross-checks with their native spatial/temporal support; do not substitute them for municipal or state gauge records.
4. **IIT Madras IDF data already in the repository** — design rainfall / intensity-duration-frequency information is not an observed event hyetograph. Keep design storms separate from measured historical event rainfall.

## 3. Road-surface and ground-level observations

The existing schema is `data/templates/road_flood_observations_template.csv`; its validator and independent-event calibration gate are in `scripts/flood_observation_pipeline.py`.

For each record, retain event ID, exact road-segment ID (including OSM way/edge identity), timestamp with UTC offset, GPS and horizontal accuracy, water depth and reference surface, depth range where appropriate, flow velocity/direction only when safely and reliably measured, observed vehicle class/speed, passability, road surface, method, evidence class, verification state and immutable source ID.

Use original agency incident logs, trained/authorized survey records and dated imagery with explicit evidence classes. Never infer a road depth from rainfall, a river gauge, a DEM, a media phrase or a satellite pixel. Do not infer a measured flow velocity from appearance.

**Safety and authority:** field measurements are for trained, authorized adults using approved procedures from safe locations. Never enter floodwater, stand in a live carriageway, approach fast-moving water, or attempt measurements during dangerous weather. A field campaign must be approved and supervised by the responsible institution. No observation is worth personal risk.

## 4. Drainage and vertical-control observations

Rainfall alone cannot predict ponding. The next hydraulic inputs must be authoritative, georeferenced and vertically referenced:
- surveyed catchment boundaries and sub-catchments;
- drain, inlet, manhole, culvert, bridge, outfall, pump and gate IDs and connectivity;
- invert, soffit, road crown and channel-bed levels with horizontal/vertical datum and survey accuracy;
- cross-sections, dimensions, material, condition, blockage and inspection date;
- pump duty points, operating rules, outages and receiving-water levels;
- road closure/opening times and observed flood duration.

Use `docs/DRAINAGE_DATA_ACQUISITION_PACKAGE.md` for the agency request specification. Distinguish proposed/tendered design from as-built, commissioned and currently maintained assets.

## 5. Rainfall QA pipeline

Run:

```bash
python scripts/rainfall_observation_pipeline.py \
  --input data/templates/rainfall_observations_template.csv \
  --output reports/rainfall_observation_audit.json
```

Add `--strict` to return a non-zero exit code when any row fails validation. The audit checks timezone-aware timestamps, positive accumulation intervals, coordinate ranges, non-negative rainfall, evidence/support compatibility, gridded-product resolution, quality labels and duplicate IDs. It does not calculate catchment-average rainfall or runoff.

## 6. Scientific chain and activation gates

The intended chain is:

1. quality-controlled gauge observations and native-support radar/satellite/reanalysis estimates;
2. rainfall bias/consistency assessment against independent station records;
3. surveyed catchments, imperviousness, terrain, drains and receiving-water boundary conditions;
4. rainfall-runoff and drainage/surface-storage model with explicit parameters and uncertainty;
5. event-calibrated inundation depth, duration and flow velocity against independent ground observations;
6. road-segment passability and vehicle-class-specific speed response calibrated/validated on separate events;
7. road-network travel time, facility accessibility and population impact.

No rainfall-to-depth conversion is activated in this milestone. No catchment runoff model, 1D/2D hydraulic model, local road-depth calibration or local velocity threshold is claimed. The existing Pregnolato depth-speed curve remains literature-transferred until local paired observations pass its independent-event gate.

## References

- NASA GPM IMERG: https://gpm.nasa.gov/data/imerg
- CHIRPS v3, UCSB Climate Hazards Center: https://www.chc.ucsb.edu/data/chirps3
- ERA5-Land hourly product guide, ECMWF/Copernicus: https://confluence.ecmwf.int/pages/viewpage.action?pageId=699689224
- BMD Climate Data Portal: https://dataportal.bmd.gov.bd/
- BARC rainfall portal (daily data attributed to BMD): https://barcapps.gov.bd/climate/rainfall
- BWDB Hydrology Portal: https://hydrology.bwdb.gov.bd/
- VMC rainfall sensor page: https://vmc.gov.in/RainFallLevelSensor.aspx
- VMC water-level sensor page: https://vmc.gov.in/WaterLevelSensor.aspx


## Event rainfall series

See `docs/EVENT_RAINFALL_SERIES_AND_CHAIN_GATES.md` for the source-separated event-interval builder, its no-gap-filling and overlap rules, and the staged rainfall-to-catchment-to-inundation-to-road-passability activation gates. The rainfall audit can optionally emit this series with `--event-series-output`; event forcing candidates are withheld whenever the source audit fails.


## Bhayli telemetry station QA v2

The legacy archive-wide temporal audit is retained for reproducibility, but its median-reduced duplicate series and hourly rolling summaries are exploratory only. Use `scripts/audit_bhayli_rainfall_quality.py` for conservative station-level screening. Version 2 detects duplicate timestamps and conflicting duplicate values across both source files, reports observed timestamp cadence, and flags missing, negative, unparsed and extreme records separately. It does not aggregate duplicate values, calculate rolling rainfall totals, infer timestamp timezone or accumulation semantics, or promote any station to forcing. See `docs/BHAYLI_TELEMETRY_STATION_QA_V2.md`.


## Provider-confirmed station metadata

Before using provider telemetry in an event series, capture the official station, instrument, timezone, timestamp convention, measurement quantity/units, sampling and accumulation intervals, missing/negative/duplicate semantics, quality flags, calibration and maintenance history, operating period, source terms and verification evidence. Use `data/templates/rainfall_station_metadata_template.csv` and validate it with `scripts/validate_rainfall_station_metadata.py`. A pass permits event-series review only; it never promotes a station to rainfall forcing. See `docs/RAINFALL_STATION_METADATA_GATE.md`.


## Savar agency acquisition

Savar-area BWDB catalogue leads and the request workflow are recorded in `data/reference/savar_bwdb_station_availability.csv` and `docs/SAVAR_RAINFALL_AND_RIVER_STAGE_ACQUISITION.md`. These are availability metadata only; the raw observations, missing-data matrices, station identity, datum, and quality flags still require agency confirmation. No BMD/BWDB request has been submitted.
