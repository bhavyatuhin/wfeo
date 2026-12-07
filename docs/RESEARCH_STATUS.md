# Research status and evidence register

Last updated: 2026-12-08  
Research-results revision audited: f51d39f (WP01 documentation corrections are recorded separately).

## 1. Scope and geography

This project maintains two independent working case studies:

| Study area | Centre (lat, lon) | Working area | Metric CRS | Boundary status |
|---|---:|---:|---|---|
| Savar, Bangladesh | 23.84713, 90.25718 | approx. 14 km² | EPSG:32646 | Project-defined circular candidate; pending visual/geographic validation |
| Bhayli, Vadodara, India | 22.29052, 73.12697 | approx. 14 km² | EPSG:32643 | Project-defined circular candidate; pending visual/geographic validation |

These circles are analytical study extents, not official municipal or administrative boundaries. Results must be attributed to the exact project boundary and not generalized to the whole city or district. Keep the two case studies separate unless a comparison method explicitly normalizes differences in data, scale and context.

## 2. Data committed

The repository contains the raw and processed inputs currently used by the project, including:

- OpenStreetMap regional extracts: Bangladesh and western India, including PBF/ZIP source packages and boundary-audit material.
- Copernicus DEM inputs for the two study areas and a wider Bhayli terrain mosaic.
- ESA WorldCover 2021 10 m source tile and a Bhayli clip.
- Gujarat State Water and Groundwater Department rainfall telemetry CSVs (1991–2020 and 2021–2025).
- IIT Madras IDF portal CSV captures and a normalized 54-record Bhayli IDF table.
- Processed terrain, slope, hydrology, flow accumulation, flow direction, fill-depth, sensitivity, road/facility context, candidate-site, network-accessibility and audit outputs for the two study areas.

