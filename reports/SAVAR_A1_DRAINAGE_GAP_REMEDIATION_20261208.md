# Savar A1 — drainage and event-evidence remediation

**Updated:** 2026-12-08  
**Priority:** A1 — Savar, Bangladesh  
**Scope:** Improve the mapped drainage evidence pipeline and make the 6 October 2023 event evidence usable without overstating what it proves.

## 1. What the existing evidence actually says

The Savar hydrology extraction currently records 7 clipped OSM waterways (4 tagged river, 2 drain, 1 canal) and 84 waterbody features. The project has already documented that this is incomplete volunteered mapping, not a municipal stormwater asset register.

The terrain-derived Savar flow products use a 30 m Copernicus DEM and D8 routing. The four depression-conditioning scenarios are highly sensitive: at the 10 ha threshold, the number of contributing-area cells ranges from 181 (0.5 m fill) to 999 (unlimited fill). At 100 ha, the range is 99 to 383. The unlimited-fill maximum accumulation reaches 6,853 ha. These are model sensitivity diagnostics, not measured catchments or flood extents.

The transport-evidence summary reports 6 road features intersecting mapped waterways and 54 within 30 m of a mapped waterway. The direct intersection geometry length is 0 km. This is not evidence that 54 roads flood; the 30 m buffer is only a screening threshold. The 2023 reported N5 event landmark is about 1.16 km from the nearest mapped OSM waterway, so the existing OSM hydrography does not establish hydraulic connectivity to the reported event.

## 2. Engineering change committed

### Explicit drainage-candidate extraction

Updated `scripts/extract_waterways.py` to request additional OSM tags:

- `culvert`
- `tunnel`
- `man_made`
- `substance`
- `covered`

It now creates a separate `drainage_assets.geojson` layer for objects carrying explicit mapped evidence of:

- `waterway=drain` or `waterway=ditch`
- a positive `culvert=*` tag
- `tunnel=culvert`
- `man_made=pipeline` with a water, stormwater or rainwater substance

Each candidate receives a machine-readable candidate type and the exact OSM tags used for inclusion. This prevents an ordinary stream or canal from being silently relabelled as a storm drain.

The output is deliberately named **drainage candidates**, not a verified drainage inventory. It contains no assumed capacity, dimensions, invert, condition, ownership, blockage or connectivity. A missing feature still does not prove a physical drain is absent.

### Reproducibility and execution

- Removed the hard-coded Windows checkout path. The script now resolves the repository root from its own location.
- Added `--study savar|bhayli|both`, allowing A1 to run independently without forcing the Bhayli case to run first.
- Added unit tests for explicit drain, ditch, culvert, covered ditch, tunnel culvert, water pipeline, negative culvert tags and unrelated stream/gas-pipeline exclusions.
- Added `.github/workflows/savar-drainage-extraction.yml`. It hydrates Git LFS, installs the locked geospatial environment, runs Savar by default, and commits refreshed derived hydrography outputs. It can also be manually dispatched for either study or both.

**Execution status:** the code, tests and workflow are committed. The refreshed Savar `drainage_assets.geojson` and counts are not yet claimed as generated until the workflow completes successfully.

## 3. Event evidence made more precise

Added `data/raw/savar/event_evidence_2023.json` with three separately classified source records:

1. Dhaka Tribune's 6 October 2023 report: Savar/Ashulia waterlogging, drain overflow, N5 traffic disruption near the Mushroom Development Institute, and knee-deep water on Tongi–Ashulia–EPZ Road.
2. The Business Standard's report of 65 mm in Dhaka over the 24 hours ending 06:00 on 6 October, attributed to BMD.
3. The Business Standard's report of 80 mm in Dhaka over 18:00 on 5 October to 18:00 on 6 October, attributed to BMD.

The two rainfall accumulation windows overlap. They are not added together and neither value is assigned to Savar or to the N5 landmark. The knee-deep description applies to the Tongi–Ashulia–EPZ Road, not automatically to the N5 event point. These reports support event context, not a calibrated flood-depth model.

## 4. Remaining A1 blockers

| Gap | What is now available | What is still required |
|---|---|---|
| Municipal drainage assets | OSM explicit-tag candidate extraction | Municipal/as-built drain, culvert, outfall and pump records; field verification |
| Drainage connectivity | Mapped OSM lines and candidate culvert tags | Surveyed upstream/downstream links, invert levels, dimensions and outfall destination |
| River boundary condition | BWDB SW69 Savar metadata; tidal Dhaleswari station | Actual time-series readings for the event window, datum and quality flags |
| Event rainfall | Secondary reports of BMD Dhaka rainfall | Primary BMD station identity, coordinates and hourly/daily observations for Savar vicinity |
| Observed inundation | Media-reported event locations and road impacts | Event-date Sentinel-1 scenes and defensible change classification; local validation |
| Terrain | Copernicus GLO-30 and four conditioning sensitivities | FABDEM V1-2 comparison, plus survey/benchmark control for vertical accuracy |
| Road impact | OSM N5 stress test and 95 healthcare destinations | Verified road entrances, facility entrances, field-observed passability and network extension beyond boundary |

