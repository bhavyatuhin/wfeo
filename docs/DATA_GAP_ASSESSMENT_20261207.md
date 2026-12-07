# R-ACCESS data and engineering gap assessment

**Review date:** 2026-12-08  
**Repository:** bhavyatuhin/wfeo, main  
**Purpose:** map current evidence and missing data against WFEO 2027 Challenge 4 and the two independent case studies.

## 1. Executive finding

The project is not short of GIS outputs. It already has road geometry, DEM terrain processing, D8 flow accumulation, conditioning sensitivity, road/waterway screening, facility inventories, Bhayli catchment candidates, and a hypothetical healthcare-route disruption test.

The main weakness is the gap between **screening evidence** and **field-verifiable infrastructure evidence**. We do not yet have complete, current, georeferenced drain/culvert assets, invert levels, cross-sections, road levels, dated local water depths, operational closure records, or a verified event-specific flood polygon. Those are the data needed to move from a plausible map to a defensible engineering assessment.

The immediate strategy is therefore:
1. Verify the bytes of the existing LFS archive and produce a current inventory.
2. Acquire/record authoritative local road, drainage, water-level and flood-event sources.
3. Upgrade the two road-network disruption analyses so both study areas can be tested.
4. Build a field-survey-ready drainage/road asset register and an honest small prototype.
5. Keep the hydraulic design boundary explicit: do not run or claim calibrated drainage hydraulics without the required surveyed inputs and boundary conditions.

## 2. Challenge 4 requirements translated into project evidence

The official challenge requires a technical design, feasibility study and small prototype, with judging focused on innovation (15%), engineering design/technical quality (20%), feasibility/practical implementation (20%), affordability/sustainability (15%), inclusion/scalability/societal impact (20%) and prototype functionality/demonstration (10%). The submission also requires a five-minute video and written English submission by 12 December 2026, 23:59 UTC.

| Challenge requirement | Current evidence | Remaining gap |
|---|---|---|
| Technical design | R-ACCESS architecture, alert state machine, roles, communications and 4R mapping in docs/TECHNICAL_DESIGN.md | Add site-specific data interfaces and a measured pilot test protocol; no installed sensor |
| Feasibility | Desktop BOM and engineering feasibility discussion in docs/FEASIBILITY_STUDY.md | Quotes, installation/recurring costs, power sizing, local maintenance and radio compliance not validated |
| Working prototype | React Operations workflow with synthetic sensor data, UNKNOWN/stale handling and a precomputed Bhayli ford scenario | No live ingestion; network result is not dynamically recalculated in the UI |
| Engineering quality | Terrain/hydrology screening, road inventories, Bhayli candidate basins and a route stress test | No surveyed drainage structures, hydraulic calibration, road elevation/culvert measurements or observed closure validation |
| Inclusion and impact | Essential-service framing and mapped healthcare facilities | No population-weighted accessibility, service operating status, vulnerable-group data or local-language warning test |
| Scalability and affordability | Modular low-cost sensing concept | No Bangladesh-specific BOM, multi-site maintenance plan or authority ownership agreement |

## 3. Current repository evidence

The current Git tree contains 421 tracked file blobs, including 21 raw-data files, 264 processed-data files, 42 research scripts, 40 backend files and 16 frontend files. The data directories contain 285 raw/processed files. These are Git tree counts, not a current hydrated file-size inventory.

### Bhayli P1 engineering update (2026-12-08)

The P1 priority remains the three existing candidate sites: C29FA48608 (OSM way 918117103), C6941365ED (way 371443349) and 37070D13C7 (way 927080317). A new reproducible workflow now diagnoses local D8 routing stability around their fixed raster outlets using the four existing depression-conditioning scenarios.

Key results:

- Outlet D8 direction codes are not stable across all four scenarios for C29FA48608 and C6941365ED. C37070D13C7's outlet code is stable, but only 56.0% of valid cells in its roughly 1 km square local window agree across all four scenarios.
- Local D8 code agreement is 72.9% for C29FA48608, 54.7% for C6941365ED and 56.0% for 37070D13C7. These percentages measure scenario agreement, not probability of correctness.
- The nearest mapped OSM waterway line is 2.16–2.98 km from the three representative candidate points; nearest mapped waterbody features are 0.45–0.79 km away. The waterway layer has only one line feature in the surrounding context. This is a hydrography-completeness warning, not evidence that drains or channels are absent.
- C694 and C370 remain nearly identical catchments in several deeper-fill scenarios but are disjoint in the 0.5 m scenario. They must not be treated as independent, validated watersheds.

