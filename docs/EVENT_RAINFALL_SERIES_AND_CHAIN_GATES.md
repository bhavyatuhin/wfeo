# Event rainfall series and evidence-chain gates

**Purpose:** turn validated, timestamped rainfall records into auditable event intervals without manufacturing missing values or implying that rainfall directly measures inundation.

## Build the event series

Run from the repository root:

```bash
python scripts/rainfall_observation_pipeline.py \
  --input data/field/rainfall_observations.csv \
  --output reports/rainfall_observation_audit.json \
  --event-series-output reports/event_rainfall_series.json \
  --strict
```

The event-series builder groups records by study area, event, station/grid-cell identity, evidence class, measurement type, source, product and version. It never merges Savar with Bhayli, one station with another, or a gauge with a gridded product.

For each interval it reports the original accumulation, exact UTC interval, duration and mean interval intensity (mm/hour). This is a unit conversion over the recorded interval, not temporal disaggregation. Gaps remain gaps; missing values are not zero-filled. Any temporal gap or overlapping accumulation window blocks a series from being marked as a forcing candidate until the source is reviewed and a complete event series is available.

Only `field_gauge_observed` and `agency_gauge_record` records with `quality_status=good` and non-overlapping intervals can pass the software QA gate. A pass means **candidate rainfall forcing**, not accepted hydrologic input. Station metadata, sensor semantics, clock convention, calibration history, event relevance, source permissions and independent cross-checks still require scientific review. Satellite, radar, reanalysis and media records remain context-only in this stage.

The observation timestamp must lie within its declared accumulation interval. For an explicitly missing observation, set `quality_status=missing` and leave `rainfall_mm` blank. Never encode missing rainfall as zero.

## Evidence chain: stage gates

| Stage | Required evidence | Gate output | What is not inferred |
|---|---|---|---|
| A. Rainfall event | QA-passed point-gauge intervals or native-support gridded context | Event/station series with provenance and gaps | No catchment-average rainfall from a single point |
| B. Catchment forcing | Independently surveyed catchment boundary, station representativeness assessment, time support | Documented rainfall-to-catchment association | No automatic nearest-station assignment |
| C. Drainage response | Georeferenced drainage topology, dimensions, invert levels, condition, pump/outfall operation and receiving-water boundary levels | Parameterized runoff/drainage model inputs | No runoff coefficient or capacity invented from OSM tags |
| D. Inundation | Event-specific observed water levels/depths, timing, vertical datum and independent event validation | Calibrated depth/duration estimates with uncertainty | Rainfall and river stage are not road-surface depth |
| E. Road passability | Timestamped road-segment depth, velocity where measured, passability, vehicle class/speed and source verification | Segment-specific passability response with validation status | No closure inferred from rainfall, satellite pixels or a nearby gauge |
| F. Network impact | Validated segment states and road graph version | Route, facility and population impacts | No operational recommendation from an unvalidated scenario |

## Current study-area blockers

### Savar

- Verified local BMD point-rainfall event series has not yet been acquired.
- BWDB SW69 is Dhaleswari river-stage context only; it is not a rain gauge or road-depth observation.
- No independently surveyed catchment/drainage vertical-control dataset or timestamped road-depth/passability series is yet available in the repository.
- October 2023 regional media rainfall and ECMWF model context remain separately classified; neither is relabelled as a Savar gauge observation.

### Bhayli

- Genuine Gujarat SW-GW telemetry is archived, but station-specific duplicate timestamps, negative readings, gaps and extreme values require provider clarification and station-level QA before event forcing.
- Padra_1, Vadodara_1 and Anklav_1 remain proximity candidates, not automatically selected representative gauges.
- VMC rainfall/water-level sensor pages are acquisition leads; validated timestamped exports and metadata have not been acquired.
- No independently verified road-depth/velocity/passability observations are available for local hydraulic or road-response calibration.

## Scientific activation policy

The event series is a rainfall evidence product only. It does not execute a rainfall-runoff model, 1D/2D hydraulic model, flood-depth inference, road passability classification or network closure. Those stages must be implemented and activated only after their independent input evidence and validation gates pass. Savar and Bhayli must be calibrated and reported independently.

A QA report should retain original source IDs and URLs, product/version, retrieval manifest/checksum, exact accumulation interval, station coordinates and quality flags. Corrected provider data should be stored as a new immutable source version rather than overwriting the original download.