## 5. Next A1 work package

1. Retrieve and inspect the BWDB SW69 time series for 1–10 October 2023; do not use the station metadata as an observation.
2. Query Sentinel-1 acquisition coverage around Savar for 5–8 October 2023, then inspect pre-event references and classify only scenes with suitable acquisition timing and quality.
3. Acquire FABDEM V1-2 for the Savar tile and compare its elevation surface with the current Copernicus DEM on the same grid. Report elevation differences and flow-corridor stability; do not call either global DEM survey-grade.
4. Extend OSM extraction to a buffered area for context, while retaining the official project boundary for reported in-area statistics.
5. Turn the drainage asset register and flood incident template into a field survey protocol and keep every unverified asset flagged as such.

## 6. Source and licence notes

- OpenStreetMap: © OpenStreetMap contributors; ODbL 1.0. Preserve attribution and review database share-alike obligations for redistributed derived databases.
- BWDB: official Hydroinformatics & Flood Forecasting Circle station availability report and data portal. SW69 is marked tidal on the Dhaleswari River.
- NASA GPM IMERG V07B: 0.1° (~10 km) grid and 30-minute estimates; use for regional storm chronology, not street-scale rainfall.
- Copernicus DEM GLO-30: free global product; preserve the provider's required attribution statement.
- FABDEM V1-2: University of Bristol, CC BY-NC-SA 4.0. Check the non-commercial/share-alike terms against the competition's use and redistribution before committing tiles.

## 7. Acceptance criteria for closing this gap

- [ ] Savar extraction workflow completes and commits a non-empty or explicitly empty `drainage_assets.geojson` with summary counts.
- [ ] Tests pass in CI.
- [ ] Every candidate preserves the OSM object ID, version, geometry and inclusion tags.
- [ ] No candidate is labelled as surveyed, hydraulically connected or capacity-rated without separate evidence.
- [ ] BWDB time series is acquired or a documented formal data request is recorded.
- [ ] Sentinel-1 scene inventory records product IDs, acquisition timestamps, orbit/polarisation, processing level and exclusions before any flood map is published.
- [ ] DEM comparison is completed on a common grid and includes vertical-difference statistics and sensitivity diagnostics.


## 8. Agency-maintained drainage and road data leads

A review of the 2016 DWASA Stormwater Drainage Master Plan confirms a distinct Savar drainage-management zone (SVR) of 218.31 km², divided into 50 sub-catchments, with 20 proposed projects. The named zone localities include Savar Paurashava, Ashulia, Kashimpur and Banagram. The zone is much larger than the R-ACCESS candidate circle. The plan says its detailed basin/khal cross-section maps (Annex-B) and zone-wise maps/calculations (Annex-K) are supplied in separate volumes.

A 12 July 2024 report by The Business Standard stated that the 2016 master plan had not been implemented over the preceding eight years and that city corporations were preparing a new plan. This is secondary implementation-status reporting, not an asset audit, but it is a strong reason not to convert any proposed drain, pump, sluice gate, khal or retention area into an existing asset without as-built confirmation. A source summary and prohibited-inference rules are now committed at `data/raw/savar/dwasa_2016_savar_zone_master_plan_summary.json`.

LGED's public GIS portal explicitly offers Savar Upazila and layers for LGED/national roads, railway, embankments, waterbodies, health centres, community clinics, small rivers/khal and other infrastructure. Its road inventory panel exposes road ID/name/type, paved and unpaved length, construction and maintenance year, AADT and IRI. LGED's Road and Structure Database Management System describes georeferenced roads, bridges, culverts, condition, traffic and maintenance data. These are the highest-priority next data sources because they can independently cross-check OSM and road/structure attributes.

Two request specifications are now committed:
- `docs/requests/LGED_SAVAR_GIS_DATA_REQUEST.md` — request study-area-plus-buffer GIS layers, bridge/culvert attributes, source dates, geometry, accuracy and reuse conditions
- `docs/requests/BWDB_SW69_DATA_REQUEST.md` — request historical river-stage observations with datum, timestamps and QA flags

The LGED portal is publicly viewable, but bulk geometry export, exact data dates, accuracy and reuse terms still need verification. A selected-road Excel report is not equivalent to a full GIS layer. The project will not claim that these agency datasets are acquired until actual files, metadata and spatial coverage are received and audited.