Large assets are tracked through Git LFS. The full-data workflow hydrates the archive and verifies each working-tree object against the SHA-256 and declared size in its committed pointer. The successful full audit [47889302180](https://github.com/bhavyatuhin/wfeo/actions/runs/47889302180) verified 139/139 LFS objects (1,980,495,504 declared bytes) and hashed 160 ordinary data files across 299 tracked data files, with zero missing files or integrity mismatches. The current inventory and duplicate report are committed under reports/data_audit/.

## 3. Bhayli — strongest current engineering evidence

### Terrain and drainage screening

- A 15 km terrain mosaic is available in EPSG:32643 at 30 m resolution, with 100% valid coverage across its reported buffer grid.
- A D8 flow-direction and accumulation workflow was run with several depression-conditioning limits.
- The 15 km drainage analysis reports 129 cells at or above the 10 ha accumulation threshold in all four conditioning scenarios, and 667 cells in at least three of four scenarios.
- At the 100 ha threshold, no cells meet the threshold in all four scenarios; 130 meet it in at least three. The unlimited-fill scenario produces an extreme maximum accumulation and must not be treated as robust catchment evidence.
- The robust road-investigation screening outputs include 50 road-overlap records / about 784 m for the core 10 ha all-four-scenarios set, and 283 records / about 4,976 m for the persistent 10 ha three-of-four set. These are raster/road spatial overlaps, not field-confirmed hydraulic crossings.

The 30 m DSM cannot resolve roadside drains, culverts, kerbs, building-scale flow paths or road embankment levels. D8 flow routing and depression filling are screening methods, not a calibrated hydraulic model.

### Candidate investigation sites

The 30 m grouping-distance output contains 183 candidate groups (15 P1, 30 P2, 138 P3); 15 m and 60 m grouping outputs contain 214 and 166 groups respectively. Grouping is sensitive to the chosen distance and is restricted to the same OSM road ID.

Priority tiers describe persistence/threshold evidence in terrain-conditioning scenarios. They are not flood-risk probabilities or confirmed exposure classes. Candidate coordinates and nearby facilities are field-investigation leads only.

### Mapped ford and service-access scenario

One mapped OSM ford feature intersects a candidate residential road. A network test removed the ford's two directed edges as a **hypothetical closure**. Ten healthcare destinations remained reachable; all ten shortest routes became longer, with increases from approximately 109 m to 275 m in the tested network.

This demonstrates a conditional network detour effect for the mapped graph. It does not establish that the ford is a culvert, that it floods, that it was closed in a real event, or that emergency vehicles use the route. OSM topology and facility completeness remain limitations.

### Four-scenario candidate catchment delineation (2026-12-07)

The three leading P1 road-screening candidates now have upstream D8 catchment polygons delineated in all four existing depression-conditioning scenarios. The workflow uses the same 30 m EPSG:32643 grid and holds each outlet cell fixed across scenarios. Each representative candidate point was snapped to the nearest mapped road/flow-overlap cell meeting its cross-scenario persistence rule; snap distances were 14.8–20.3 m. The selected cells met either the 10 ha threshold in all four scenarios or the 100 ha threshold in at least three scenarios.

| Candidate | Road | 0.5 m fill | 1.0 m fill | 2.0 m fill | Unlimited fill | Median pairwise basin IoU |
|---|---|---:|---:|---:|---:|---:|
| BHY-30M-C29FA48608 | way:918117103 | 11.16 ha | 101.61 ha | 148.95 ha | 179.82 ha | 0.337 |
| BHY-30M-C6941365ED | way:371443349 | 0.63 ha | 540.36 ha | 719.91 ha | 6,239.61 ha | 0.044 |
| BHY-30M-37070D13C7 | way:927080317 | 1.53 ha | 538.20 ha | 717.75 ha | 6,237.09 ha | 0.045 |

None of the delineated basins touches the outer edge of the 15 km processing grid. This is only an edge-truncation screen; it does not prove that the DEM extent captures the full real-world watershed.

**Important cross-candidate result:** C6941365ED and C37070D13C7 delineate almost the same upstream area in the 1.0 m, 2.0 m and unlimited-fill scenarios. The C37070D13C7 basin is fully contained within the C6941365ED basin in those three scenarios (about 99.6%, 99.7% and 100% overlap respectively). They have no overlap in the 0.5 m scenario. C29FA48608 is separate from both in all four tested scenarios. These two nearby road candidates should therefore not be treated as independent catchments without further network/hydrologic review.

The result exposes strong conditioning sensitivity rather than establishing validated catchment areas. C694/C370 change from less than 2 ha under 0.5 m fill to roughly 538–720 ha under 1–2 m fill and over 6,200 ha under unlimited fill. Unlimited filling is clearly an extreme scenario for these outlets. Even the finite-fill scenarios do not agree closely enough to justify selecting one area as a design catchment. The polygons are simplified by 15 m for display; reported areas are calculated from original 30 m raster cells.

Reproducible outputs are in data/processed/bhayli/engineering/candidate_catchment_delineation_v2/: 12 scenario polygons, outlet points, per-scenario area checks, pairwise scenario IoU and cross-candidate overlap. The workflow is https://github.com/bhavyatuhin/wfeo/actions/runs/47842678217.

These remain terrain-derived D8 contributing areas, not surveyed watersheds, measured discharge, observed flood extent, confirmed drains or culverts, or evidence that a road floods. The next step is to investigate why the outlet routing changes so sharply with fill depth and verify the physical road/flow intersections before any runoff or design-discharge calculation.

### P1 outlet-local sensitivity diagnostic (2026-12-08)

A reproducible local diagnostic now runs against the actual four conditioning-scenario raster sets for the three priority Bhayli candidate outlets. The GitHub Actions workflow hydrates only the required LFS rasters, rejects unhydrated pointer stubs, compares the 30 m EPSG:32643 grids, runs the analysis and validates the exported three-feature GeoJSON.

The analysis compares D8 direction codes, contributing-area values, conditioned elevation and fill-depth distributions in a roughly 1 km × 1 km square window (500 m half-width) around each fixed outlet. It measures distances from each representative candidate point to the current OSM mapped waterway and waterbody context layers.

| Candidate | Outlet D8 code stable in all four scenarios? | Local valid-cell D8 code agreement across all four | Nearest mapped OSM waterway | Nearest mapped OSM waterbody |
|---|---:|---:|---:|---:|
| BHY-30M-C29FA48608 | No | 72.9% | 2,161.6 m | 790.8 m |
| BHY-30M-C6941365ED | No | 54.7% | 2,765.6 m | 448.7 m |
| BHY-30M-37070D13C7 | Yes | 56.0% | 2,978.3 m | 660.1 m |

The local agreement percentage is the fraction of valid cells whose D8 code is identical in all four conditioning scenarios. It is a numerical stability diagnostic, not a probability or validation of real flow. The single outlet code is not a sufficient stability test: 37070D13C7 has a stable outlet code but only 56.0% local agreement and a contributing-area range from 1.53 ha to about 6,237.1 ha. C6941365ED has an unstable outlet code, 54.7% local agreement and a contributing-area range from 0.63 ha to about 6,239.6 ha. C29FA48608 has the highest local agreement (72.9%) but its outlet code also changes; its contributing area ranges from 11.16 to 179.82 ha.

The OSM waterway context layer contains only one line feature; nearest mapped line distances exceed 2.1 km. Six mapped waterbody features are present in the 1 km context layer, with nearest distances of about 449–791 m. This indicates sparse mapped hydrography around the candidates; it does not establish absence of physical drains, buried channels or municipal assets.

The diagnostic outputs are committed in `data/processed/bhayli/engineering/p1_outlet_sensitivity_audit_v1/`; the method is `scripts/audit_bhayli_p1_outlet_sensitivity.py`, workflow `.github/workflows/bhayli-p1-outlet-sensitivity.yml`, and site-specific field protocol `docs/BHAYLI_P1_FIELD_VALIDATION_PROTOCOL.md`. These findings strengthen the case for a site survey and do not justify choosing a catchment area or calculating runoff yet.

### Bhayli road-topology correction and population-weighted access (2026-12-08)

The earlier clipped road GeoJSON retained original OSM `u/v` IDs after clipping segment geometries to the project circle. A separate endpoint audit found 12 node IDs with coordinate disagreement over 1 m; the maximum pairwise spread was 110.74 m. All discrepant endpoint observations lay on the approximately 2,111 m project boundary. For node 8581449428, two clipped endpoint positions were 110.74 m apart, while the original node point in the regional PBF is at 73.1312332° E, 22.3092553° N, about 9.76 m outside the circle. This confirms a boundary-clipping topology defect, not random coordinate noise.

The active Bhayli network has been rebuilt from `data/raw/osm_extracts/western-zone-latest.osm.pbf`. The extraction reads a 3 km acquisition bounding box and retains complete road segments intersecting a 2 km metric buffer; it does not clip line geometries to the study boundary. Results: 23,302 driving-road segments, 5,150 unique OSM ways, 20,533 source node points, 20,749 graph nodes, 41,828 directed edges, and 88 mapped healthcare/emergency features. The new graph has zero node IDs with endpoint spread over 1 m and a maximum measured spread of 0.00 m. The previous clipped road file is preserved; the Bhayli disruption API now uses the buffered network.

The 2025 WorldPop Global2 R2025A constrained raster (100 m, CC BY 4.0) was acquired for the exact project-defined Bhayli polygon. The API modelled population total is 73,123.52; 1,609 non-zero raster cells intersect the boundary. The population-weighted analysis snaps each populated cell to the nearest node in the buffered directed driving graph and compares nearest mapped healthcare-feature network distances before/after the hypothetical ford closure.

| Measure | Result |
|---|---:|
| Population with a baseline route to a mapped healthcare/emergency feature | 72,843.40 (99.62%) |
| Population with no route in the current OSM graph | 280.12 (0.38%) |
| Newly unreachable population under the hypothetical closure | 0 |
| Population with a longer nearest-healthcare network distance | 83.01 |
| Population with detour over 100 m / over 500 m | 54.30 / 0 |
| Population-weighted mean distance, baseline → closure | 922.77 m → 922.86 m |
| Population-weighted mean detour | 0.086 m |

The 280.12 population weight with no route is not evidence of actual inaccessibility. It is assigned to two weakly disconnected residential OSM components with no mapped healthcare node:
- OSM way 1305401271: residential, 5 nodes, 217.14 population weight, 3 cells; nearest healthcare-connected component 214.11 m away.
- OSM way 929704232: residential, 2 nodes, 62.98 population weight, 3 cells; nearest healthcare-connected component 1,112.02 m away.

The graph has 40 weakly connected components, only one of which contains mapped healthcare nodes. These two small residential stubs need field verification; do not add synthetic connecting links. The population-weighted 90th-percentile cell-to-driving-road snap distance is 67.86 m; about 2,397 modelled people are in cells more than 100 m from the nearest mapped driving-road node and about 60 are more than 250 m away. This is an OSM coverage/areal-allocation warning, not a measured household access distance.

The recomputed ford scenario uses 88 mapped features. Origin-to-facility routes: 87/88 reachable in baseline and after closure, 0 newly unreachable, 87 routes longer; positive detours 105.47–274.51 m. Facility-to-origin: 88/88 reachable, 0 newly unreachable, 88 routes longer; positive detours 108.80–274.51 m. The hypothetical closure removes two directed edges representing one 72.23 m physical OSM segment. This remains a network-distance stress test, not an observed flood closure, travel-time estimate or hydraulic assessment.

Detailed methods and limitations: `reports/BHAYLI_NETWORK_TOPOLOGY_REMEDIATION_20261208.md`. Current outputs:
- `data/processed/bhayli/transport_network/bhayli_osm_buffer_2km_inventory.json`
- `data/processed/bhayli/engineering/ford_network_accessibility_v2/analysis_summary.json`
- `data/processed/bhayli/engineering/population_weighted_access_v1/population_access_metrics.json`
- `data/manifests/worldpop_bhayli_2025_100m.json`

### Rainfall evidence

- The Gujarat telemetry series has substantial quality and temporal-coverage concerns. The nearest Padra_1 station is about 6.99 km away, but 85.8% of its 4,164 records are at or above 400 mm and the series has repeated values/cadence issues. It is rejected for design use pending source clarification.
- The IIT Madras IDF portal capture is for a point about 3.8 km southeast of the Bhayli project centre. It contains nine durations (1–72 h) and six return periods (2–100 years), with historical/lower/upper tables.
- The IDF portal capture is regional model output; its baseline period is not stated in the captured source notes. It is not a site-calibrated design storm, and no peak discharge should be claimed without validated catchments, time of concentration, runoff parameters and applicable local design standards.

## 4. Savar — current evidence

Savar has a project-defined candidate boundary, Copernicus DEM input, terrain/slope products, hydrology outputs, hydrology-conditioning sensitivity outputs and robustness rasters. Regional Bangladesh OSM data is stored in the repository.

Savar now has a first reproducible road-access stress test anchored to the 6 October 2023 N5 media-reported waterlogging location. The project inventory contains 5,930 road records, 5,467 network nodes, 95 mapped healthcare features, 118 essential features and seven mapped OSM waterway lines. These are mapped context layers, not a surveyed road/drainage register.

An official BWDB station-availability record identifies tidal Dhaleswari gauge SW69 (23.8403 N, 90.2439 E), about 1.55 km from the project centre and inside the project-defined circle. The availability report lists water-level observations from 1945-04-01 through 2026-09-30. Station metadata is committed at data/raw/savar/bwdb_sw69_savar_station.geojson and displayed on the map. The actual time series has not yet been acquired; river stage is boundary context, not local drain depth.

The Savar N5 network scenario removes one 111.08 m one-way OSM road segment (way 384957857) nearest the reported event landmark. The graph contains 5,537 nodes and 11,583 directed edges; one directed edge is removed. The landmark is 57.24 m from the selected segment and 59.88 m from its nearest endpoint. From the event-side endpoint, all 95 mapped healthcare features remain reachable and 30 routes become longer; median detour among affected routes is 322.77 m. In the reverse direction, 93 facilities can reach the event endpoint in the baseline graph and two are already unreachable; the closure causes no additional loss. The asymmetry follows the mapped one-way direction. This is a hypothetical full-segment closure, not an observed closure.

Facility snapping is a known uncertainty: median snap distance is 18.99 m, maximum 102.94 m, seven features are snapped over 50 m and one over 100 m. Polygon facilities use representative points, not verified public entrances. The event location is a landmark proxy, not event GPS. The route outputs are in data/processed/savar/network_resilience/n5_event_accessibility_v2/.

Savar still lacks an authoritative drain/culvert inventory, actual SW69 time series, georeferenced flood extent, verified road/bridge levels and population-weighted service-access analysis. A reusable FastAPI network disruption service now exposes GET /api/network/scenarios and POST /api/network/scenarios/{scenario_id}/run; both Savar and Bhayli real-data scenarios are covered by integration tests. The Operations browser panel still displays precomputed results and the backend is not yet deployed to production. Do not present the N5 scenario as field validation.

### A1 drainage and event-evidence remediation (2026-12-08)

The OSM hydrography extraction has been extended to create a separate `drainage_assets.geojson` candidate layer. The extractor now queries explicit `waterway=drain/ditch`, positive `culvert=*`, `tunnel=culvert`, and water/stormwater pipeline tags, preserving the source tags used to classify each candidate. It also resolves the repository root from the script location and supports `--study savar|bhayli|both`, so Savar can be rebuilt independently.

Unit tests were added for positive and negative tag cases. A GitHub Actions workflow (`.github/workflows/savar-drainage-extraction.yml`) now hydrates the source PBF, installs the locked geospatial environment, runs Savar by default and commits refreshed derived hydrography layers. The workflow run is [47900218047](https://github.com/bhavyatuhin/wfeo/actions/runs/47900218047); its execution must be checked before claiming that the new output has been generated. Until it succeeds, the existing seven OSM waterway lines and 84 waterbody features remain the last verified Savar hydrography counts.

A source-separated event evidence register is now committed at `data/raw/savar/event_evidence_2023.json`. It records the 6 October 2023 report of overflowing drains and N5 traffic disruption, separately from BMD-attributed rainfall reports for Dhaka. The 65 mm and 80 mm rainfall windows overlap and are not added; neither value is assigned to Savar or the N5 landmark. The knee-deep report applies to Tongi–Ashulia–EPZ Road, not the N5 point.

BWDB SW69 is confirmed as a tidal Dhaleswari river-stage station, but historical observations have not been acquired. The BWDB portal's published tariff lists 3-hourly water-level data at BDT 500 per station-year, tidal daily high-low at BDT 400 per station-year, and a BDT 200 registration fee; registration requires identity documentation. A focused request specification is committed at `docs/requests/BWDB_SW69_DATA_REQUEST.md`. No account has been created and no payment or data request has been submitted.

WARPO's National Water Resources Database (NWRD) is now identified as a further A1 source for station-based rainfall, river levels, discharge, river morphology, catchments and water-resource GIS/time series. Its public data-distribution guidance requires a formal application and cost estimate; published guidance says student project/thesis requests require a supervisor recommendation. The Bangladesh Delta Plan 2100 Knowledge Portal publicly exposes thematic layers including drainage map, flood zone, flood-prone area, embankment, waterbodies, roads, bridges and 2021 population, but native GIS download, layer dates, scale and reuse terms remain unverified. CEGIS's Comprehensive Resource Database is an additional metadata/survey-data lead. The request specification is docs/requests/WARPO_NWRD_BDP2100_SAVAR_DATA_REQUEST.md.

The 2016 DWASA Stormwater Drainage Master Plan identifies a separate Savar (SVR) drainage zone of 218.31 km², 50 sub-catchments and 20 proposed projects. The zone includes Savar Paurashava, Ashulia, Kashimpur and Banagram but is far larger than the R-ACCESS candidate circle. Its Annex-B basin/khal cross-section maps and Annex-K zone maps are separate volumes. A July 2024 report stated that the 2016 plan had not been implemented over the preceding eight years; proposed assets must therefore not be treated as built or operational without current as-built evidence. The source summary is data/raw/savar/dwasa_2016_savar_zone_master_plan_summary.json.

LGED's public GIS map provides Savar selection and layers including roads, embankments, waterbodies, small rivers/khal, health centres and community clinics; its road inventory exposes road IDs, road type, pavement, construction/maintenance year, AADT and IRI. LGED's RSDMS describes georeferenced roads, bridges, culverts, road condition and maintenance data. These are now the first A1 agency-data targets, ahead of paid BWDB time-series acquisition. Request specifications are committed at docs/requests/LGED_SAVAR_GIS_DATA_REQUEST.md and docs/requests/BWDB_SW69_DATA_REQUEST.md. Public portal visibility is not yet proof of bulk GIS download, positional accuracy or reuse rights.

### A1 population-weighted access pipeline (2026-12-08)

A Savar-specific buffered network and population-access pipeline is now committed:

- scripts/extract_savar_buffered_osm_network.py builds a 2 km network context from the Bangladesh OSM PBF, using a 3 km acquisition bounding box. It retains complete road-edge geometries and original OSM endpoint IDs rather than clipping each line at the study boundary. It exports road segments, nodes, healthcare facilities, waterways, waterbodies and a separate explicit-tag drainage-candidate layer.
- scripts/build_savar_population_weighted_access.py requests WorldPop Global2 R2025A constrained 2025 population at 100 m through the public API, allocates cell estimates by areal intersection with the project boundary, normalizes to the API boundary total, snaps cell centres to the nearest road node and compares population-weighted shortest network distance to mapped healthcare-related OSM features before/after the hypothetical removal of only the 111.4 m N5 graph segment between nodes 5619406354 and 2987573545 on way 384957857.
- The N5 removal remains a hypothetical stress test of one 111.4 m directed road segment, not an observed flood closure. The first successful run removed the entire 5.245 km OSM way and its metrics have been withdrawn; revision 2 now targets only the exact endpoint pair. A longer route is not evidence that residents lose healthcare access.
- The analysis configuration is data/manifests/savar_population_access_config.json. Unit tests cover weighted quantiles, N5 closure edge removal, reverse multi-source routing, node-coordinate disagreement and explicit drainage-tag classification.
- The workflow .github/workflows/savar-population-weighted-access.yml hydrates the Bangladesh PBF, rebuilds the network and drainage layer, acquires the WorldPop raster, validates hashes/counts/metrics and commits the results.

**Execution status:** code, configuration, tests and workflow are committed. The Savar 2 km layers, WorldPop raster and population-access metrics are not yet claimed as generated; they remain pending a successful workflow run. The script rejects endpoint-coordinate disagreement above 5 m and fails if the configured N5 segment is absent, rather than silently producing an incomplete closure comparison.

**CI execution blocker:** the Savar population workflow run 47901067305 was marked completed/startup_failure at runner startup (2026-12-07T19:32:48Z). GitHub returned no job records for the run, so there are no code/test logs to inspect; GitHub also rejected a retry because the run cannot be retried. The Savar drainage workflow run 47900218047 remains queued. This is not a passing or failing code test result. The derived data remain ungenerated until GitHub Actions can start jobs.

**Latest code CI audit:** run 47901719047 on commit eeeb6692 did start. Backend Ruff lint passed, but Ruff format check failed on backend/tests/test_savar_population_access.py; pytest was skipped because the lint/format step failed. The frontend typecheck, tests and build passed. The reported formatting differences have since been corrected in commits 6cdc749, f410698, 3002a14 and b7a424e, but no new CI run has yet confirmed the current HEAD. Therefore backend tests and all new A1 acquisition workflows remain unverified.

### A1 Sentinel-1 event-scene catalogue (2026-12-08)

A public ASF DAAC catalogue query is now scripted for three non-overlapping windows around the 6 October 2023 Savar event: 1 September–3 October (pre-event reference), 4–9 October (event window), and 10 October–9 November (post-event reference). It filters Sentinel-1 IW GRD products intersecting the Savar project polygon and records scene name, acquisition times, platform, polarisation, orbit direction/path, processing level, footprint, file size and checksums/URLs when supplied by the catalogue.

The query geometry is simplified slightly and the exact WKT is recorded with the result. Unit tests check that the WKT is valid/closed and that the temporal windows do not overlap. The workflow .github/workflows/savar-sentinel1-catalog.yml runs the query and commits the catalogue inventory.

**Execution status:** script, tests and workflow are committed; the catalogue response is not yet in the repository. Scene availability must be confirmed by the workflow before selecting a pre-event/event pair. Catalogue presence alone is not evidence of inundation. ASF search metadata is publicly queryable; imagery downloads require a free NASA Earthdata Login account and acceptance of ASF's end-user licence.

### A1 rainfall context pipeline (2026-12-08)

A no-key Open-Meteo Historical Weather API query is now scripted for ECMWF IFS hourly precipitation and rain from 1–10 October 2023. It samples the Savar polygon centroid and four interior points, records the actual model-grid coordinates returned by the API, retains the hourly arrays and calculates local-calendar daily totals. The model is approximately 9 km and may resolve the entire 14 km² project circle as one grid cell.

The script and tests are scripts/acquire_savar_rainfall_context.py and backend/tests/test_savar_rainfall_context.py. The workflow .github/workflows/savar-rainfall-context.yml acquires and commits the result.

**Execution status:** code, tests and workflow are committed; no rainfall value is reported until the API workflow succeeds. These values are model-based regional context, not BMD/Savar gauge observations, design rainfall or a substitute for the unavailable SW69 time series. Daily sums are not claimed to match the BMD 24-hour accumulation windows without verifying hourly interval semantics.

### A1 field-validation protocol and templates (2026-12-08)

A safe, evidence-classified field protocol is committed at docs/SAVAR_A1_FIELD_VALIDATION_PROTOCOL.md. It defines separate survey targets for the N5 and Tongi–Ashulia–EPZ corridors, OSM drainage candidates, road crossings and healthcare entrances; it distinguishes field observations, agency records, media reports, OSM tags and model-derived outputs; and it includes location accuracy, measurement uncertainty, photo provenance, safety and quality-control requirements. A blank flood incident template is committed at data/templates/flood_incident_template.csv, and the existing drainage asset register template remains the asset schema.

**No field survey has been conducted or claimed.** The protocol requires current observations to remain separate from retrospective 2023 claims, and it prohibits inferring drain connectivity, depth, closure duration or asset capacity from proximity or map appearance.

This work improves mapped drainage-candidate discovery and evidence traceability. It does not create a municipal drainage inventory, establish hydraulic connectivity, provide asset capacities, or produce an observed flood extent.

## 5. What is not established

- No verified Sentinel-1/GFM event-specific flood extent is currently registered as an observed-flood layer.
- No field-verified road closure, flood depth, culvert condition, drain capacity or hydraulic crossing has been established.
- No calibrated hydrodynamic model or flood-depth forecast is available.
- No validated population-impact estimate or budget-optimized intervention ranking is complete.
- Mapped OSM roads, facilities, waterways and fords are context data and may be incomplete or mis-tagged.
- The candidate circular boundaries are not official administrative boundaries.

## 6. CI verification (2026-12-07)

Baseline GitHub Actions validation for the research-results revision: [47854419075](https://github.com/bhavyatuhin/wfeo/actions/runs/47854419075) — **success** on commit `f51d39f`. Subsequent WP01 documentation-only commits also triggered CI; the audit record links the run for the WP01 commit. CI runs the backend and frontend code-quality/test/build checks defined in `.github/workflows/ci.yml`.

Code CI and the separate data-integrity workflow serve different purposes. The code workflow runs backend lint/tests and frontend typecheck/tests/build. The data-integrity workflow performs a full LFS pull, hashes all tracked data files, compares LFS payload bytes with committed pointer metadata, and uploads/commits the resulting inventory report. Successful LFS verification does not validate the scientific suitability of a dataset or its processing assumptions.


## 7. Immediate next research priorities

1. Complete and validate the Savar OSM drainage-candidate extraction run. Cross-check the 2 km buffered road, small-river/khal, bridge/culvert and healthcare layers against LGED GIS/RSDMS; do not treat the public map as an as-built drain inventory.
2. Complete the Sentinel-1 catalogue and Open-Meteo rainfall-context workflows. Inspect acquisition times and returned rainfall grid-cell identity before deciding whether event SAR classification or a rainfall comparison is feasible.
3. Use the WARPO/NWRD and BDP2100 request to obtain native drainage, river/khal, catchment, embankment, rainfall/water-level station, flood-zone and historical inundation layers. Ask for the fee estimate and data-quality metadata; for a student project, confirm whether supervisor recommendation is required.
4. Obtain DWASA Annex-B/Annex-K Savar maps and Annex-J project implementation status, plus LGED road/structure extracts. Digitise only traceable geometry and distinguish proposed from as-built infrastructure.
5. Request SW69 3-hourly observations for 1–10 October 2023 if WARPO/NWRD cannot provide the same station series; verify datum, timezone, sampling, missingness and quality flags before using river-stage context.
6. Compare Savar Copernicus GLO-30 against FABDEM V1-2 on a common grid; quantify elevation differences and D8 corridor sensitivity. Review FABDEM's CC BY-NC-SA 4.0 terms before use.
7. Complete the committed Savar WorldPop workflow; inspect the population total, raster footprint, road-node diagnostics, facility snaps, disconnected components and hypothetical N5 closure effect before interpreting the population-weighted access metrics.
8. Conduct the A1 field validation round using docs/SAVAR_A1_FIELD_VALIDATION_PROTOCOL.md. Keep present-day observations separate from retrospective 2023 event claims.
9. After A1's drainage, event and network evidence is strengthened, continue Bhayli's outlet/catchment sensitivity investigation and verify the candidate road/flow intersections. Do not choose design catchments from the current conditioning range.
10. Request VMC's current stormwater GIS/as-built layers and authorised road/bridge data for Bhayli; confirm sensor station IDs, coordinates and export before integrating them.

## 8. Evidence language

Use:
- “terrain-derived drainage screening”
- “candidate road-investigation zone”
- “mapped OSM ford”
- “hypothetical edge-closure scenario”
- “regional IDF portal estimate”
- “mapped facility context”

Do not use “observed flood hotspot”, “confirmed flood-prone road”, “validated catchment”, “culvert failure”, “flood prediction” or “design discharge” unless new evidence and validation support those claims.


## Documentary hazard and transport-disruption context (2026-12-07)

A targeted review found locally relevant documentary evidence for both candidate study areas. This strengthens the problem context, but it does **not** replace georeferenced event observations or field verification.

### Bhayli / Vadodara

- The Government of Gujarat's **Vadodara District Disaster Management Plan 2024–25** identifies the district as flood- and heavy-rainfall-prone and lists major flood years including 1978, 1994, 2005, 2006, 2013, 2014, 2019 and 2023. The plan also documents institutional response roles and district emergency coordination. This is district-level context, not a Bhayli-specific road inventory. Source: https://gsdma.org/uploads/Assets/ddmp2024/vadodara-ddmp-202406202024042349171.pdf
- A 25 July 2024 local report describes waterlogging and stranded school buses/vehicles in Bhayli and other Vadodara localities after heavy rain. It is useful as reported local event context, but it does not geolocate a particular candidate road or establish a measured water depth. Source: https://timesofindia.indiatimes.com/city/vadodara/kids-stranded-on-waterlogged-roads-due-to-heavy-rain/articleshow/111999460.cms

### Savar

- The 2024 **Savar Municipality Climate Action Plan** identifies heavy rainfall and waterlogging as important municipal hazards. It reports that low-lying or poorly drained areas, including Wards 5, 6 and 9, are prone to prolonged waterlogging and associated transport disruption. Its ward-level hazard-exposure table reports heavy-rainfall/waterlogging component values of 3.93 (Ward 5), 3.62 (Ward 6) and 3.74 (Ward 9); its overall ward exposure index is highest in Ward 6 (13.15) and Ward 9 (13.04). These are the plan's own index values, not values calculated by R-ACCESS. Its ward-level findings are municipal context; they have not yet been spatially joined to the project's candidate circular boundary. Source: https://wasteconcern.org/wp-content/uploads/2026/01/Savar-Climate-Action-Plan-Book_compressed.pdf
- A 6 October 2023 report describes waterlogging in Savar and Ashulia, including disruption along the Tongi–Ashulia–EPZ Road and near the Savar bus stand / Dhaka–Aricha Highway. This is reported event context without a georeferenced flood polygon or measured road depth. Source: https://www.dhakatribune.com/bangladesh/327241/waterlogging

### Evidence interpretation

These sources establish that water-related transport disruption is a locally relevant problem in both municipalities/areas. They do **not** establish that any one of the project's three Bhayli candidate road sites flooded, that the mapped ford was closed, that a candidate D8 basin is a surveyed watershed, or that a specific road segment lies within a documented event footprint. Do not convert these sources into observed-flood GeoJSON or site-calibrated thresholds. Their appropriate role is problem justification and local institutional context.

### Research consequence

- Keep Bhayli as the primary worked engineering case because its network analysis is more developed, while using the local report and district plan only for context.
- Use the Savar Climate Action Plan as the strongest local context source for heavy-rainfall/waterlogging and transport vulnerability; do not claim ward overlap with the project boundary until the boundary/ward overlay is checked.
- Prioritise obtaining the official ward boundary and the plan's hazard/transport layers, plus a georeferenced local event source, before making site-specific claims.


## Road-specific reported flood evidence — Savar (2026-12-07)

A road-level event was geolocated within the project-defined Savar candidate study circle.

### SAV-FLOOD-2023-001 — Dhaka–Aricha Highway (N5), near Savar bus stand

- **Event date:** 6 October 2023.
- **Primary report:** Dhaka Tribune reported that vehicular movement was disrupted by waterlogging in front of the Mushroom Development Institute near Savar bus stand on the Dhaka–Aricha Highway. The same report separately describes knee-deep water on Tongi–Ashulia–EPZ Road from Baipail towards Jamgora–Narsinghpur; that depth must not be transferred to the N5 location.
- **Landmark geolocation:** National Mushroom Development and Extension Center / Mushroom Development Institute, approximately 23.85056 N, 90.25786 E, using the mapped OSM/Mapcarta landmark location. This is not an event GPS coordinate.
- **Nearest mapped N5 centerline:** approximately 23.850398 N, 90.258393 E; nearest OSM road edge is 57.17 m from the landmark coordinate in the project's Savar road inventory. Road feature is OSM way 384957857, tagged N5 / Dhaka–Aricha Highway.
- **Project boundary relation:** landmark is inside the project's 14 km² candidate circle and approximately 388 m from its centre. The circle is project-defined, not an official municipal boundary.
- **Evidence class:** media-reported, road-specific waterlogging and traffic disruption. The article does not give exact flood depth at this N5 location, duration, water polygon or precise GPS location.

Reproducible GIS output: `data/processed/savar/observed_flood_evidence/savar_reported_waterlogging_evidence_2023.geojson`. The feature collection stores the reported landmark, nearest N5 centerline reference and the corresponding OSM road edge separately, with explicit location-proxy caveats. Evidence register: E-016.

### Additional reported Savar locations — outside the candidate circle

The same 6 October 2023 report records knee-deep water on the Tongi–Ashulia–EPZ corridor from Baipail towards Jamgora–Narsinghpur. Geocoded locality anchors place Baipail at approximately 23.93835 N, 90.27123 E (10.24 km from the Savar project-circle centre) and Jamgora at approximately 23.93685 N, 90.29048 E (10.54 km from the centre). Both are well outside the 2.111 km-radius candidate circle. They should not be counted as in-boundary event sites.

The Roads and Highways Department identifies N302 as Tongi–Ashulia–Zerabo–EPZ Road and lists its terminal intersection at Baipail with N540. Therefore the report's onward Baipail–Jamgora–Narsinghpur stretch needs its own road-ID/geometry match; do not automatically label the entire reported corridor as N302. Source: RHD N302 road record and LRP table: https://rhd.gov.bd/RoadDatabase/roaddetail.asp?RoadID=1620 and https://rhd.gov.bd/OnlineRoadNetwork/roadlrp.asp?RoadID=2001&RoadName=Tongi-Ashulia-Zerabo-EPZ+Road&RoadNo=N302.



The same Dhaka Tribune report records knee-deep water on Tongi–Ashulia–EPZ Road from Baipail intersection towards Jamgora–Narsinghpur, and waterlogging in Baipail. These are valuable corroborating road locations, but they must be geocoded and tested against the project circle before they are counted as in-study sites.

### Independent documentary engineering context — Dhaka–Aricha R&H–Mugrakanda Road

A 2003 LGED / World Bank Rural Transport Improvement Project environmental management plan describes a 4.5 km Dhaka–Aricha R&H–Mugrakanda Road subproject in Savar. It states that 4 km traverses floodplain lowland, annual monsoon river flooding occurs for 6–8 months, and the road was damaged by flooding. It also records a road reduced level of 10.3 m versus high flood level of 10.0 m and says no part of the road falls below HFL and the road remained operational year-round. This mixed, historical engineering record is useful context, not proof of present-day inundation or a current road closure. The subproject alignment has not yet been spatially matched to the project's candidate circle.

### Immediate analytical consequence

The N5 location is now the first road-specific, in-boundary event lead. It should be compared with:
1. the existing DEM-derived drainage sensitivity and road-corridor layers;
2. mapped waterways and road/waterway intersections;
3. the Savar Climate Action Plan's ward-level flood and drainage maps; and
4. independent event records or field observations.

Do not label every terrain-sensitive road as flooded. Keep observed/report-derived event points, terrain-derived screening corridors, mapped waterway proximity and hypothetical closure impacts as distinct evidence layers.


### Spatial cross-check of the reported N5 event against existing Savar screening

The mapped N5 road-reference point was compared with the project's existing road/corridor intersection outputs and mapped OSM waterways. Distances below are from the N5 reference coordinate (the nearest road-centreline proxy), not from an exact event GPS point.

| Existing screening feature | Nearest distance from N5 event-road proxy | Interpretation |
|---|---:|---|
| Conditioning-sensitive 10 ha terrain corridor intersecting a road | 278.5 m | Nearby terrain-derived contributing-area corridor; the event road point itself is not on the extracted corridor-road geometry |
| Stable 10 ha corridor intersecting a road | 1,830.1 m | No close stable corridor intersection |
| Conditioning-sensitive 100 ha corridor intersecting a road | 925.0 m | No direct intersection at the event location |
| Stable 100 ha corridor intersecting a road | 1,830.1 m | No close stable corridor intersection |
| Mapped OSM waterway | 1,163.2 m | No nearby mapped waterway in the incomplete seven-feature line inventory |

**Interpretation:** the media-reported N5 waterlogging point does not coincide with the current DEM-derived road-corridor intersections or mapped OSM waterways. This does not disprove the reported event. It suggests that local surface runoff, roadside drainage, an unmapped/undersized drain, or local low-point storage may be more relevant than the larger terrain-derived corridors at this location. These are hypotheses to test, not established causes.

This cross-check is particularly important because the Savar OSM hydrology inventory contains only seven mapped waterway line features (4 rivers, 2 drains and 1 canal), and its own metadata warns that it is incomplete. Absence of a mapped waterway cannot be used as evidence that no drain exists.

Reproducible distances and source geometry are attached to the N5 road-reference features in the reported-event GeoJSON and shown in the map inspector. The distances are screening context only; they are not hydraulic connectivity, flood depth or event-extent measurements.


## Bhayli TP-3 / TP-4 road-level narrowing from reported waterlogging (2026-12-07)

A 1 July 2019 Times of India report states that residents in Vasna-Bhayli TP-3 and TP-4 were experiencing waterlogging while the drainage network remained incomplete. The report is **area-level**: it does not identify a particular street, event GPS point, water depth or duration. It therefore cannot be used to label a specific road as observed flooded.

To narrow the search spatially, two representative parcel locations were taken from Gujarat RERA project records (not event coordinates):
- TP-3 FP-118 reference parcel: 22.2866 N, 73.1355 E; approximately 979.9 m from the centre of the project's candidate circle. Coordinate reference: [public RERA project record](https://gethorizon.in/projects/pmay-ews-tp-03-fp-118-bhayli-vadodara-9ymo8p97).
- TP-4 FP-134 reference parcel: 22.2817 N, 73.1269 E; approximately 980.8 m from the centre. Coordinate reference: [public RERA project record](https://gethorizon.in/projects/pmay-ews-tp-04-fp-134-bhayli-vadodara-1zoj5ia9).

Both parcel anchors lie inside the project-defined 14 km² candidate circle. They are not the official TP scheme boundaries and are not event locations.

| Reported area anchor | Nearest mapped local road | Nearest named road | Nearest road segment in conditioning-sensitive 10 ha corridor |
|---|---|---|---|
| TP-3 FP-118 | Unnamed residential OSM way 371308402, 74.7 m | Vasna–Bhayli Main Road, 551.3 m | OSM way 371308402, 148.9 m from parcel anchor |
| TP-4 FP-134 | Unnamed residential OSM way 915001647, 12.4 m | Vasna–Bhayli Main Road, 133.9 m | Vasna–Bhayli Main Road, OSM way 743167225, 138.9 m from parcel anchor; 5.31 m of the mapped road edge overlaps the extracted sensitive corridor |

**Engineering interpretation:** TP-4's nearby Vasna–Bhayli Main Road is a priority inspection candidate because it is the closest named road and has a small mapped overlap with a conditioning-sensitive terrain corridor. TP-3's nearest local road (way 371308402) is a candidate for inspection. Neither road is confirmed flooded by the 2019 report. The parcel anchors are proxies used to locate the reported TP zones, not surveyed event coordinates.

Reproducible GIS context: `data/processed/bhayli/observed_flood_evidence/bhayli_tp3_tp4_waterlogging_context_2019.geojson`. A separate selectable map layer displays the two area anchors and nearby candidate roads, clearly distinguished from the Savar road-specific 2023 event. Evidence register: E-017.



## Data and LFS integrity review (2026-12-07)

- The full-data workflow is .github/workflows/data-integrity-audit.yml. It hydrates Git LFS, hashes the working-tree files and compares each LFS payload with its committed pointer SHA-256 and declared size.
- The successful full audit verified 139 LFS objects (1,980,495,504 declared bytes) and hashed 157 non-LFS data files in the audited snapshot; there were zero missing files, unhydrated pointers, hash mismatches or size mismatches.
- The audit found seven exact duplicate-content groups (15 file paths), including v1/v2 Bhayli catchment outputs, a duplicated DEM mosaic, a raw/processed IDF copy and three empty GeoJSON outputs. No files were deleted; see reports/DATA_DUPLICATE_REVIEW_20261207.md.
- The audit inventory and exact duplicate groups are generated by scripts/audit_data_inventory.py and committed under reports/data_audit/. The inventory is refreshed after new case-study outputs are added.
- A small 509-byte Savar evidence CSV and the submission evidence tables are explicitly excluded from LFS because they are ordinary human-readable Git text files.
- Official source leads and ranked evidence gaps are in DATA_SOURCES.md and docs/DATA_GAP_ASSESSMENT_20261207.md. The major remaining engineering gaps are actual drainage/culvert geometry and levels, official road/asset extracts, dated local rainfall/water-level observations, event-specific flood extent and population-weighted accessibility.
- This repository review verifies files and code; it does not establish hydraulic calibration, field truth or engineering certification.
