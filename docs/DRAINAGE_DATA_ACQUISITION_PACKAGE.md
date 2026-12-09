# Drainage and flood-access data acquisition package

**R-ACCESS — WFEO 2027 Challenge 4**  
**Prepared:** 2026-12-08  
**Purpose:** Obtain authoritative, georeferenced drainage and flood-access evidence for the two independent study areas: Bhayli, Vadodara, India, and Savar, Bangladesh.

## 1. Why this request is necessary

The current open-data layers are useful for screening, but they do not contain a verified municipal stormwater asset inventory. OpenStreetMap hydrography is a mapped-context layer, not a substitute for municipal drain records. The DEM and terrain-derived flow paths cannot reveal buried drains, inlet locations, invert elevations, culvert dimensions, blockages or actual outfall connectivity.

Two official-source leads have been identified:

### Vadodara / Bhayli

Vadodara Municipal Corporation's city assessment describes a citywide stormwater system, including 199 km of stormwater drains, 97 km of underground piped drainage, five major natural *kaans* and 19 lakes. The same page contains older population references (2001 census and projections to 2011), so these figures are **legacy citywide context only**, not a current Bhayli asset inventory. It also notes that some lake-feeding drains were damaged or blocked at the time of the assessment.

Official source: https://vmc.gov.in/development_plant.aspx/pdf/Annoucement/MyCity/Pdfuvmc/Nearbyplaces.aspx

VMC exposes links for Drainage Projects, Storm Water Drainage, Ward Engineering Wing, a contact directory and RTI. The public pages inspected did not provide a machine-readable Bhayli drainage GIS or a current downloadable asset register. The linked rainfall and water-level pages did not expose a usable station time-series table in the pages inspected.

### Savar / Bangladesh

DWASA's **May 2016 Stormwater Drainage Master Plan for Dhaka City** explicitly includes a Savar drainage-management zone. The report identifies Savar (SVR) as approximately 218.31 km² with 50 sub-catchments and 20 proposed projects; named localities include Kashimpur, Ashulia, Savar Paurashava and Banagram. The report states that separate zone GIS maps are in **Annex-K**, and its contents identify separate volumes for detailed basin maps and khal cross-sections (Annex-B) and zone-wise maps/calculations (Annex-K). Proposed project details are in Annex-J.

Official report (DWASA, May 2016):  
https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-dwasa/2024/12/aa79c87dbcba401fa98d6350b9f8041e.pdf

**Important:** This is a 2016 master plan. Its proposed projects must not be treated as built assets. We need the separate Annex-B/Annex-K volumes and current as-built/implementation status, then spatially intersect the zone data with the R-ACCESS Savar study boundary.

## 2. Exact spatial extents to include

Request the study area plus at least a 2 km external buffer so upstream channels, downstream outfalls and road crossings are not cut off.

| Study | Project centre | Project CRS | Request extent |
|---|---|---|---|
| Bhayli, Vadodara | 22.29052 N, 73.12697 E | EPSG:32643 | Project-defined 14 km² circle + 2 km buffer |
| Savar, Bangladesh | 23.84713 N, 90.25718 E | EPSG:32646 | Project-defined 14 km² circle + 2 km buffer |

These are project analysis boundaries, not official administrative or drainage-catchment boundaries.

## 3. Minimum datasets requested

Request existing, proposed, under-construction and decommissioned assets as separate status classes.

### A. Drainage network

- Stormwater drain centre-lines and polygons, separated by open channel, covered drain, pipe, box culvert, roadside drain, natural channel/khal/kaans and other asset types.
- Drain/inlet/manhole/outfall IDs and upstream/downstream connectivity.
- Material, cross-section shape, internal width, height or diameter, length, invert level at each end, cover/crown level, bed level, slope, flow direction and design capacity where recorded.
- Asset condition, inspection date, sedimentation/blockage status, maintenance history and responsible agency.
- Catchment/sub-catchment boundaries and the asset-to-catchment relationship.