## 9. Population-weighted essential-service access pipeline

A Savar-specific population-access workflow is now committed to close the gap between a road-closure scenario and the people potentially affected:

- A 2 km OSM road-network buffer is built around the project boundary, using a 3 km PBF acquisition bounding box.
- Complete OSM road geometries and original endpoint IDs are retained. This avoids clipping line geometries while leaving their original graph node IDs attached to the clipped endpoints.
- The buffered package includes road segments, road nodes, mapped healthcare facilities, waterways, waterbodies and a separate explicit-tag drainage-candidate layer.
- WorldPop Global2 R2025A constrained population (2025, 100 m, CC BY 4.0) is requested through the public API for the project polygon. Population cells are allocated by areal intersection fraction and normalized to the API's exact polygon total.
- Population cell centres are snapped to the nearest road node and shortest network distance to mapped healthcare facilities is compared before and after a hypothetical removal of the N5 event segment, OSM way 384957857.
- The analysis records network component diagnostics, facility snapping, population cell snapping, route reachability and detour distributions.

The workflow is .github/workflows/savar-population-weighted-access.yml. Tests cover weighted quantiles, removal of only the configured closure way, reverse multi-source routing, OSM node-coordinate discrepancies and explicit drainage-candidate classification.

**Execution is pending.** No Savar population total, raster, buffered network count or weighted access metric is reported as a result until the workflow succeeds. The 5 m node-coordinate quality gate and configured-way presence check are deliberate fail-closed safeguards. The closure remains hypothetical, and the resulting measure is network distance rather than travel time or verified healthcare service availability.


## 10. Sentinel-1 scene-catalogue inventory

A reproducible ASF DAAC query is committed in scripts/query_savar_sentinel1_catalog.py. It searches Sentinel-1 IW GRD scenes intersecting the Savar project polygon in three non-overlapping windows:

- Pre-event reference: 1 September–3 October 2023
- Event window: 4–9 October 2023
- Post-event reference: 10 October–9 November 2023

The script records scene names, acquisition start/stop, platform, beam mode, processing level, polarisation, orbit direction/path, footprint, file size, MD5 and catalogue URL when supplied. It preserves the exact simplified query WKT and source boundary metadata. Tests check polygon validity/closure and non-overlapping time windows. A workflow at .github/workflows/savar-sentinel1-catalog.yml runs the search and commits the inventory.

**No scene count is claimed yet.** The catalogue query must complete before selecting event/reference imagery. Scene footprint overlap does not guarantee useful coverage at the N5 event location. A scene's acquisition time must be compared with the reported event chronology, and any later flood mapping must address urban SAR layover, shadow, vegetation and smooth-surface ambiguity. The catalogue is not a flood map. ASF image download requires a free NASA Earthdata Login account and acceptance of its end-user licence.


## 11. Regional rainfall-context acquisition

A reproducible no-key Open-Meteo Historical Weather API query is committed in scripts/acquire_savar_rainfall_context.py. It requests hourly precipitation and rain from the ECMWF IFS historical model for 1–10 October 2023 at the Savar polygon centroid and four interior sample points. The returned model-grid centre coordinates are retained, so multiple requested points that resolve to the same ~9 km grid cell are not misrepresented as independent gauges. Hourly values and local-calendar daily sums are preserved.

Tests cover point placement inside the project boundary, daily aggregation and missing-hour counts. A workflow at .github/workflows/savar-rainfall-context.yml validates and commits the result.

**No rainfall values are claimed yet.** The workflow must complete first. ECMWF IFS is a model-based regional historical estimate, not a Savar or BMD gauge record. A ~9 km grid may cover most of the 14 km² study circle with only one cell. It is context for the event chronology, not a local IDF curve, design rainfall or hydraulic model input. Daily totals are not directly equated with the BMD-reported 24-hour windows until the hourly interval convention is checked.


## 12. Field validation protocol

A safe and reproducible A1 field protocol is committed at docs/SAVAR_A1_FIELD_VALIDATION_PROTOCOL.md, together with a blank flood incident schema at data/templates/flood_incident_template.csv. The protocol covers:

- Separate N5 and Tongi–Ashulia–EPZ event corridors.
- OSM drainage candidates, road/waterway intersections and candidate culverts/outfalls.
- Healthcare facility entrances and actual access roads.
- Evidence classes, GPS accuracy, timestamps, measurement methods, vertical datum, photo provenance, confidence and verification status.
- Safe survey rules: no entry into drains/culverts/confined spaces, no walking through floodwater, no unsafe traffic exposure and no collection of personal identifiers.

The existing data/templates/drainage_asset_register_template.csv remains the drainage-asset schema. The protocol and templates are not observations. No field survey, measured depth, verified culvert or observed road closure is claimed.


