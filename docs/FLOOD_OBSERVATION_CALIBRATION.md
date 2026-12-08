# Road-flood observations and local calibration gate

**Status:** Pipeline implemented; no local calibration data are included and no local coefficient is activated.

## 1. What counts as an observation

The input is a CSV of timestamped observations attached to an exact road-segment identifier. Each record preserves:
- event and study-area IDs; OSM way/edge or agency road-segment ID;
- ISO-8601 observation time with an explicit UTC offset;
- WGS84 coordinates and horizontal accuracy;
- standing-water depth (mm), optional min/max range, measurement method and reference surface;
- flow velocity (m/s) and direction (degrees clockwise from true north), when measured safely;
- observed speed (km/h), vehicle class, road passability, road surface and road class;
- evidence class, verification status, source ID and optional train/validation split.

Use the blank schema at `data/templates/road_flood_observations_template.csv`. Keep source records immutable; create a new version for corrections. Do not put inferred or interpolated measurements into fields that imply direct observation.

## 2. Evidence separation

Only verified `field_observed` or traceable `agency_record` rows with a source ID, measurement method, measured depth, observed speed, vehicle class, road-segment ID, event ID and explicit dataset split can enter the depth-speed calibration set.

Media reports, OSM tags, DEM flow accumulation, rainfall grids, river-stage gauges and satellite classifications may provide context or event screening. They are not road-surface depth/speed pairs and are excluded from coefficient fitting. River stage at BWDB SW69 is a receiving-water boundary-condition series, not a street-depth sensor.

## 3. Run the audit

From the repository root:

```bash
python scripts/flood_observation_pipeline.py \
  --input data/templates/road_flood_observations_template.csv \
  --output reports/flood_observation_audit.json
```

To attempt calibration after observations are added:

```bash
python scripts/flood_observation_pipeline.py \
  --input data/field/road_flood_observations.csv \
  --output reports/flood_observation_calibration.json \
  --calibrate
```

The pipeline validates timestamps, coordinates, units/ranges, controlled categories, duplicate IDs and required provenance. Invalid rows block the calibration attempt.

## 4. Calibration and independent validation gate

The initial conservative gate requires:
- at least 30 verified paired depth/speed training records;
- at least 10 verified paired holdout records;
- training records from at least 3 distinct flood events;
- at least 1 independent validation event;
- no event overlap between training and validation;
- at least 3 distinct training depth values;
- one study area per calibration run (Savar and Bhayli are never pooled);
- one vehicle class per calibration run (cars, buses and heavy vehicles are never pooled).

The script fits a quadratic depth-to-speed candidate using training records only, then evaluates MAE, RMSE and R² on the event-separated holdout set. It also reports the published Pregnolato et al. (2017) curve's holdout metrics for comparison. A candidate is labelled validated only when its holdout RMSE is lower than the literature baseline and the curve is non-increasing across the observed training-depth range.

This is an initial engineering gate, not a universal statistical sufficiency claim. Before adoption, inspect sample distribution, repeated measurements, road/vehicle clustering, measurement uncertainty, temporal dependence, residuals and subgroup performance. Prefer event-level and road-segment-level holdouts; do not split near-duplicate readings from one event across train and validation.

**No fitted curve is automatically activated.** A human scientific review and a separately documented model-version change are required. Flow velocity is audited as an observed variable but is not yet fitted into a passability equation. A future velocity-dependent model needs safe field measurements and defensible vehicle-specific evidence.

## 5. Field measurement safety and quality

Do not enter floodwater, stand in moving water, open manholes, enter culverts or approach traffic lanes to collect measurements. Use measurements obtained from safe dry positions, approved agency sensors, or trained survey teams following local safety procedures. If a value cannot be measured safely, leave it blank and record why. Record the instrument, calibration/check date, measurement uncertainty and observer/source metadata in the accompanying field log.

## 6. Current data-source leads

- **Savar:** BWDB hydrology portal publishes a data-availability register listing station SW69 (Savar, Dhaleswari River) with historical water-level coverage. Request the finest available timestamps and full datum/quality metadata. This is river-stage context only; it cannot calibrate street depth or road speed.
- **Bhayli:** Existing project evidence identifies area-level waterlogging and field-investigation candidates, but not measured road depth, velocity or vehicle speeds. Gujarat rainfall telemetry and IDF data can characterize rainfall forcing; they are not substitutes for road observations.
- **Satellite:** Copernicus GFM / Sentinel-1 can provide event-time inundation screening with quality flags and acquisition times. Urban non-detection and overpass gaps mean absence from a map is not proof of dry roads.

## 7. Scientific chain still required

The defensible next chain is:

1. quality-controlled, timestamped rainfall at appropriate gauges / radar / gridded products;
2. catchment and imperviousness representation plus surveyed drains, culverts, inlets, outfalls, pumps and boundary levels;
3. calibrated runoff, drainage and surface-inundation model with event-level calibration and independent event validation;
4. road-segment depth, velocity and passability observations matched by time and location;
5. vehicle-class-specific speed/passability response with uncertainty;
6. network travel-time, facility accessibility and population-impact recalculation.

Until each link is independently supported, rainfall must not be converted directly into road depth or a binary road closure.

## References and data portals

- Pregnolato et al. (2017), *The impact of flooding on road transport: A depth-disruption function*, DOI: https://doi.org/10.1016/j.trd.2017.06.020
- Bangladesh Water Development Board hydrology portal: https://hydrology.bwdb.gov.bd/
- BWDB water-level availability register: https://hydrology.bwdb.gov.bd/includes/water_level_data_available_print.php
- Copernicus Global Flood Monitoring access and documentation: https://global-flood.emergency.copernicus.eu/