### B. Hydraulic and cross-drainage structures

- Culverts, bridges, cross-drainage structures, sluice gates, weirs, pumps, pumping stations, outfalls and retention/detention ponds.
- Structure opening dimensions, number of barrels, invert and soffit levels, headwall/wingwall details, material, condition and inspection date.
- Pump duty point/capacity, operating levels, gate operation rules and recorded outages where applicable.
- Any surveyed cross-sections of khals, channels, natural drains or receiving rivers.

### C. Terrain and survey control

- Benchmarks and temporary benchmarks, horizontal and vertical datum, geoid model if used, survey date and accuracy.
- Spot levels, road crown/kerb levels, drain inverts, channel bed levels and culvert inlet/outlet levels.
- Original survey control and cross-section data supporting the drainage master plan.

### D. Rainfall, water level and flood events

- Rain-gauge and water-level station IDs, coordinates, datum, sensor type, sampling interval, quality flags and full available time series.
- Recorded rainfall totals and water levels for the study area and upstream/downstream receiving channels.
- Waterlogging/flood incident logs with coordinates, date/time, observed depth, duration, affected roads, photographs and response actions.
- Verified road closures, crossing failures and emergency access disruption records.

### E. Project and operations records

- As-built drawings, approved construction drawings, completion/commissioning records and GIS asset registers.
- Project status: proposed, tendered, under construction, completed, operational, rehabilitated or decommissioned.
- Maintenance schedules, cleaning records, blockage reports and recent inspection sheets.
- Design rainfall/return period and model assumptions associated with each proposed or existing asset.

## 4. Preferred formats and metadata

Preferred delivery order:

1. GeoPackage (.gpkg) with separate layers and a documented CRS.
2. Shapefile or GeoJSON with a complete projection definition and field dictionary.
3. DWG/DXF with coordinate-system information and the control points needed to georeference it.
4. Original PDF drawings and maps at full resolution, plus the corresponding GIS/CAD if available.
5. CSV/XLSX time series with station metadata, timestamps, time zone and quality flags.

For every dataset, request: custodian, source/creation date, last update, survey date, coordinate reference system, vertical datum, positional/vertical accuracy, completeness, field definitions, licence/usage permission and whether the layer represents as-built or proposed infrastructure.

Do not accept a screenshot or an unreferenced map image as the only representation of a drainage network.

## 5. Request template — Vadodara Municipal Corporation

**Subject:** Research data request — Bhayli stormwater drainage GIS, culverts, outfalls and flood-access records

To the Executive Engineer / responsible officer, Storm Water Drainage and Ward Engineering Wing, Vadodara Municipal Corporation,

We are conducting an engineering research project on transport resilience and access to essential services during urban waterlogging in the Bhayli area of Vadodara. We request access, for research use, to the available georeferenced stormwater drainage and flood-access records covering the attached project boundary and a 2 km surrounding buffer.

In particular, we request:
- Existing stormwater drain, natural channel/kaan, culvert, inlet, manhole, outfall, pump, gate and retention-pond GIS layers.
- Asset IDs, dimensions, material, invert/bed levels, flow direction, design capacity, condition and last inspection/maintenance date where recorded.
- As-built and approved design drawings, drain/culvert cross-sections and survey benchmarks/vertical datum.
- Available rainfall and water-level station metadata/time series, waterlogging incident logs and verified road-closure records.
- A distinction between existing, proposed, under-construction and decommissioned infrastructure.

GeoPackage or Shapefile is preferred, with CRS and metadata. If digital GIS is unavailable, georeferenced CAD/PDF drawings and the relevant ward/asset register references would still be helpful.

Please also advise the correct data custodian, any data-use conditions and the process for obtaining these records through VMC's public-information/RTI channel if required.

Thank you.

## 6. Request template — DWASA / Savar Zone (SVR)

**Subject:** Research data request — Savar (SVR) stormwater master-plan GIS, Annex-B/Annex-K and current as-built records