## 13. CI execution blocker

The Savar population workflow run 47901067305 was marked completed/startup_failure before a runner job was created. GitHub's run-jobs endpoint returned an empty job list, so there are no build/test logs to diagnose as code failures. A retry was rejected because the run cannot be retried. The Savar drainage workflow run 47900218047 remains queued. Therefore none of the new extraction, WorldPop, Sentinel-1 catalogue or rainfall-context outputs are claimed as generated. They remain committed reproducible pipelines pending GitHub Actions runner availability.


## 14. WARPO / NWRD and BDP2100 hydrology data pathway

A further official data pathway is now documented:

- WARPO's National Water Resources Database (NWRD) is a central water-resources GIS/time-series database with rainfall, water levels, discharge, river morphology, catchments and other station-based or location-based records.
- WARPO's published data-distribution procedure requires a formal request to the Director General, followed by a cost estimate and approval/payment. The published guidance says student project/thesis requests require a supervisor recommendation. External NWRD access is not assumed to be free or publicly downloadable.
- The Bangladesh Delta Plan 2100 Knowledge Portal publicly exposes thematic map layers including drainage map, flood zone, flood-prone area, embankment, waterbodies, rivers, roads, bridges and 2021 population. The native GIS files, layer dates, scale, accuracy and reuse rights still need confirmation.
- CEGIS's Comprehensive Resource Database exposes metadata, data explorer, statistical, model, survey and image-index resources and links to NWRD/BRIMS/BDP2100.

A detailed request is committed at docs/requests/WARPO_NWRD_BDP2100_SAVAR_DATA_REQUEST.md. It asks for native GIS/time-series files, source dates, CRS, accuracy, data-quality reports and a clear distinction between observed/surveyed, proposed and modelled features. This is an acquisition route, not a claim that those datasets are already integrated.


## 15. Exact CI status after code changes

The latest completed code CI run available during this audit is 47901719047 on commit eeeb6692:

- Backend Ruff lint: passed.
- Backend Ruff format check: failed because backend/tests/test_savar_population_access.py had three formatting differences.
- Backend pytest: skipped because the preceding lint/format step failed.
- Frontend typecheck, tests and production build: passed.

The reported formatting differences were corrected in commits 6cdc749, f410698, 3002a14 and b7a424e. The later Savar Sentinel-1, rainfall and WARPO documentation changes are also committed, but there is no subsequent completed CI run on the current HEAD. Do not call the backend test suite green yet.

Separately, Savar population workflow run 47901067305 ended at startup_failure before a job was created, and the Savar drainage extraction run 47900218047 remained queued at the time of the check. No data-acquisition output from these workflows is claimed as generated.


## 16. Critical correction: N5 closure scope and healthcare feature semantics

Inspection of the first successful population workflow artifact exposed a modelling defect that must be corrected before any impact number is used.

### The original closure was too broad

The first workflow run (47903376279, analysis revision 1) removed every graph edge with OSM way ID 384957857. In the current 2 km buffered Bangladesh OSM extract, that way spans approximately 5,244.95 m and is represented by many graph edges. The run removed 82 directed edges. It did **not** simulate the previously documented single 111.4 m N5 segment.

The resulting revision-1 values—including approximately 4,640 people newly disconnected in the graph—are withdrawn. They are not valid project findings and must not appear in competition claims.

The correct hypothetical closure is the exact edge:
- OSM way: 384957857
- From node: 5619406354
- To node: 2987573545
- Road reference: N5
- Current buffered-extract length: 111.4 m
- OSM tag: one-way yes

The backend disruption engine already identifies this segment using way ID plus the unordered endpoint pair. The population-access script is now aligned to the same exact-edge rule. Analysis revision 2 audits the segment before routing and the workflow requires exactly one directed edge and one physical segment to be removed, with a length within 1 m of 111.4 m.

### Healthcare feature count is not the same as network seed-node count

The revision-1 metrics also labelled 71 unique road-node seeds as 71 snapped healthcare facilities. That label was misleading: the buffered extraction contains 98 healthcare-related OSM features, and multiple features can snap to the same network node. The feature set includes pharmacies as well as hospitals, clinics, dentists and a laboratory.

Revision 2 now records each feature separately, classifies its OSM service type, records the nearest road-node ID and snap distance, and writes healthcare_feature_snap_diagnostics.csv. It distinguishes the number of healthcare-related features from the number of unique network seed nodes and reports snap-distance bands. The main nearest-service metric is explicitly described as access to healthcare-related OSM features, not guaranteed hospital access or healthcare capacity.

**Status:** the revision-2 code, config, tests and workflow validation are committed. The corrected population results are pending a new successful workflow run. The earlier revision-1 artifact remains available for provenance but is superseded and must not be used.
