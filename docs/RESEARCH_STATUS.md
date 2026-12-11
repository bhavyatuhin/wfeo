# Research status and evidence register

Last updated: 2026-12-11  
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
- Savar 1–10 October 2023 ECMWF IFS hourly rainfall context, ASF Sentinel-1 scene catalogue and same-geometry pair candidates, and a source-separated event-evidence register.
- Savar 2025 WorldPop raster and revision-4 population-weighted network-distance outputs, explicit-tag drainage candidates and a 2 km field-priority register.
- Processed terrain, slope, hydrology, flow accumulation, flow direction, fill-depth, sensitivity, road/facility context, candidate-site, network-accessibility and audit outputs for the two study areas.

Large assets are tracked through Git LFS. The full-data workflow hydrates the archive and verifies each working-tree object against the SHA-256 and declared size in its committed pointer. The latest full audit [48033954644](https://github.com/bhavyatuhin/wfeo/actions/runs/48033954644) verified **142/142 Git LFS objects** and hashed **196 ordinary data files** across **338 tracked data files**. It found zero unhydrated LFS objects, zero SHA-256 mismatches, zero size mismatches and zero missing working-tree files; strict verification passed. This audit includes the Savar A1 revision-5 population outputs and the machine-readable A1 pipeline manifest. The inventory and duplicate report are committed under `reports/data_audit/`. The workflow now runs automatically when files under `data/**` change, as well as on manual dispatch and audit-code changes.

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


### Bhayli mapped drainage topology audit (2026-12-10)

A reproducible geometry audit now compares the committed 2 km OSM waterway layer with the buffered road network and the three P1 terrain-screening candidates. The successful GitHub Actions run `48613769683` rebuilt and validated the versioned output bundle; its summary records SHA-256 hashes for all four source layers.

| Audit measure | Result |
|---|---:|
| Mapped waterway line features | 7 |
| Mapped road segments screened | 23,302 |
| Explicit drainage candidates in the 2 km context | 2 |
| Exact waterway-pair geometry intersections | 4 |
| Road/waterway pairs within 15 m | 99 |
| Exact road/waterway geometry intersections | 6 |
| Nearby road/waterway pairs without intersection | 93 |
| Field-verified physical crossings | 0 |
| Field-verified hydraulic links | 0 |

The six exact road/waterway geometry intersections are investigation leads only: three road features carry a `bridge=yes` tag and three are unclassified; all six remain `NOT_SURVEYED`. The 93 pairs within 15 m are proximity-only records and are not called crossings. The four waterway-pair intersections establish map geometry only; flow direction and hydraulic continuity remain unknown.

The corrected P1 summary separates the nearest proximity-only investigation record from the nearest exact mapped intersection. No P1 candidate has an exact mapped road/waterway intersection within the 500 m review radius:

| P1 candidate | Nearest mapped waterway | Nearest road/waterway investigation record | Nearest exact mapped intersection | Exact intersections within 500 m |
|---|---:|---:|---:|---:|
| BHY-30M-C29FA48608 | 2,161.6 m | 2,359.1 m (proximity only) | 3,013.1 m | 0 |
| BHY-30M-C6941365ED | 2,765.6 m | 2,917.0 m (proximity only) | 3,571.1 m | 0 |
| BHY-30M-37070D13C7 | 2,978.3 m | 3,129.5 m (proximity only) | 3,783.0 m | 0 |

The 500 m radius is a review-prioritisation tolerance, not an engineering standard. These distances do not establish that physical drains are absent, that mapped features are hydraulically connected, or that any road is flooded or impassable. OSM absence is not evidence of physical absence. The reproducible method and interpretation rules are documented in `docs/BHAYLI_DRAINAGE_TOPOLOGY_AUDIT.md`; generated files are under `data/processed/bhayli/engineering/drainage_topology_audit_v1/`.

### Rainfall evidence

- The Gujarat telemetry series has substantial quality and temporal-coverage concerns. The nearest Padra_1 station is about 6.99 km away, but 85.8% of its 4,164 records are at or above 400 mm and the series has repeated values/cadence issues. It is rejected for design use pending source clarification.
- The IIT Madras IDF portal capture is for a point about 3.8 km southeast of the Bhayli project centre. It contains nine durations (1–72 h) and six return periods (2–100 years), with historical/lower/upper tables.
- The IDF portal capture is regional model output; its baseline period is not stated in the captured source notes. It is not a site-calibrated design storm, and no peak discharge should be claimed without validated catchments, time of concentration, runoff parameters and applicable local design standards.

## 4. Savar — current evidence (A1 priority)

Savar has a project-defined candidate boundary, Copernicus DEM input, terrain/slope products, hydrology-conditioning sensitivity outputs, buffered road/facility context and a growing event-evidence register. The circle is not an official administrative boundary.

### 4.1 N5 reported-event road stress test

The 6 October 2023 Dhaka Tribune report describes waterlogging and traffic disruption on the Dhaka–Aricha Highway near the Mushroom Development Institute / Savar bus-stand landmark. A separate knee-deep-water report applies to the Tongi–Ashulia–EPZ Road; that depth is not transferred to the N5 landmark.

The archived `n5_event_accessibility_v2` result used the earlier study-circle-clipped road and facility inputs: 95 mapped healthcare features remained reachable in the event-side direction and 30 routes became longer; the reverse direction already had two unreachable facilities in that baseline graph. It is retained as a legacy before-state, not the current buffered-network result.

The reproducible buffered-network run `data/processed/savar/network_resilience/n5_event_accessibility_v3/` completed on 11 December 2026. It uses the 13,993-segment, 2 km buffered OSM extract and 98 mapped healthcare features. The graph has 13,137 endpoint nodes, 27,492 directed edges, 7 weakly connected components (largest: 13,085 nodes), no isolated nodes, no invalid or zero-length road features, no skipped road features, and zero endpoint-coordinate spread. The selected one-way N5 segment is 111.083 m long and matches the event-evidence road geometry with 0.0 m Hausdorff distance; the reported landmark proxy is 57.244 m from that segment. One directed edge is removed in the hypothetical scenario.

All 98 mapped healthcare features remain reachable from the event-side origin and in the reverse direction. In the event-to-facility direction, 33 routes become longer; median detour among affected routes is 322.772 m (maximum 322.772 m). In the facility-to-event direction, no routes become longer. No mapped facility becomes newly unreachable. Facility snap distance is median 18.540 m and maximum 102.944 m; 7 features snap over 50 m and 1 over 100 m. These are network-distance outputs, not travel times or estimates of real residents affected. The event location remains a media-reported landmark proxy, not event GPS; the full-segment closure remains hypothetical, not an observed closure. Do not combine v2 and v3 metrics.

The event-landmark terrain cross-check places the proxy 278.5 m from a sensitive 10 ha terrain-derived road corridor, 925.0 m from a sensitive 100 ha corridor, 1,830.1 m from the stable 10 ha/100 ha corridors, and 1,163.2 m from the nearest mapped OSM waterway. These are screening distances, not proof of inundation or hydraulic connectivity; see `data/processed/savar/observed_flood_evidence/n5_event_terrain_context.csv`.

### 4.2 Drainage evidence — generated and committed

The extractor `scripts/extract_waterways.py` now creates a separate `drainage_assets.geojson` layer from explicit OSM tags only: `waterway=drain/ditch`, positive `culvert=*`, `tunnel=culvert`, and water/stormwater/rainwater pipelines. It retains source IDs, tags and candidate class. It resolves the repository root from its own path and supports `--study savar|bhayli|both`.

Current results:

| Metric | Result |
|---|---:|
| Raw hydrology features loaded | 487 |
| In-boundary waterways / waterbodies | 7 / 84 |
| Explicit drainage candidates in boundary | 2 |
| Explicit drainage candidates in 2 km context | 13 |
| Buffered candidate classes | 8 drains, 3 culvert-tagged, 2 ditches |
| Candidates inside / outside boundary | 2 / 11 |
| Nearest candidate to reported N5 landmark proxy | 1,113.243 m |
| Candidates within 1 km of landmark proxy | 0 |

The 2 km candidate inventory and field-priority CSV are committed under `data/processed/savar/transport_network/`. This is a proximity-ranked inspection list, not a municipal drainage inventory. Sparse OSM mapping does not prove that physical drains are absent; no candidate is field-verified, dimensioned, capacity-rated or proven hydraulically connected to the N5 event location.

The GitHub drainage extraction workflow completed successfully (run [47905992652](https://github.com/bhavyatuhin/wfeo/actions/runs/47905992652)). Unit tests cover explicit and negative tag cases.

### 4.3 Event evidence and rainfall context — acquired

`data/raw/savar/event_evidence_2023.json` now separates:
- Media-reported Savar/Ashulia waterlogging, drain overflow and N5 traffic disruption.
- BMD-attributed secondary Dhaka rainfall reports of 65 mm and 80 mm for overlapping windows. They are not added or assigned to Savar; the knee-deep report belongs to the separate Tongi–Ashulia–EPZ corridor.
- Open-Meteo ECMWF IFS hourly model estimates for 1–10 October 2023.

The Open-Meteo archive resolves all five nominal sample points to one approximately 9 km grid cell at 23.86643 N, 90.28571 E. These are not five independent spatial observations. Modelled daily precipitation was 58.1 mm (5 Oct), 45.9 mm (6 Oct), and 42.8 mm (7 Oct); the maximum hourly value was 16.0 mm at 01:00 local on 7 October. This is regional model context, not a local gauge observation, design rainfall or street-scale rainfall. The full hourly series and request metadata are committed at `data/raw/savar/open_meteo_ecmwf_ifs_rainfall_2023-10.json`.

Official model documentation: https://open-meteo.com/en/docs/historical-weather-api

### 4.4 Sentinel-1 event-scene availability — catalogue acquired, no flood classification

The ASF Sentinel-1 catalogue contains 11 unique IW GRD scenes covering the reported N5 landmark proxy: six pre-event and five post-event. No scene was acquired on 6 October 2023. Two same-geometry pre/post candidates were identified:
- 2 Oct → 14 Oct 2023 (ascending, path 114, frame 71).
- 5 Oct → 17 Oct 2023 (descending, path 150, frame 511).

The second pre-event scene is one day before the reported event; its post-event scene is 11 days later. The first post-event scene is eight days later. These gaps may miss transient urban inundation. Catalogue metadata and pair candidates are committed at `data/raw/savar/sentinel1_catalog_2023-10.json` and `data/processed/savar/sentinel1_scene_pair_candidates_2023-10.json`. The ASF catalogue workflow completed successfully (run [47907482232](https://github.com/bhavyatuhin/wfeo/actions/runs/47907482232)).

No SAR imagery has yet been downloaded and classified. There is no observed-flood polygon or depth layer. Scene footprints and pair metadata are not evidence of inundation.

### 4.5 Population-weighted service-access context — revision 5 generated

The Savar population workflow (revision 5) uses WorldPop Global2 R2025A constrained 2025 population at 100 m and a rebuilt 2 km buffered OSM driving graph with 13,993 road segments, 1,523 OSM ways, 13,041 mapped in-buffer node features and 98 mapped healthcare-related features (21 hospitals/clinics and 72 pharmacies). The graph built from complete road endpoints has 13,137 distinct endpoint IDs. The buffered inventory also contains 29 waterways, 308 waterbodies and 13 explicit drainage candidates. This population-weighted nearest-service analysis uses the exact N5 OSM way/endpoint pair and 111.083 m projected segment; its metrics are distinct from the event-origin route matrix in the legacy v2 and current v3 runs.

| Metric | Result |
|---|---:|
| WorldPop estimated population within project boundary | 362,679.87 |
| Population-weighted people with a baseline directed route to a mapped healthcare-related feature | 362,598.39 |
| Population-weighted people in a disconnected baseline graph component | 81.48 |
| Newly unreachable population under the hypothetical closure | 0 |
| Population-weighted people with longer nearest pharmacy route | 518.50 |
| Population-weighted people with longer nearest hospital/clinic route | 0 |
| Mean nearest healthcare-related network distance | 768.15 m |
| Median / P90 population-cell-to-road snap distance | 27.01 m / 65.88 m |
| Maximum population-cell-to-road snap distance | 252.20 m |

The combined nearest-healthcare metric does not change for any population cells; the separate pharmacy group shows a small route-lengthening effect for 518.50 population-weighted people, while hospital/clinic routes are unchanged. This is a network-distance stress test, not travel time, healthcare capacity, flood exposure or a validated estimate of residents losing access. The 81.48 baseline-disconnected amount may reflect incomplete OSM topology rather than real-world isolation. Facility locations are not verified entrances or service availability. The 2 km buffer can omit longer external routes.

Primary output: `data/processed/savar/engineering/population_weighted_access_v1/population_access_metrics.json`. Configuration revision 5 is in `data/manifests/savar_population_access_config.json`. The population workflow has successfully generated the committed raster and metrics; the separate code CI run [47907946178](https://github.com/bhavyatuhin/wfeo/actions/runs/47907946178) passed backend and frontend jobs.

### 4.6 River-stage boundary condition — metadata only

BWDB SW69 is a tidal Dhaleswari River water-level station near Savar. Station metadata is committed and georeferenced, but the historical observation series has not been acquired. A precise request for 1–10 October 2023 readings and required datum, timestamp, quality and station-history metadata is prepared at `docs/requests/BWDB_SW69_DATA_REQUEST.md`. No account was created, request submitted or payment made. River stage is boundary context, not local drain or street-water depth.

### 4.7 Agency-data leads and field validation

The following source leads and request specifications are committed:
- Survey of Bangladesh / NSDI 2023 Dhaka-surroundings GIS, 1:25,000 topographic sheets and MSL geodetic control points: `docs/requests/SOB_SAVAR_TOPOGRAPHIC_GIS_REQUEST.md` (coverage and availability for Savar not yet confirmed).
- LGED GIS / RSDMS road, bridge, culvert, embankment, health-centre and road-condition layers: `docs/requests/LGED_SAVAR_GIS_DATA_REQUEST.md`.
- WARPO NWRD / Bangladesh Delta Plan 2100 data request: `docs/requests/WARPO_NWRD_BDP2100_SAVAR_DATA_REQUEST.md`.
- BWDB SW69 water-level request: `docs/requests/BWDB_SW69_DATA_REQUEST.md`.

The 2016 DWASA Stormwater Drainage Master Plan identifies a Savar drainage zone of 218.31 km², 50 sub-catchments and 20 proposed projects, much larger than this project boundary. Proposed projects are not evidence of built/operational assets; obtain as-built plans and implementation status. Public map visibility does not establish bulk GIS access, accuracy or reuse rights.

A safe field protocol is committed at `docs/SAVAR_A1_FIELD_VALIDATION_PROTOCOL.md`, with blank drainage and flood-incident registers. No field survey has been conducted or claimed. Survey the N5 and Tongi–Ashulia–EPZ corridors separately, then inspect mapped drainage candidates, crossings/outfalls and healthcare access points. Record GPS accuracy, time, photographs, depth/passability only when directly measured, and never infer dimensions, invert levels, capacity or connectivity.

### 4.8 Remaining Savar A1 blockers

1. Municipal/as-built drain, culvert, inlet, outfall, pump and embankment inventory.
2. Surveyed dimensions, invert elevations, drainage connectivity, condition and receiving-water outfalls.
3. Actual BWDB SW69 historical readings with datum, quality flags and station history.
4. Primary BMD station identity, coordinates and hourly rainfall observations for the event window.
5. Downloaded and processed Sentinel-1 imagery, if suitable scenes and access are available; no event-date acquisition exists.
6. Independent field observations of road passability, flood depth, asset condition and facility entrances.
7. Local benchmark/level survey for DEM vertical validation. A 30 m DEM cannot resolve drains, kerbs, culverts or urban microtopography.

The Savar A1 work has therefore closed the remote data-engineering and reproducibility tasks that can be done from public sources. It has not closed physical validation or authoritative infrastructure-data acquisition. Keep those as explicit external dependencies rather than filling them with assumptions.

### 4.9 Comparable Savar/Bhayli road-network topology audit (2026-12-11)

The reproducible audit is committed at `data/processed/network_topology_audit_v1/` (`network_topology_audit.json` and `network_topology_audit.md`). It rebuilds both buffered directed graphs from the committed road extracts and records source hashes, CRS, OSM timestamp ranges, road classes, directionality, graph components, geometry QA, facility snaps, inherited population-cell snap context and near-miss endpoint candidates.

| Metric | Savar | Bhayli |
|---|---:|---:|
| Road segments / unique OSM ways | 13,993 / 1,523 | 23,302 / 5,150 |
| Graph endpoint nodes / directed edges | 13,137 / 27,492 | 20,749 / 41,828 |
| Weak / strong components | 7 / 58 | 40 / 372 |
| Isolated nodes | 0 | 0 |
| Invalid / zero-length / duplicate geometries | 0 / 0 / 0 | 0 / 0 / 0 |
| Skipped road features | 0 | 0 |
| Maximum pairwise endpoint spread | 0.000 m | 0.000 m |
| Facility snap median / P90 / maximum | 18.54 / 39.43 / 102.94 m | 24.16 / 42.02 / 124.69 m |
| Facility features over 50 m from graph | 7 | 5 |
| Near-miss endpoint pairs within 15 m | 2 | 14 |

Savar's legacy clipped graph had 5,930 segments, 722 OSM ways, 5,537 nodes and 11,583 directed edges. One reused node ID had 47.992 m maximum pairwise endpoint spread. The corrected buffered graph has 13,993 segments, 1,523 ways, 13,137 endpoint nodes and zero endpoint disagreement. The old graph is retained as a before-state and is not used by the active reference scenario.

Directionality inventory: Savar has 494 forward-only and 13,499 bidirectional segments; Bhayli has 4,776 forward-only and 18,526 bidirectional segments. The JSON report also records road-class counts, strong/weak component size distributions, zero-in/zero-out-degree nodes and the full facility snap table.

The population-cell snap figures are inherited from the committed WorldPop access analyses, not recalculated by this audit: weighted median road snap is 27.01 m (Savar) and 25.69 m (Bhayli), with maximum cell snaps of 252.20 m and 404.13 m. Those analyses assign 81.48 and 280.12 modelled population-weighted residents, respectively, to weak components without a mapped healthcare node. These are network-model indicators, not evidence that residents are physically isolated or that OSM contains every facility.

The 2 Savar and 14 Bhayli near-miss counts are endpoint-pair counts, not independent confirmed gaps; several pairs share nodes. All are review-only. The audit includes WGS84 coordinates, OSM way IDs and bridge/tunnel/layer tags where available. No edges were added. In Bhayli, one 7.461 m candidate pair shares OSM way ID `923998883`; it merits source/imagery review, not automatic connection. Missing grade-separation tags do not prove an at-grade crossing.

These graphs cover the 2 km analytical buffers and are not field-verified citywide road surveys. Facility snapping uses mapped points or polygon representative points, not verified entrances. OSM absence is not evidence of physical absence. A disconnected component remains a candidate network-completeness issue.

## 5. What is not established

- No verified Sentinel-1/GFM event-specific flood extent is currently registered as an observed-flood layer.
- No field-verified road closure, flood depth, culvert condition, drain capacity or hydraulic crossing has been established.
- No calibrated hydrodynamic model or flood-depth forecast is available.
- No validated population-impact estimate or budget-optimized intervention ranking is complete.
- Mapped OSM roads, facilities, waterways and fords are context data and may be incomplete or mis-tagged.
- The candidate circular boundaries are not official administrative boundaries.

## 6. CI verification (updated 2026-12-11)

The Savar buffered-network v3 analysis workflow [48741489483](https://github.com/bhavyatuhin/wfeo/actions/runs/48741489483) — **success**, including regenerated event-origin accessibility outputs and provenance. The PR CI run [48743952773](https://github.com/bhavyatuhin/wfeo/actions/runs/48743952773) — **success**, including backend Ruff/pytest, script tests, execution and validation of the comparable Savar/Bhayli topology audit, API smoke tests, frontend typecheck/tests/build and browser E2E. The separate cross-study topology workflow [48744312556](https://github.com/bhavyatuhin/wfeo/actions/runs/48744312556) — **success**, generating and committing the machine-readable JSON and human-readable Markdown audit. The older revision-5 population-access and drainage/Sentinel-1/rainfall workflows remain as previously recorded. CI validates software execution and data-processing consistency, not physical infrastructure, field conditions or the scientific truth of a proxy.

Code CI and the separate data-integrity workflow serve different purposes. The code workflow runs backend lint/tests and frontend typecheck/tests/build. The data-integrity workflow performs a full LFS pull, hashes all tracked data files, compares LFS payload bytes with committed pointer metadata, and uploads/commits the resulting inventory report. Successful LFS verification does not validate the scientific suitability of a dataset or its processing assumptions.


## 7. Immediate next research priorities

### A1 — Savar (keep first priority)

1. **Obtain authoritative drainage and road assets:** submit the prepared LGED GIS/RSDMS and WARPO/NWRD requests; ask for native GIS, metadata, dates, coordinate reference system, positional accuracy, licence and as-built/implementation status. Request DWASA Savar master-plan annexes and current project implementation records. Also ask SoB/NSDI which 2023 Dhaka-surroundings GIS/topographic sheets cover Savar and whether nearby MSL benchmarks can support DEM checks. Do not digitise proposed assets as built infrastructure.
2. **Acquire BWDB SW69 observations:** submit the prepared request for 1–10 October 2023 and request datum, gauge zero, timezone, sampling interval, quality flags, missing-data codes and station history. Use river stage only as boundary context.
3. **Try SAR scene acquisition and document suitability:** obtain the two same-geometry ASF pre/post candidate pairs if access permits. Because there is no 6 October acquisition and the post-event scenes are 8 and 11 days later, report a non-detection or unusable result if transient water is not observable. Do not force an observed-flood layer.
4. **Conduct targeted field validation:** use `docs/SAVAR_A1_FIELD_VALIDATION_PROTOCOL.md` to survey the N5 event corridor and Tongi–Ashulia–EPZ corridor separately; inspect the 13 buffered OSM drainage candidates, crossings/outfalls and healthcare access points. Collect GPS accuracy, photos, time, road passability and measured dimensions only when safe.
5. **Validate terrain locally:** obtain benchmark/level survey at road low points and drainage structures. Consider FABDEM V1-2 only after confirming CC BY-NC-SA 4.0 compatibility; a 30 m comparison is supplementary, not a substitute for survey.
6. **Improve access analysis with verified inputs:** update OSM road/facility context from LGED/field evidence, verify facility entrances and test larger network buffers. Keep the 111.083 m N5 closure hypothetical until an authoritative/field closure record exists.
7. **Do not start hydraulic design calculations yet:** no defensible drain dimensions, invert levels, outfall conditions, local rainfall gauge series or calibration data are available. Avoid invented runoff coefficients, discharge, flood probabilities and drain capacities.

### Bhayli — second priority after A1 evidence acquisition

8. Continue the P1 outlet/catchment sensitivity investigation and verify candidate road/flow intersections in the field. Do not select design catchments from the current conditioning range.
9. Request VMC's current stormwater GIS/as-built layers and authorised road/bridge data; confirm sensor station IDs, coordinates and export terms before integrating them.
10. Review the Bhayli population-weighted access/topology correction and preserve its separate study-area CRS, boundaries, inputs and caveats.


## 2026-12-09 — Depth-aware road transport screening

- Implemented a literature-transferred standing-water depth-speed function from Pregnolato et al. (2017), capped by the existing indicative OSM road free-flow speed estimate.
- Added a minimum-travel-time Dijkstra path that can differ from the minimum-distance path; selected exposure-screened road links receive a user-defined scenario depth, with a 300 mm light-vehicle screening limit.
- Facility accessibility matrix and exports now report baseline and depth-adjusted travel times. Scenario export schema is version 3 and includes model citation/DOI, assumed depth, passability counts, and explicit local-calibration / flow-velocity status.
- Local event audit: Savar has media-reported waterlogging and qualitative depth on a different road corridor, but no surveyed N5 depth; Bhayli has TP-3/TP-4 area-level reports with no surveyed road depth. Neither study area currently has matched road depth + passability/speed observations. **No local numerical calibration is claimed.**
- Flow velocity is not modelled; rainfall is not converted to road depth. DEM flow accumulation remains susceptibility screening, not hydraulic depth or discharge.
- Full method and required field / gauge / SAR evidence for local calibration: `docs/DEPTH_DISRUPTION_MODEL.md`.


## 2026-12-09 — Road-observation pipeline and calibration readiness

- Added `scripts/flood_observation_pipeline.py` and `data/templates/road_flood_observations_template.csv` for provenance-preserving, timestamped road-segment measurements.
- The validator requires timezone-aware observation timestamps, WGS84 coordinates, stable road-segment IDs, evidence class, verification status and source IDs; depth, velocity and speed are stored in explicit SI-derived units.
- The calibration gate uses only verified, source-traceable field/agency paired depth-speed observations with vehicle class and event-separated training/validation assignments. Media-reported, satellite-classified, OSM-mapped, rainfall, river-stage and model-derived records are excluded from coefficient fitting.
- Initial engineering gate: at least 30 training pairs across 3 events, at least 10 holdout pairs from independent event(s), disjoint event IDs and 3 distinct training depth values. Holdout metrics are compared with the published literature baseline; no fitted model is automatically activated.
- BWDB's public availability register lists SW69 (Savar, Dhaleswari River) with historical water-level availability. This is a potential river-boundary series only; it cannot be used as road-surface depth or speed calibration. See `docs/requests/BWDB_SW69_DATA_REQUEST.md`.
- **No road-level field measurements have been fabricated or added. Local calibration remains blocked until verified observations are acquired.**
- Full schema, commands, quality rules and scientific chain: `docs/FLOOD_OBSERVATION_CALIBRATION.md`.


## 2026-12-09 — Rainfall and ground-observation acquisition readiness

- Added `docs/GROUND_OBSERVATIONS_AND_RAINFALL.md` with source hierarchy and limitations for BMD/BARC/BWDB (Savar), GSW-GW/VMC (Bhayli), GPM IMERG, CHIRPS v3 and ERA5-Land.
- Added a rainfall-observation intake template and a strict validator for timestamped accumulation intervals, station/grid support, evidence class, product version, quality state and source provenance.
- The validator keeps point-gauge records separate from radar, satellite, reanalysis and media-reported values. It does not spatially interpolate or convert rainfall to runoff/depth.
- Existing Bhayli GSW-GW hourly telemetry remains the strongest currently committed source of genuine rainfall observations, subject to the existing station-level temporal QA and relevance review. VMC sensor records and Savar BMD/BWDB rainfall series have not yet been acquired as verified station time series.
- Existing road observations remain a separate schema. No new road-depth, flow-velocity, drainage-level or passability observations are claimed. Local hydraulic calibration remains blocked until genuine road-segment observations and independent events are available.


### Bhayli rainfall telemetry — current acquisition audit

The National Water Data Portal / Gujarat SW-GW hourly telemetry archive is already committed under `data/raw/rainfall/gujarat_sw_gw/`, with source URLs, retrieval dates, byte sizes and SHA-256 digests in its manifest. The existing inventory identifies 535 unique station locations, including 18 within 50 km of the Bhayli study centre. The closest inventory candidates in the 2021–2025 extract are Padra_1 (6.986 km; 4,164 records), Vadodara_1 (12.701 km; 546 records) and Anklav_1 (13.220 km; 731 records). These counts do not imply continuous coverage or hydrologic representativeness.

The existing temporal audit covers 83 station-period entries / 80 station names within 100 km and reports 23,832 duplicate timestamp rows and 37 negative rainfall records across that screened set. These are archive-wide QA findings, not counts attributed to the nearest stations. The inventory also contains extreme values that require source-unit, accumulation/counter and sensor-fault clarification. Do not use raw maxima as validated rainfall intensities. A station-level quality review and provider clarification are required before event extraction or rainfall-runoff calibration.

Agency request templates now exist:
- `docs/requests/GSW_GW_BHAYLI_TELEMETRY_METADATA_REQUEST.md` — confirm station coordinates, measurement semantics, timestamps, duplicates, negative values, quality flags and instrument history.
- `docs/requests/VMC_BHAYLI_RAINFALL_WATERLEVEL_REQUEST.md` — request municipal rainfall/water-level time series and timestamped road-waterlogging/closure records.
- `docs/requests/BMD_SAVAR_RAINFALL_DATA_REQUEST.md` — request relevant BMD station IDs and historical October 2023 rainfall, including the portal's historical-data restriction and research-use terms.

These are prepared request specifications only; no request has been sent and no new provider data has been obtained through them.


## 2026-12-09 — Event rainfall series and chain gates

- Added a provenance-preserving event interval builder to the rainfall observation pipeline. It groups by study area, event, station/cell, evidence class, source and product version; Savar and Bhayli and gauge/grid evidence cannot be pooled.
- Computes mean interval intensity only from the original accumulation and explicit duration; does not disaggregate intervals, fill gaps with zero, interpolate stations or infer runoff/depth/passability.
- Overlapping intervals block forcing eligibility. Suspect/unverified/missing readings remain visible but are not usable forcing. Event-series output is blocked if the source audit contains any invalid rows.
- Added unit tests for interval intensity, gaps, overlap blocking, missing/suspect readings, gridded context separation, study-area isolation and timestamp/interval consistency.
- Defined evidence gates for catchment association, drainage response, inundation validation, road passability and network impact. These are software/readiness gates, not claims that missing agency or field observations have been acquired.


## 2026-12-09 — Bhayli telemetry station QA v2

- Replaced the exploratory station audit with a conservative station-level QA workflow that groups records across the two archive files before duplicate detection.
- Duplicate timestamps and conflicting values are reported without median reduction or silent record removal. Timestamp cadence is measured rather than assumed hourly.
- Missing, negative, unparsed and >100 mm review-trigger records are separately reported. The extreme-value threshold is a review flag, not a physical limit or correction.
- Removed rolling rainfall totals from this audit because provider-confirmed accumulation semantics and timestamp timezone are not yet available.
- No station is promoted to event forcing. Provider metadata, event completeness, spatial representativeness and independent cross-checks remain required.
- Added synthetic regression tests and a reproducible QA specification. The large source archive is Git LFS-backed; the v2 script must be run with hydrated LFS objects to produce the station report.


## 2026-12-09 — Full Gujarat telemetry station QA v2 results

The conservative v2 audit was run against both hydrated National Water Data Portal / Gujarat SW-GW source archives using workflow run [48341621702](https://github.com/bhavyatuhin/wfeo/actions/runs/48341621702). The report artifact is `bhayli-telemetry-station-qa-v2` (90-day retention).

**Screening result:** 126,222 raw records across 80 unique station-location identities within 100 km of the Bhayli study centre. This is an inventory QA screen, not a set of event observations.

| QA measure | Result |
|---|---:|
| Stations with duplicate timestamp rows | 16 |
| Stations with conflicting duplicate-value groups | 16 |
| Stations with negative rainfall records | 13 |
| Negative rainfall records | 37 |
| Missing rainfall values | 0 |
| Stations with records above the 100 mm review trigger | 44 |
| Records above the 100 mm review trigger | 52,375 |
| Stations with at least 90% of timestamp intervals in the 45–75 minute band | 1 |
| Promoted rainfall forcing stations | 0 |

**Nearest station review:**

- `Padra_1` (6.986 km): 4,164 records; 3,573 records (85.8%) exceed the 100 mm review trigger; maximum 496.8 mm and median 496.3 mm. Its timestamp intervals fall in the 45–75 minute band only 71.7% of the time. No duplicate or negative rows were detected in this station's screened records, but the magnitude pattern and cadence require provider clarification.
- `Vadodara_1` (12.701 km): 546 records; no duplicate, negative, or >100 mm review-trigger records; maximum 54.5 mm and median 1.5 mm. Only 50.46% of intervals fall in the 45–75 minute band, and its sparse record span does not establish continuous coverage.
- `Anklav_1` (13.220 km): 731 records; nine records exceed the review trigger; maximum 893 mm and median 1.5 mm. Only 58.49% of intervals fall in the 45–75 minute band.

Across the archive, timezone and accumulation semantics remain unconfirmed. The single station passing the provisional cadence ratio screen (Ghoghamba, 59.809 km away) has only 32.19% descriptive hourly-slot coverage and has 7,228 records above the review trigger. It is not a forcing candidate.

**Decision:** none of Padra_1, Vadodara_1 or Anklav_1 is selected as a Bhayli event gauge. Request provider confirmation of sensor output meaning/units, accumulation window, timestamp timezone and cadence, quality flags, duplicate handling, negative-value semantics, instrument history and station metadata before event extraction. The 100 mm trigger is a review heuristic only; it does not diagnose the cause of a high value. No rainfall values have been corrected, removed, summed or temporally disaggregated.


## 2026-12-09 — Provider-confirmed station metadata gate

- Added a blank station metadata response template and validator for the provider fields needed before event-series review.
- The gate requires official station identity, coordinates, timezone, timestamp convention, measurement quantity/units, sampling and (where applicable) accumulation interval, missing/negative/duplicate semantics, quality flags, sensor and instrument model, calibration/maintenance references, operating period, relocation history, source terms and verifiable provider evidence.
- Cumulative-counter semantics require reset behaviour; `other` measurement quantities require a provider definition.
- Savar and Bhayli station identities are scoped separately. A successful metadata validation permits event-series review only and always reports zero forcing candidates.
- Updated the Gujarat SW-GW provider request draft with the full-archive station QA results. The request has not been submitted.


## 2026-12-09 — Savar agency acquisition leads

- Recorded BWDB catalogue availability for CL31 Savar rainfall (1962-04-01 to 2026-09-30), SW69 Savar/Dhaleswari manual and real-time water level, SW14.5 Nayarahat/Noarhat/Bangshi water level, and SW14.5 discharge.
- The manual and real-time catalogue entries for SW69 and SW14.5 have different coordinates and/or station names. They are preserved as separate source records pending BWDB identity confirmation.
- Prepared separate BWDB and BMD request drafts. BMD portal restrictions, historical-period eligibility, charges, and publication/redistribution terms must be confirmed before any request or purchase.
- No agency request was submitted, no payment was made, and no underlying Savar observations were downloaded. Catalogue availability is not an observation record or evidence of completeness.


## 2026-12-09 — Vertical control and road-observation evidence gate

- Added a vertical control-point register and validator. A point marked verified must have a named datum, benchmark authority/identifier, method, equipment calibration reference, stated horizontal/vertical accuracy, UTC observation timestamp, traceable evidence and checksum, and independent review.
- Updated drainage, road-crossing and flood-observation templates to record control-point links, accuracy and instrument provenance.
- Added stable road-segment linkage fields and road-network versioning to event/road observation templates. The incident location remains separate from the matched road segment and must retain its matching method, distance and confidence.
- Savar and Bhayli control networks remain separate; no vertical datum transformation is performed automatically.
- Actual field data acquisition remains subject to permissions and trained, qualified adult/institutional supervision. No hazardous or unsupervised field activity is part of this software milestone.


The vertical-control milestone now also includes `scripts/validate_survey_control_links.py`, which rejects absolute elevations without a verified benchmark in the same study area and an exact vertical-datum match. A separate transformation-record template is provided; no datum conversion is automated.


## 2026-12-11 — Independent validation evidence audit

The independent-source audit and evidence chronology are in docs/INDEPENDENT_VALIDATION_AUDIT.md.

### Findings
- **Savar:** Dhaka Tribune reported waterlogging-related vehicle disruption near the N5 / Mushroom Development Institute on 6 October 2023. The mapped point is a landmark proxy; the nearest OSM road centreline is a cartographic reference, not event GPS. ASF's local Sentinel-1 catalogue has 11 scenes intersecting the proxy, zero acquisitions on the reported local event date, and two same-geometry pre/post candidates (2–14 October and 5–17 October). No imagery has been downloaded or classified; no observed flood polygon or road depth exists.
- **Bhayli:** the 1 July 2019 article reports recurring early-monsoon waterlogging in TP-3/TP-4, but does not give an event date, flooded road, depth or duration. The two GeoJSON points are representative RERA parcel anchors, not event GPS. Nearby road features are not confirmed flooded. A separate 5 August article mentions Bhayli among peripheral areas affected after 31 July rain, but its specific road-cutoff example is at Undera.
- **Independent data:** official BBS, DGHS, LGED, RHD, Survey of India, Bharat Maps/Gram Manchitra, Census India, NIN-to-HFI, Vadodara district and NRSC source routes have been identified. None of the independent road/facility/boundary/population geometries has yet been acquired and matched to the project study circles.

### Scientific interpretation
The current accessibility and resilience outputs remain modelled analyses using WorldPop weights, OSM roads/facilities and indicative free-flow speeds. Edge-disjoint routes are topological redundancy, not necessarily hazard-independent routes. Intervention connectors remain hypothetical. No event-scale satellite flood classification or verified road-passability observation currently supports local hazard calibration.

The new audit script generates data/processed/independent_validation_audit_v1/ JSON, CSV, GeoJSON and Markdown outputs, including SHA-256 provenance and checks that publication dates are not misrepresented as event dates. The evidence map contains only media-location point proxies, not candidate flooded roads.


### DGHS Savar facility aggregate snapshot — 2026-12-11

The official DGHS Organization Summary currently displays 39,455 registry items nationally. Its Savar Upazila rows list 13 facility-type categories whose displayed counts sum to 259. The dated category snapshot is in `data/validation/dghs_savar_facility_type_counts_20261211.csv`; interpretation and caveats are in `docs/DGHS_SAVAR_FACILITY_AGGREGATE_AUDIT.md`. This is an upazila-wide aggregate, not a distinct-ID verified count or point inventory. It cannot be compared directly with the 98 OSM features or assigned to the project circle. The detailed Savar export, duplicate-ID review, operational-status checks and coordinate matching remain outstanding.

### Administrative population crosswalk update
BBS 2022 U01 provides union geocodes/population totals for 12 Savar unions, but no project-circle crosswalk or union polygon join is complete. Census India 2011 PCA TV lists Bhayli (OG) Ward 26 under Vadodara Municipal Corporation (location code 24 486 03898 802596 0026, MDDS 519925); the workbook and compatible ward polygon have not been acquired. These are independent aggregate benchmark leads, not a validated comparison with the WorldPop 100 m grid.

A reproducible intake protocol is now documented in `docs/ADMINISTRATIVE_POPULATION_BENCHMARK.md`, with `scripts/compare_admin_population_to_worldpop.py` and synthetic regression tests. The comparison is defined at matching administrative-unit boundaries and reports pixel-centre versus all-touched WorldPop sums, temporal mismatch and input hashes. It deliberately does not allocate administrative totals directly to the project circles. The official BBS tables, Census India workbook and matching boundary geometries remain unacquired; no benchmark result is claimed.


### Bhayli Sentinel-1 catalogue update
The ASF archive query returned five Sentinel-1A IW GRD scenes intersecting the project boundary (2 July, 14 July, 26 July, 31 August, 12 September 2019), all on the same descending path/frame/polarisation. No acquisition occurred on 31 July, and the first later scene was 31 days afterwards. This is not a usable event-specific pre/post pair for the TP-3/TP-4 report, whose publication date is not an event date. No imagery has been classified.


### Healthcare service taxonomy harmonization

The committed buffered OSM inventories contain 98 Savar features and 88 Bhayli features, but the service mix differs. A shared tag-priority classifier now distinguishes hospital/clinic/primary-care, dental/rehabilitation, pharmacy and diagnostic/ancillary groups. It corrects the Bhayli physiotherapist feature tagged with broad `amenity=hospital` and keeps four `healthcare=centre` features as primary-care centres. The broad legacy metric still includes all mapped healthcare features; the new `service_type_access_metrics` reports separate groups. Current tag-derived counts and caveats are in `docs/HEALTHCARE_SERVICE_TAXONOMY.md`. These are OSM tag classifications, not independently verified service or capacity records. Both study workflows now validate that category counts reconcile to source feature totals.


### Service-specific healthcare access outputs regenerated

The Savar and Bhayli population-access workflows have now regenerated and committed the shared-taxonomy outputs. Savar's mean nearest-service network distance is 1,176 m for hospital/clinic/primary-care, 1,710 m for dental/rehabilitation, 849 m for pharmacies and 3,093 m for the diagnostic/ancillary group. Bhayli's corresponding means are 923 m for hospital/clinic/primary-care and 3,348 m for dental/rehabilitation. All are population-weighted network distances, not travel times. Full counts, unique snapped seed counts and limitations are recorded in `docs/HEALTHCARE_SERVICE_TAXONOMY.md`. The all-mapped-feature baseline remains broader than hospital access; no facility capacity, operational status, public eligibility or emergency capability is independently verified.


### DGHS facility reconciliation tooling

A conservative DGHS-to-OSM candidate matcher is now available at `scripts/reconcile_dghs_osm_facilities.py`, with a blank export template, synthetic regression tests and a documented review protocol. It filters to exact district/upazila values, checks service-type compatibility, prefers exact registry codes, and keeps every candidate unverified for manual review. The detailed Savar DGHS Organization List export has not yet been archived, so the tool has not been run against real registry records and no individual DGHS-to-OSM match is claimed.