The workflow, outputs and site-specific field protocol are now committed. It verifies required LFS inputs are hydrated, validates raster-grid alignment, exports a GeoJSON with three outlet points and uploads a run artifact. The repository CI passed on the script/workflow commits; a subsequent output-publishing attempt encountered a concurrent update to `main`, so the workflow's commit step is being hardened with fetch/rebase/push retries. The analytical run and GeoJSON schema validation succeeded before that push race.

**Immediate engineering decision:** do not use these catchment polygons to calculate peak discharge. The next physical investigation is to locate the real drainage feature and survey its road/ditch/culvert/outfall levels at each P1 site. The field protocol is `docs/BHAYLI_P1_FIELD_VALIDATION_PROTOCOL.md`. No field observations are claimed.

### Bhayli network topology and population weighting update (2026-12-08)

**Road-network topology — fixed for the active Bhayli routing input**
- The earlier clipped road layer retained original OSM node IDs after geometry clipping. Audit: 12 node IDs with endpoint spread over 1 m; maximum 110.74 m. The worst node's two clipped endpoints lie on the project-circle boundary while its original PBF node is about 9.76 m outside the circle.
- Rebuilt from the regional Western Zone OSM PBF with a 3 km acquisition bbox and a 2 km analysis buffer. Complete road segments are retained; no geometry clipping at the study boundary.
- Corrected inventory: 23,302 road segments, 5,150 unique ways, 20,749 graph nodes, 41,828 directed edges, 88 mapped healthcare/emergency features. Node endpoint spread >1 m: zero; maximum: 0.00 m.
- Bhayli network disruption API and population analysis now use the buffered graph. The old clipped layer is retained for historical reproducibility.

**Population-weighted access — first modelled baseline**
- WorldPop Global2 R2025A constrained population, 100 m, 2025, CC BY 4.0, exact project polygon total 73,123.52.
- 72,843.40 modelled residents (99.62%) have a route to a mapped healthcare/emergency feature in the current OSM graph; 280.12 (0.38%) do not. This is graph reachability, not verified real-world access.
- Under the hypothetical ford closure, no additional population becomes unreachable; 83.01 modelled residents have a longer nearest-healthcare network distance, and 54.30 have a detour above 100 m. The population-weighted mean distance changes from 922.77 m to 922.86 m.
- The 280.12 with no route are in two small disconnected residential OSM components: way 1305401271 (217.14 population weight; nearest healthcare-connected component 214 m away) and way 929704232 (62.98; 1,112 m away). These are priority road-connectivity verification sites, not proof that the residents are isolated.
- About 2,397 modelled people are in population cells more than 100 m from the nearest mapped driving-road node; about 60 are more than 250 m away. This remains an OSM coverage and raster-allocation warning.

**Recomputed ford scenario**
- Uses 88 mapped healthcare/emergency features in the 2 km buffer.
- Origin-to-facility: 87/88 reachable in baseline and closure; 0 newly unreachable; 87 routes longer, with positive detours 105.47–274.51 m.
- Facility-to-origin: 88/88 reachable in baseline and closure; 0 newly unreachable; 88 routes longer, with positive detours 108.80–274.51 m.
- Closure is still hypothetical and does not establish an observed flood closure, watercourse, hydraulic significance or travel time.

**Remaining Bhayli gaps**
1. Field-check the two disconnected residential components and the cells with high road snap distances; do not invent connector links.
2. Verify all mapped healthcare features, public entrances and service status.
3. Obtain VMC-approved/as-built drainage and culvert records, georeference them and survey invert/crown/outfall levels.
4. Verify the ford's physical structure, connected watercourse and passability.
5. Keep walking access as a separate network mode; the current analysis is emergency-driving-network distance only.

