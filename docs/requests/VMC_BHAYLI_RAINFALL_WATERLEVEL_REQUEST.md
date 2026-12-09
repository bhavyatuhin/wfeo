# Data request — Bhayli rainfall, water-level and road-flood records

**Purpose:** Obtain original municipal observations and incident records for Bhayli, Vadodara, with station and road-level spatial metadata.

## Requested scope

Please provide historical records for Bhayli and adjacent municipal areas for:
- The 2019 monsoon waterlogging events referenced in local planning / reporting records.
- July–September 2024 and July–September 2026 monsoon periods, including any documented Bhayli waterlogging response.
- Any other event windows for which VMC has timestamped, georeferenced records.

Please identify relevant rainfall and water-level sensors before supplying the series. We specifically need to know whether each water-level sensor measures a river, canal, drain, pond, underpass or road-side location.

## Required rainfall sensor fields

- Stable station/sensor ID, station name, coordinates, elevation and operating dates.
- Instrument type, sampling interval, units and accumulation convention.
- Original timestamp, timezone, clock convention and any aggregation/resampling.
- Quality flags, missing-value codes, calibration/maintenance records, sensor outages and corrections.
- Raw or quality-controlled status, data licence, citation and publication permissions.

## Required water-level / flood incident fields

- Sensor/incident ID, exact coordinates and the measured feature (drain, canal, waterbody, underpass or road surface).
- Measurement units, vertical datum/zero, sensor type, sampling interval, quality flags and calibration.
- For road-surface observations: road name and segment/chainage, timestamp, depth and reference surface, duration, passability, vehicle restrictions, closure/opening time and verification source.
- Incident log, response/pump deployment times, photographs or video with original capture time and location metadata, where release is permitted.
- For drainage assets: asset ID, as-built status, invert/cover levels, cross-section, connectivity, condition and inspection date.

## Important distinctions

A drain or pond level is not a road-surface water depth. A rainfall sensor does not measure inundation. A media report or pump deployment can identify an event but does not establish a measured road depth or flow velocity.

Please distinguish proposed/tendered works from completed, commissioned and currently maintained assets. We will not infer a road depth or velocity from rainfall, a nearby sensor or a photograph without a documented measurement method.

## Access points

- VMC rainfall sensor page: https://vmc.gov.in/RainFallLevelSensor.aspx
- VMC water-level sensor page: https://vmc.gov.in/WaterLevelSensor.aspx
- VMC Drainage Department: https://vmc.gov.in/DrainageProject.aspx

## Draft message

Subject: Research data request — Bhayli rainfall and waterlogging observations

Dear Vadodara Municipal Corporation,

We are undertaking a research study of flood-related road accessibility in Bhayli. We request guidance on obtaining historical rainfall-sensor and water-level records, along with timestamped road-waterlogging and road-closure incident logs for the event periods listed above.

Could you provide stable sensor IDs, coordinates, sensor type, units, timestamp/timezone conventions, sampling intervals, quality flags, datum information for water-level sensors, and data-use permissions? For any road-surface records, we would appreciate road-segment location, measured depth, observation time, duration, passability and closure/opening times.

Please also advise whether the records can be released as CSV/GeoJSON and whether a formal institutional request is required.

Sincerely,

[Research team / institution]
[Supervising adult / institutional contact]
[Contact email]