To the responsible officer, Dhaka Water Supply and Sewerage Authority (DWASA), Stormwater Drainage / Master Plan records,

We are conducting a research project on flood-related transport resilience and access to essential services in the Savar area. We located DWASA's May 2016 *Stormwater Drainage Master Plan for Dhaka City*, which identifies Savar (SVR) as a drainage zone with 50 sub-catchments and 20 proposed projects.

We request:
- The separate **Annex-K zone-wise GIS maps and calculations** for Savar (SVR).
- **Annex-B detailed basin maps and khal cross-sections** relevant to Savar and Ashulia.
- Annex-J Savar project identification, prioritisation and estimated-cost schedules.
- The existing drainage-network, flood-control structure, catchment/sub-catchment, khal, outfall, retention-area and pump/gate layers underlying the 2016 plan.
- Survey benchmarks, horizontal/vertical datum, cross-section surveys and invert/bed levels.
- Current implementation/as-built status for each proposed project, including completed works, updated alignments, dimensions, commissioning dates and present operating/maintenance status.
- Available rainfall/water-level station records, flood/waterlogging incident records and verified road-closure/crossing disruption logs for Savar Paurashava, Ashulia and the surrounding study area.

Please provide the original georeferenced GIS/CAD files where available, not only the report figures. We understand that the 2016 report describes proposed interventions; we will not treat those proposals as existing infrastructure without updated completion/as-built evidence.

If some records are held by Savar Municipality, RAJUK, BWDB or another agency, please identify the relevant custodian or transfer/request process.

Thank you.

## 7. Parallel request — Savar Municipality, RAJUK and BWDB

DWASA's 2016 plan is a strong starting point, but local tertiary roadside drains and current operations may be held by other agencies. Request:
- Savar Municipality: ward-level roadside drain, culvert and waterlogging/road-closure records.
- RAJUK: development-plan drainage reservations, lowlands, retention areas, land-use changes and approved development drainage plans.
- BWDB: river/khal water levels, flood-control embankments, sluice gates, regulator/pump assets, gauge records and surveyed cross-sections.
- DPHE/local utilities where relevant: only separate sanitary/sewerage networks from stormwater drains; do not merge them without verified hydraulic connectivity.

## 8. Intake and quality-control checklist

When a response arrives:

- [ ] Save the original files unchanged and record SHA-256 checksums.
- [ ] Record the custodian, date received, licence/permission and metadata.
- [ ] Confirm horizontal CRS and vertical datum before transformation.
- [ ] Distinguish as-built from proposed and historical layers.
- [ ] Check geometry validity, duplicate IDs, disconnected endpoints and missing attributes.
- [ ] Check whether asset dimensions/inverts are measured or design assumptions.
- [ ] Compare mapped drains/outfalls with field observations and recent imagery.
- [ ] Keep stormwater, sanitary sewerage and natural channels as separate asset classes.
- [ ] Preserve the original source files; create cleaned derivatives with a documented processing script.
- [ ] Do not use a proposed project, unverified OSM line or DEM flow path as a confirmed municipal drain.

## 9. Current evidence boundary

Until authoritative records and field checks are received, the project may use OSM waterways/waterbodies, DEM-derived terrain and catchment screening as **contextual evidence only**. They do not establish municipal drainage connectivity, pipe dimensions, invert levels, hydraulic capacity, blockage, outfall operation or road flood depth.


## Vertical control and road-link evidence QA

Use `data/templates/vertical_control_points_template.csv` and `scripts/validate_vertical_control.py` to establish the provenance of benchmarks before comparing drainage inverts, road levels or water-surface elevations. The drainage and road-crossing templates now carry control-point IDs, named datum, accuracy, instrument/calibration, operator and independent-review fields. The validator performs no datum transformation.

The flood and road-observation templates now preserve a stable `road_segment_id`, `road_network_version`, matching method, offset distance and confidence separately from the original reported location. Never match by road name alone or silently snap a report point. See `docs/VERTICAL_CONTROL_AND_SURVEY_QA.md`.