Detailed report: `reports/BHAYLI_NETWORK_TOPOLOGY_REMEDIATION_20261208.md`.

### Savar, Bangladesh

**Available**
- Project-defined candidate study boundary; not an official administrative boundary.
- Copernicus DEM at approximately 30 m, projected to EPSG:32646, with 5 km processing buffer.
- D8 terrain/hydrology products and depression-conditioning sensitivity scenarios.
- OSM-derived driving network: 5,930 road records, 5,467 network nodes and 168.683 km of clipped road geometry.
- OSM-derived mapped facilities: 95 healthcare features and 118 essential features.
- Seven mapped OSM waterway features in the current screening summary.
- Official BWDB tidal gauge SW69 (Savar, Dhaleswari) metadata is now georeferenced at 23.8403 N, 90.2439 E. The station is about 1.55 km from the project centre and inside the project-defined circle; the availability report lists observations from 1945-04-01 to 2026-09-30. The station is a river-stage boundary/context source, not a local storm-drain level sensor. The actual time series has not yet been acquired.
- Terrain-derived corridor intersections and road/waterway proximity screening.
- A reproducible N5 road-network stress test is now committed: removing the single 111.08 m OSM segment nearest the media-reported 2023 event landmark increases event-to-healthcare route distance for 30 of 95 mapped healthcare features; all 95 remain reachable. Median detour among affected routes is 322.77 m. This is a hypothetical full-segment closure, not an observed closure.
- One 6 October 2023 media-reported waterlogging incident near the Mushroom Development Institute / Savar bus stand on N5. The point is a landmark proxy, not event GPS; no depth or surveyed flood polygon is available.

**Important limitation**
The Savar transport network now has a first reproducible N5 event-location stress test: a single 111.08 m OSM segment is removed, 30 of 95 event-side healthcare routes become longer, and none become newly unreachable. The event landmark is about 57 m from the selected road segment, and the closure is hypothetical. This is not a field-validated closure or yet a shared dynamic API/UI engine. The existing 30 m terrain outputs do not resolve roadside drains, culverts, kerbs, embankment levels or drain capacity. OSM waterway lines are not a drainage-asset survey.

**Authoritative acquisition leads**
- LGED's public GIS map exposes a Savar Upazila selector and layers including LGED roads, national roads, railways, embankments, waterbodies and health centres. Compare those with the current OSM inventory and record any access/export constraints.
- LGED's Road and Structure Database Management System describes road attributes such as condition, IRI, AADT, construction/maintenance history, bridges, culverts and socio-economic facilities. Seek an authorised study-area extract.
- BWDB Hydrology and FFWC provide water-level, rainfall, discharge, warning and forecast pathways. The official station availability report identifies SW69 Savar on the tidal Dhaleswari, with data availability from 1945-04-01 to 2026-09-30. Its station point is within the project-defined circle. Obtain the actual SW69 time series, verify datum and sampling interval, and use it as river-stage boundary context only; it is not a local storm-drain water level.
- The DWASA Stormwater Drainage Master Plan (May 2016) identifies Savar as a 218.31 km² drainage management zone with 50 sub-catchments, including Savar Paurashava, Ashulia, Kashimpur and Banagram, and lists 20 proposed zone projects. This is valuable planning context but is much larger than the project circle, is dated, and is not an as-built asset inventory. The Savar-specific zone map and relevant Annex-B / Annex-K materials should be obtained before digitising.

### Bhayli, Vadodara, India

**Additional documentary drainage evidence (not an as-built asset layer)**
- A public mirror of VMC tender 590/2026-27 for Bhayali TP 04, FP 157 includes a separate storm-water layout drawing. The legend states one 300 mm RCC NP2 pipe (245.47 running metres), 12 catch pits and one percolation well. The drawing is undated, purpose REVIEW, scale NTS and has no georeferenced coordinates. It is not confirmed as constructed and is not yet spatially linked to any P1 candidate. A documentary register is committed at `data/processed/bhayli/engineering/documentary_drainage_design_evidence_v1.csv`; see `docs/BHAYLI_P1_FIELD_VALIDATION_PROTOCOL.md`. The actual P1 drain/culvert geometry and levels remain missing.

