# Research status and evidence register

Last updated: 2026-12-07  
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

Baseline GitHub Actions validation for the research-results revision: [47854419075](https://github.com/bhavyatuhin/wfeo/actions/runs/47854419075) — **success** on commit `f51d39f`. Subsequent WP01 documentation-only commits also triggered CI; the audit record links the run for the WP01 commit. CI runs the backend and frontend code-quality/test/build checks defined in `.github/workflows/ci.yml`.

The CI checkout does not hydrate the Git LFS archive. A successful CI run is therefore evidence that the code checks passed, not proof that every remote LFS object is downloadable or that its hydrated bytes match the pointer's SHA-256. The repository tree contains LFS pointer stubs for representative GeoTIFF, CSV, PBF and ZIP assets; their pointer metadata can be read through GitHub, but the underlying binary objects were not downloaded and independently re-hashed during this audit. Local users should run `git lfs pull` and verify required assets before data-dependent workflows.


## 7. Immediate next research priorities

1. Investigate the large change in C694/C370 contributing area between 0.5 m, 1 m, 2 m and unlimited depression filling; do not choose a design catchment from the current range.
2. Verify the three snapped road/flow-overlap locations against higher-resolution imagery, mapped waterways and field or authoritative drainage evidence.
3. Treat C694 and C370 as potentially overlapping sites in the 1–2 m scenarios; establish whether they are two road crossings on one drainage corridor before counting independent catchments or impacts.
4. Only after outlet and catchment assumptions are defensible, run bounded rainfall–runoff sensitivity using the regional IDF data, explicit runoff coefficients and time-of-concentration assumptions. Do not label outputs as design discharge without applicable standards and validation.
5. Build comparable road/facility graph baselines and terrain-screening outputs for Savar, keeping its case study separate from Bhayli.
6. Validate the two project-defined study boundaries and produce a checksum-backed source manifest with retrieval dates, licences and extraction extents.
7. Integrate the verified catchment and road evidence into the map with scenario controls, provenance, uncertainty and clear distinctions between screening, observations and hypothetical scenarios.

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

- A full GitHub Actions LFS hydration and SHA-256 audit was introduced in `.github/workflows/data-integrity-audit.yml`; its generated CSV/JSON/Markdown inventory is uploaded as a workflow artifact.
- The first full run hydrated the archive and verified 139 LFS objects with zero hash or size mismatches. One small 509-byte Savar evidence CSV was matched by the global `*.csv` LFS attribute despite being stored as an ordinary Git blob. It has been explicitly exempted from LFS in `.gitattributes`; the corrected full audit is rerunning.
- The previous statement that no derived layers existed has been corrected in `DATA_SOURCES.md`. Current products include both-study-area terrain/hydrology and road screening, plus Bhayli catchment and route stress-test outputs.
- Official acquisition leads and ranked evidence gaps are recorded in [DATA_GAP_ASSESSMENT_20261207.md](DATA_GAP_ASSESSMENT_20261207.md). The highest-priority missing assets are authoritative drain/culvert geometry and levels, comparable Savar network disruption analysis, dated event flood evidence, rainfall/water-level observations and population-weighted accessibility.
- This section records a repository review, not proof that the official source datasets have already been acquired or that any hydraulic model is calibrated.
