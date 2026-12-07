# Research status and evidence register

Last updated: 2026-12-07  
Repository revision at time of update: a597038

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

Large files are tracked through Git LFS. The successful local push reported 133 LFS objects (2.0 GB) uploaded. GitHub's repository tree and file API show the committed LFS pointers. The GitHub Actions workflow currently checks out with LFS disabled, so CI is not yet a remote binary-integrity test.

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

### Rainfall evidence

- The Gujarat telemetry series has substantial quality and temporal-coverage concerns. The nearest Padra_1 station is about 6.99 km away, but 85.8% of its 4,164 records are at or above 400 mm and the series has repeated values/cadence issues. It is rejected for design use pending source clarification.
- The IIT Madras IDF portal capture is for a point about 3.8 km southeast of the Bhayli project centre. It contains nine durations (1–72 h) and six return periods (2–100 years), with historical/lower/upper tables.
- The IDF portal capture is regional model output; its baseline period is not stated in the captured source notes. It is not a site-calibrated design storm, and no peak discharge should be claimed without validated catchments, time of concentration, runoff parameters and applicable local design standards.

## 4. Savar — current evidence

Savar has a project-defined candidate boundary, Copernicus DEM input, terrain/slope products, hydrology outputs, hydrology-conditioning sensitivity outputs and robustness rasters. Regional Bangladesh OSM data is stored in the repository.

The current committed analysis set is less developed than Bhayli's engineering investigation. Do not imply that Savar has the same level of road-candidate, service-access or rainfall validation. The next Savar work should establish a reproducible local road/facility network, validate its boundary and drainage context, and document comparable screening outputs.

## 5. What is not established

- No verified Sentinel-1/GFM event-specific flood extent is currently registered as an observed-flood layer.
- No field-verified road closure, flood depth, culvert condition, drain capacity or hydraulic crossing has been established.
- No calibrated hydrodynamic model or flood-depth forecast is available.
- No validated population-impact estimate or budget-optimized intervention ranking is complete.
- Mapped OSM roads, facilities, waterways and fords are context data and may be incomplete or mis-tagged.
- The candidate circular boundaries are not official administrative boundaries.

## 6. CI verification (2026-12-07)

Latest GitHub Actions run: [47840569972](https://github.com/bhavyatuhin/wfeo/actions/runs/47840569972) — **success** on commit `be3e022`. Frontend typecheck, tests and production build passed. Backend Ruff lint and format checks passed; pytest passed with 117 tests and 2 opt-in live-network tests deselected. The default test command excludes tests marked `network`; run those separately and deliberately when external OSM services can be queried safely.

The CI checkout does not hydrate the 2 GB Git LFS archive. The dataset catalog now treats unhydrated LFS pointer stubs as unavailable rather than malformed. Local users should run `git lfs pull` to make those datasets available. This keeps normal CI fast and avoids downloading the entire archive on every code push.

## 7. Immediate next research priorities

1. Validate the two candidate boundaries visually and document why each geography is suitable.
2. Audit the raw source packages and produce a checksum-backed source manifest with retrieval dates, licences and extraction extents.
3. Build comparable road/facility graph baselines for Savar and Bhayli, including topology and OSM completeness audits.
4. Conduct field or authoritative-source verification of the highest-priority Bhayli candidate crossings before assigning engineering risk.
5. Obtain defensible event-based rainfall and flood observations; keep rejected telemetry out of design calculations.
6. Wire validated terrain/road evidence into the application with clear evidence labels, provenance and uncertainty.
7. Repair backend CI lint failures and then run the complete backend test suite. Frontend typecheck, tests and production build passed in the 2026-12-07 GitHub Actions run.

## 8. Evidence language

Use:
- “terrain-derived drainage screening”
- “candidate road-investigation zone”
- “mapped OSM ford”
- “hypothetical edge-closure scenario”
- “regional IDF portal estimate”
- “mapped facility context”

Do not use “observed flood hotspot”, “confirmed flood-prone road”, “validated catchment”, “culvert failure”, “flood prediction” or “design discharge” unless new evidence and validation support those claims.