**Available**
- Project-defined candidate boundary and Copernicus DEM terrain inputs.
- A 15 km, 30 m DEM mosaic in EPSG:32643; D8 hydrology and four depression-conditioning scenarios.
- OSM road inventory: 6,148 road records, 5,333 nodes and approximately 200.691 km of clipped road geometry.
- ESA WorldCover 2021 land-cover context.
- Slope, relative-elevation and distance-to-mapped-water proxies; road exposure and overlap screens.
- Three leading road/flow candidate sites with catchment delineation across four scenarios.
- A field-investigation register and mapped-ford evidence review.
- Hypothetical removal of the mapped OSM ford changes ten healthcare routes; all ten remain reachable, with detours of roughly 109–275 m. This is a network stress test, not an observed closure.
- 2019 TP-3/TP-4 waterlogging context, represented with area-level media evidence and representative anchors, not surveyed flood polygons.
- Two recent 2026 area-level media reports: 24 people were reportedly evacuated from waterlogged areas in Bhayli (25 July publication), and VMC later deployed pumps in Bhayli and Bil where stormwater infrastructure was reported incomplete (1 August publication). These are not geocoded event points, measured depths or surveyed drain records.

**Critical sensitivity**
The candidate catchments are strongly dependent on depression conditioning. At two nearby candidate points, contributing areas range from around 1 ha in the shallow-fill scenario to more than 6,200 ha in the unlimited-fill scenario, with near-identical basins in several deeper-fill scenarios. Those values cannot be used as validated design watersheds or discharge inputs. Preserve the complete sensitivity results and use them only to prioritize inspection.

**Authoritative acquisition leads**
- VMC's official Storm Water Drainage Project PDF describes pipe and rectangular drains, rehabilitated natural kaans and ponds. Its project list includes rehabilitation from Gotri Talav to Bhayli Kaans and Bhayli-related kaans work. The document is dated 2013; it is historic planning/work context, not proof of current asset location, completion or condition.
- NITI Aayog's 2025 account of Vadodara's municipal GIS reports road, property, stormwater-line, utility and sensor layers. The underlying GIS data is not openly downloadable from the article; seek an authorised VMC extract for the Bhayli study area.
- GSDMA's 2024-25 Vadodara District Disaster Management Plan supplies official regional hazard and response context.
- VMC's rainfall sensor page exposes station labels and recent interval totals; the snapshot reviewed displayed data dated 30 November 2026, seven days older than this review. Station coordinates and export access are not confirmed. VMC's linked water-level statistics page was inaccessible during this review. Treat these as acquisition leads, not integrated Bhayli observations.
- NRSC/ISRO's 28 August 2024 rapid Sentinel-1A map identifies rain-affected / standing-water / high-moisture areas in parts of Vadodara district. It explicitly states that the interpretation is preliminary and unverified. It has not been georeferenced and intersected with the Bhayli project boundary; it is not currently a Bhayli flood layer.
- Bhuvan/NRSC offers flood-vulnerability, drainage, waterbody and historical waterlogging themes, plus CartoDEM products. Some thematic layers are coarse or historic; higher-resolution DEM access can require policy clearance.

## 4. Cross-study data gaps, ranked

| Priority | Missing evidence | Why it matters | Best next source / action |
|---|---|---|---|
| P0 | Verified LFS hydration and SHA-256 inventory | Cannot claim reproducibility or trust that the full research archive is present locally | New GitHub Actions data-integrity workflow; inspect artifact and failure logs |
| P0 | Current authoritative road inventory cross-check | OSM may omit/ misclassify important roads and structures | LGED GIS/RSDMS for Savar; VMC GIS for Bhayli |
| P0 | Actual drain, khal/kaan, culvert and outfall assets | Terrain flow lines do not represent engineered drainage or hydraulic connectivity | DWASA zone maps/annexes for Savar; VMC stormwater GIS/as-built drawings for Bhayli |
| P0 | Shared dynamic route engine and comparable scenario semantics | Savar N5 and Bhayli ford stress tests now exist as separate research scripts; they are not yet one reusable backend service or a dynamic UI workflow, and neither validates an observed closure | Unify graph loading, edge-closure/penalty scenarios, route recomputation, provenance and accessibility metrics; test both case studies separately |
| P1 | Dated, georeferenced flood/waterlogging events | Needed to test susceptibility and road-screening claims | Local authority incident records, NRSC/ISRO, Sentinel-1 catalogue, geotagged field evidence |
| P1 | Rainfall and water-level time series | Needed to connect a disruption to forcing and timing | Request BWDB SW69 for Savar; confirm VMC rainfall/water-level sensor station IDs, coordinates and downloadable time series for Bhayli; IMERG only as coarse event context |
| P1 | Road/bridge/culvert elevations and condition | Road exposure depends on local low points and structure geometry | LGED/RHD/VMC asset records and field survey |
| P1 | Population and service-capacity data | Needed to estimate who loses access, not just how far routes change | WorldPop or official census grid; verify year, variant, licence and uncertainty |
| P2 | High-resolution terrain and surveyed drainage cross-sections | Needed for local drainage design or calibrated hydraulic modelling | LiDAR/photogrammetry/RTK/total-station survey through local authorities or field partner |
| P2 | Traffic and multimodal data | Needed for realistic travel time, demand and alternate mode resilience | LGED/RHD AADT, VMC traffic/transport records, field counts; do not invent speeds |
| P2 | Maintenance and operating data | Needed for resourcefulness/rapidity and practical implementation | Drain-cleaning schedules, pump logs, asset condition, caretaker roles and response SOPs |

## 5. What a real drainage dataset must contain

For each drain, khal/kaan, culvert, inlet, outfall, pump or gate, the minimum useful register is:

- Stable asset ID, asset type, managing authority and source document.
- Geometry with coordinate reference system and survey date.
- Upstream/downstream connectivity and receiving waterbody.
- Invert levels and vertical datum; cover/road level where relevant.
- Cross-section dimensions, material, length and design/observed capacity where known.
- Condition, silt depth/blockage, last inspection and maintenance date.
- Pump curve/capacity, gate/sluice operating rules and power dependency where relevant.
- Evidence class: official GIS, as-built drawing, field surveyed, OSM context, or inferred proxy.
- Confidence, limitations, source URL/document and checksum.

Do not fill unknown attributes with assumed values. An unknown drain invert is not zero; an unmapped drain is not proof of no drain.

## 6. Engineering implementation plan

### WP02 — Data provenance and official layer acquisition
- Finish the automated LFS inventory and SHA-256 verification.
- Compare LGED road/waterbody layers against Savar OSM; request VMC road/stormwater GIS extract for Bhayli.
- Obtain the Savar zone maps/annexes from the DWASA 2016 plan and VMC as-built drawings for Gotri–Bhayli kaans.
- Request BWDB SW69 historical water-level observations for 2023 and 2026 monsoon periods, including quality flags, time zone, vertical datum and missing-data notes.
- Create a source-specific manifest for each downloaded file; record whether the asset is official, historic, OSM, remote-sensing, media-reported or field-surveyed.
- Keep all data in its own case-study directory and preserve raw source files.

### WP03 — Comparable dynamic road-access engine
- Use the existing road geometries and facility records to build separate Savar and Bhayli routable graphs.
- Implement edge closure/penalty scenarios on a temporary graph, recompute shortest paths and compare reachable facilities, detour distances and disconnected destinations. The research scripts already demonstrate one closure case in each study area; connect the typed frontend client to a deployed backend, preserve the explicit precomputed fallback, and validate both case studies separately.
- Record edge IDs, closure basis, graph date, snap distances and routing assumptions.
- Test against hand-solvable graphs; never silently fall back to a hardcoded result.
- Keep observed incident replay, terrain-screening scenario and arbitrary hypothetical closure as distinct scenario types.

### WP04 — Drainage and road field-investigation register
- Build a common schema for drains, culverts, bridges, road low points, water-level sites and outfalls.
- Populate only assets supported by authoritative drawings/GIS or verified field evidence.
- Rank survey priorities by convergence of independent evidence: terrain screening, mapped watercourse, reported event, road criticality and essential-service consequence.
- Mark every unsurveyed attribute as unknown.

### WP05 — Event evidence and population/service impact
- Search Sentinel-1 acquisition catalogues for actual pre/post-event pairs before choosing events.
- Assess NRSC 2024 map georeferencing and overlap before using it in Bhayli.
- Add dated rainfall and water-level series only after station relevance and temporal quality checks.
- Add population-weighted access only after choosing an appropriate population grid and service thresholds.

### WP06 — Submission-grade prototype and feasibility
- Make the route disruption calculation dynamic in the prototype.
- Keep sensor readings synthetic and clearly labelled until a field sensor exists.
- Add a field-survey form / evidence register, operator confirmation, alternate-route review and reopening record.
- Add Savar transferability and a Bangladesh-specific cost/maintenance comparison; do not reuse India prices as Bangladesh quotes.
- Measure the prototype's actual test performance and document limitations.

## 7. Field data collection package

A field-survey protocol and three blank, machine-readable CSV templates have been added:
- docs/FIELD_SURVEY_PROTOCOL.md
- data/templates/drainage_asset_register_template.csv
- data/templates/road_crossing_survey_template.csv
- data/templates/flood_incident_observation_template.csv

They intentionally contain headers only. No drain, culvert, road level or flood observation has been invented. Records should be added only after an authorised source or safe field survey supports them.

## 8. Decision on hydraulic modelling

Do **not** build an EPA-SWMM/HEC-RAS model yet and do not publish design discharge or flood-depth outputs from the present 30 m DEM alone. The current project lacks a verified drain network with invert levels and cross-sections, reliable local rainfall inputs, outfall boundary conditions, pump/gate operating data and calibration observations.

A defensible near-term engineering output is a **drainage and road-structure investigation plan**, linked to road-network consequences. A hydraulic model can follow when those measurements exist.

## 9. Acceptance criteria before calling the project engineering-ready

- Every major map layer and result has an input source, acquisition date, processing script, parameters, software version, output path and SHA-256.
- Required LFS assets hydrate and match their Git pointer SHA-256 and declared size.
- Official road/drainage layers are compared with OSM and discrepancies are documented.
- Both study areas have tested baseline and disrupted road-access calculations.
- No candidate terrain corridor is described as a confirmed drain, flood channel or road closure without independent evidence.
- Observed, susceptibility, context, simulated and synthetic evidence remain separate in the API and UI.
- The feasibility study distinguishes quoted prices, planning allowances, excluded costs and unknown deployment costs.
- The five-minute demo shows a complete, reproducible scenario without presenting synthetic data as live.

## 10. Sources checked

- WFEO Challenge 4: https://worldengineeringday.net/hackathon/2027-challenge-4/
- LGED GIS public map: https://gis.lged.gov.bd/Map/Public/published-map
- LGED RSDMS: https://rsdms.lged.gov.bd/home/landingpage
- BWDB Hydrology: https://www.hydrology.bwdb.gov.bd/
- FFWC API: https://api.ffwc.gov.bd/
- DWASA Stormwater Drainage Master Plan (2016): https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-dwasa/2024/12/aa79c87dbcba401fa98d6350b9f8041e.pdf
- VMC Storm Water Drainage Project: https://vmc.gov.in/pdf/StromWaterDrainage.pdf
- NITI Aayog, Vadodara GIS (2025): https://frontiertech.niti.gov.in/story/security-on-the-map-how-vadodaras-gis-system-is-reinventing-urban-safety/
- GSDMA Vadodara DDMP 2024-25: https://gsdma.org/uploads/Assets/ddmp2024/vadodara-ddmp-202406202024042349171.pdf
- NRSC/ISRO Vadodara district rapid mapping (28 Aug 2024): https://bhuvan-app1.nrsc.gov.in/disaster/usrtasks/flood/doc/GJ_2024_28_08_VAP.pdf
- NRSC National Flood Vulnerability portal: https://bhuvan-app1.nrsc.gov.in/nfvas/
- NRSC CartoDEM: https://www.nrsc.gov.in/nrscnew/Dataproducts_Thematic_cartodem.php?lang_code=en
- NASA GPM IMERG: https://gpm.nasa.gov/data/imerg
