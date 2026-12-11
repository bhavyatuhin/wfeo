# Phase tracker

Legend: [x] done and verified by execution, [ ] not done, [~] done but unverified.
Every phase ends at a **review gate**; the next phase starts only on explicit approval.

## WFEO submission sprint control

The controlling deadline and judging-aligned work packages are in [SUBMISSION_EXECUTION_PLAN.md](SUBMISSION_EXECUTION_PLAN.md). Proposed solution: **R-ACCESS — Resilient Access Continuity and Early-warning Support System**.

- [x] Official Challenge 4 brief reviewed; deliverables, scoring weights, team rules and deadline recorded.
- [x] Existing research and prototype gaps assessed against the rubric.
- [x] Submission execution plan committed; README linked to it.
- [x] R-ACCESS technical design documented in `docs/TECHNICAL_DESIGN.md`.
- [x] Preliminary India retail-based BOM and feasibility study documented in `docs/FEASIBILITY_STUDY.md` and `submission/bill_of_materials.csv`; installation and recurring costs remain unquoted.
- [x] Human-supervised synthetic incident workflow implemented in the Operations tab with alert thresholds, outage/unknown handling, operator review, demo field-check and Bhayli hypothetical closure result; frontend tests pass.
- [x] English submission draft, evidence register, five-minute script and storyboard committed under `submission/`.
- [x] Local documentary context reviewed for both study areas.
- [x] First road-specific Savar event geolocated: 6 Oct 2023 reported waterlogging/traffic disruption near Mushroom Development Institute on N5; landmark-based location proxy and nearest OSM road reference committed as GeoJSON and added to the map layer. Exact event GPS/depth/polygon remain unavailable.
- [x] Cross-checked the N5 event proxy against existing terrain/waterway screening: 278.5 m to nearest sensitive 10 ha road corridor, 925 m to nearest sensitive 100 ha road corridor, 1.83 km to nearest stable corridor and 1.16 km to nearest mapped OSM waterway. No direct corridor overlap at the event proxy; this flags possible local drainage/runoff mechanisms but does not establish cause.
- [x] Bhayli TP-3/TP-4 area-level waterlogging report narrowed to nearby road candidates using representative RERA parcel anchors: TP-3 nearest local road 74.7 m; TP-4 nearest named Vasna–Bhayli Main Road 133.9 m, with a 5.31 m segment in the sensitive 10 ha corridor. These roads remain unconfirmed flood sites.
- [ ] Record final five-minute video, add registered team photo, verify team eligibility and upload/confirm the Zealous submission.

Do not mark a work package complete until the corresponding output is committed and verified. The challenge deadline is 2026-12-12 23:59 UTC (2026-12-13 05:59 Bangladesh time).

## Current state

**Project status: research foundation complete; competition prototype and submission drafting in progress.** The original Phase 0-only status is obsolete.

Two independent working candidate study areas are now in the repository: Savar, Bangladesh and Bhayli, Vadodara, India (approximately 14 km² each). Both boundaries are project-defined circles and remain pending visual/geographic validation.

Raw source data and processed engineering outputs are committed, with large files stored in Git LFS. Bhayli currently has the more extensive engineering investigation: terrain-conditioning sensitivity, candidate road-investigation zones, candidate-site prioritisation, mapped-ford review and a hypothetical healthcare-route closure comparison. Savar now has a complete-segment 2 km buffered OSM extract with 13,993 road features, 1,523 ways, 13,137 graph endpoint IDs and 98 mapped healthcare features; the earlier 5,930-segment clipped network is retained as a before-state. The backend reference scenario uses the buffered inputs. The Savar event-origin v3 route matrix and comparable Savar/Bhayli topology audit are generated and committed. The audit found zero endpoint disagreement in both buffered graphs and flagged 2 Savar / 14 Bhayli near-miss endpoint pairs for review only. The N5 closure remains hypothetical.

See [docs/RESEARCH_STATUS.md](docs/RESEARCH_STATUS.md) for the evidence register, current numerical results and limitations.

## Phase 0 - Foundation

- [x] Inspect development environment (sandbox, not the researcher's machine; see report)
- [x] Repository structure and `git init`
- [x] PROJECT_MASTERPLAN, PROJECT_DECISIONS, DATA_SOURCES, API_INVENTORY, SCIENTIFIC_METHOD, PHASE_TRACKER, CLAUDE.md
- [x] FastAPI foundation: `/api/health`, `/api/evidence-classes`, `/api/study-area/validate`
- [x] Evidence/provenance model with validation (observed vs susceptibility vs simulated vs synthetic)
- [x] React + TypeScript + Leaflet foundation (status panel + base map)
- [x] Backend tests (30) and frontend tests (4) passing; typecheck and production build pass
- [x] GitHub Actions CI passed on 2026-12-07: frontend typecheck/tests/build and backend Ruff/117 pytest tests
- [x] Connect to GitHub remote; data commit a597038 pushed to main with 133 Git LFS objects (2.0 GB)
- [ ] Verify provider facts in DATA_SOURCES.md / API_INVENTORY.md (scheduled in Phase 1-2)

## Phase 1 - Study area and road network

Exit criteria: study area approved (D-013); OSM drivable network acquired with manifest; baseline connectivity and
single-edge criticality computed and tested; facility screening table produced.

- [~] Candidate boundaries and regional source datasets acquired; boundary review and source manifests still required
- [ ] P1-T2 Validate and approve the two working study-area boundaries (human review)
- [~] P1-T3 Regional OSM extracts committed; build and validate study-area-specific road/facility graphs with provenance
- [x] P1-T4 Buffered road/facility networks, initial accessibility analyses and comparable Savar/Bhayli component, geometry and facility-snapping audit generated; near-miss candidates remain review-only
- [~] P1-T5 Comparable topological and functional criticality implementation and regression tests pass; final Savar/Bhayli criticality-v2 artifact generation and consistency validation are running in PR #56.

## Phase 2 - Terrain, rainfall and flood-observation data
Verify provider docs; DEM tiles; IMERG for chosen dates; query real Sentinel-1 catalogue; choose events (D-015); manifests.

## Phase 3 - Hazard layers
SAR-detected inundation per acquisition (`observed_flood`); DEM susceptibility index (`environmental_susceptibility`); comparison with caveats.

## Phase 4 - Disruption simulation and criticality
- [~] Population-weighted single-link disruption consequence analysis with explicit speed assumptions and 30/60/120-minute unreachable-penalty sensitivity; criticality-v2 outputs pending final workflow validation.
- [~] Directed Edmonds-Karp road-edge redundancy for every baseline-reachable population-origin graph node; one / exactly two / at-least-three route classification and exact minimum-cut witnesses when proven.
- [~] Redundancy-aware criticality priority score using five empirical percentile components without additive weights; component ranks and top-ten overlap sensitivity retained.
- [ ] Hazard-conditioned failure likelihood, observed passability calibration and event-specific road closure validation remain open; current link failures are hypothetical network stress tests.

## Phase 5 - Accessibility and population impact
WorldPop selection; facility types (D-016); access metrics; baseline vs disrupted.

## Phase 6 - Intervention optimisation
Candidates and cost sources (D-018); budget-constrained solver; sensitivity.

## Phase 7 - Integration, validation, reporting
UI for layers/scenarios/results with evidence labels; validation and sensitivity; reproducibility audit; write-up.

## Next work package — road-level flood evidence and exposure validation

1. [x] Delineate the three leading Bhayli candidate upstream basins across four D8 depression-conditioning scenarios; outputs are committed in candidate_catchment_delineation_v2.
2. Investigate the large catchment-area and boundary sensitivity for C694/C370; unlimited-fill areas are extreme and must not be selected as design catchments.
3. Verify whether C694 and C370 are two road sites on one drainage corridor; their basins are 99.6–100% overlapping in the 1 m, 2 m and unlimited scenarios, but separate under 0.5 m fill.
4. Corroborate the snapped road/flow locations using high-resolution imagery, authoritative drainage records or field observations before assigning engineering significance.
5. After catchment/outlet review, conduct bounded IDF-based runoff sensitivity with explicit assumptions; no design discharge claims without validation and local standards.
6. Review the 2 Savar and 14 Bhayli near-miss endpoint pairs against source OSM/imagery or field evidence; do not auto-connect roads.
7. Integrate the defensible catchment and road layers into the map with scenario comparison, evidence labels and provenance.

These tasks replace the original single-Savar Phase 1 acquisition plan. The two study areas remain separate analytical case studies.

## Log

| Date | Event |
|---|---|
| 2026-11-21 | Phase 0 foundation built and tested; awaiting review |
| 2026-12-11 | Savar buffered N5 v3 route matrix and comparable Savar/Bhayli topology audit generated, validated and committed; 2/14 near-miss endpoint pairs remain review-only |
| 2026-12-07 | Three Bhayli P1 candidate catchments delineated under four conditioning scenarios; strong sensitivity and shared-catchment relationship recorded |


## Research work already completed outside the original phase sequence

- [x] Two project-defined candidate boundaries stored with metadata (visual/geographic review pending)
- [x] Copernicus DEM inputs and initial terrain/slope/hydrology products for Savar and Bhayli
- [x] Bhayli 15 km DEM mosaic and drainage-conditioning sensitivity scenarios
- [x] Bhayli robust terrain-derived road-investigation screening and candidate-site grouping sensitivity
- [x] Bhayli mapped-ford geometry review and hypothetical healthcare-route closure comparison
- [x] Bhayli three-candidate upstream D8 catchment delineation across four conditioning scenarios, with cross-scenario and cross-candidate overlap audit
- [x] Gujarat rainfall telemetry quality audit; problematic telemetry rejected for design use
- [x] Bhayli IIT Madras regional IDF portal capture normalized to a 54-record table
- [x] Raw and processed research data committed using Git LFS
- [ ] Verify source licences, retrieval metadata and checksums in a complete manifest register
- [ ] Establish observed flood-event evidence from an authoritative dated source; do not substitute susceptibility for observation
- [ ] Complete event-specific flood evidence and road-network service-access analysis for both areas

## CI status (2026-12-07)

- [x] Latest backend/frontend CI run [47849576948](https://github.com/bhavyatuhin/wfeo/actions/runs/47849576948) passed on commit `eab2553` (117 backend tests; frontend typecheck, tests and production build passed).
- [x] Dedicated Bhayli catchment workflow 47842678217 passed and committed v2 polygons and overlap results.
- [x] Frontend typecheck, tests and production build passed.
- [x] Backend Ruff lint and format checks passed.
- [x] Backend pytest: 117 passed, 2 opt-in live-network tests deselected.
- [x] Default pytest configuration now excludes `network`-marked tests; run them deliberately with `uv run pytest -m network` when external OSM services are available.
- [x] Dataset catalog recognises unhydrated Git LFS pointers as unavailable rather than malformed. CI does not download the full 2 GB archive; local data workflows require `git lfs pull`.


## Submission implementation log (2026-12-07)

- [x] Official Challenge 4 rubric and deliverables translated into a deadline-controlled execution plan.
- [x] R-ACCESS system architecture and human-authority safety workflow documented.
- [x] Indicative India prototype hardware BOM priced from public retail listings; unquoted installation/operating costs explicitly excluded.
- [x] Operations tab added; synthetic inputs and hypothetical route stress test are visibly labelled; stale/no-data state is UNKNOWN.
- [x] Four frontend operations tests, existing frontend suite, typecheck and production build passed in CI.
- [x] Written submission draft, evidence register, video script and storyboard added.
- [ ] Verify final team roster and eligibility against the registered Zealous entry.
- [ ] Record/inspect video and team photo; finalize and submit.

**Deployment note:** Vercel currently reports no project linked to `bhavyatuhin/wfeo`. The repository's FastAPI backend is not configured as a Vercel function, so a frontend-only Vercel deployment would show the API as offline. No misleading partial deployment has been created.


## Road-specific flood evidence log (2026-12-07)

- [x] Savar N5 reported waterlogging point and nearest mapped road centreline added to `data/processed/savar/observed_flood_evidence/savar_reported_waterlogging_evidence_2023.geojson`.
- [x] Static frontend assets and selectable map layers added for Savar N5 reported road waterlogging and Bhayli TP-3/TP-4 area-level context, with distinct symbols, candidate road segments and source links.
- [x] Frontend typecheck, 14 frontend tests, production build and backend CI (117 tests) passed on [run 47854017450](https://github.com/bhavyatuhin/wfeo/actions/runs/47854017450).
- [ ] Validate the event location against satellite imagery and an independent official/municipal source before treating it as a surveyed site coordinate.
- [ ] Expand event inventory to additional Savar and Bhayli road segments; do not assign unreported depths or extents.


## 2026-12-09 — End-to-end verification and flood-condition screening

- Added a Chromium browser workflow that loads the actual committed Savar and Bhayli road, facility, exposure and WorldPop cell datasets through the Vite application.
- Browser verification exercises study-area switching, progressive flood-condition presets, closure set changes, facility accessibility matrix updates, and JSON / CSV downloads.
- Added baseline, localized, moderate and high relative runoff-stress presets. Their rules are explicit overlap-percentile screening assumptions using conditioning-stable and conditioning-sensitive terrain-flow intersections.
- Version-2 scenario exports include the condition preset, rule, candidate counts and evidence limitations.
- Important limit: these presets are not hydraulic modelling, calibrated flood-depth thresholds, or observed road closures. Depth-dependent speeds remain out of scope until a defensible depth/passability relationship is sourced and validated.


## 2026-12-09 — Literature-transferred depth-aware transport model

- Added a standing-water depth-speed function based on Pregnolato et al. (2017), capped at each road's existing indicative free-flow speed estimate.
- Added minimum-travel-time Dijkstra routing so a depth-slowed link can cause a different fastest route, and the 300 mm literature screening limit removes the affected edge from the light-vehicle route.
- Added an explicit depth assumption slider for selected terrain-flow exposure links; neutral default is 0 mm. Binary closures remain a separate scenario.
- Facility matrix, map, JSON schema v3 and CSV now show depth-adjusted fastest route / travel-time changes and model provenance.
- Added unit and browser E2E checks for monotonic speed loss, route switching, passability, both study areas and export metadata.
- Calibration audit: Savar's 2023 event record has qualitative waterlogging but no measured depth at the N5 point; Bhayli's 2019 record is TP-3/TP-4 area-level with no surveyed road depth. Neither case has matched depth + speed/passability data. Local numerical calibration is therefore **not possible yet** and is not claimed.
- Flow velocity is explicitly not modelled. Rainfall is not translated into road depth without a validated rainfall-runoff/drainage model. See `docs/DEPTH_DISRUPTION_MODEL.md`.


## 2026-12-11 — Population-weighted healthcare route redundancy v2

- Verified PR #53 and PR #54 are merged; the current criticality base is the merged population-weighted model.
- Added directed Edmonds-Karp maximum-flow analysis using one topological capacity unit per distinct physical OSM road segment and a non-binding healthcare super-sink. Counts are capped at two, with the residual graph distinguishing exactly two from at least three.
- Tested every baseline-reachable population-origin graph node in each study; WorldPop cells assigned to the same graph node are aggregated. Baseline-unreachable demand remains separately reported and is not treated as proof of real-world isolation.
- Added exact one-/two-segment minimum-cut witnesses when the residual proves the cut size. A witness is one example, not an exhaustive enumeration of all possible cuts.
- Added one-route-origin population path-load exposure by road link, alongside the exact newly-unreachable population from independent candidate-link disruptions.
- Criticality v2 uses five non-compensatory empirical percentile components: access-loss person-minutes, newly unreachable population, one-route-origin path load, baseline nearest-care travel time for assigned path users, and deterministic baseline path load. No additive weights are applied.
- Outputs are versioned separately under `data/processed/population_weighted_road_criticality_v2/`; JSON, CSV, GeoJSON, methodology and frontend integration are included. The dedicated workflow regenerates and validates Savar and Bhayli separately.
- Limits: modelled WorldPop demand, mapped (not verified) OSM healthcare inventory, indicative free-flow speeds, top-120 link disruption screen, unit topological capacities, edge-disjoint but not vertex-/hazard-independent routes, and no observed closures or flood conditions inferred.

## 2026-12-09 — Road observation ingestion and calibration gate

- Added a versioned CSV schema for timestamped, GPS-located road-segment observations: water depth, optional depth range, flow velocity/direction, observed speed, passability, vehicle class, measurement method, evidence class, verification status and source provenance.
- Added validation for timezone-aware timestamps, coordinates, non-negative SI measurements, depth ranges, controlled categories and duplicate observation IDs.
- Added an evidence gate: only verified, source-traceable field/agency paired depth-speed records can enter fitting; media, satellite, OSM, rainfall, river stage and model-derived context are excluded from calibration.
- Added event-separated training/validation requirements (30 train pairs, 10 holdout pairs, at least 3 training events, one independent holdout event, disjoint event IDs and at least 3 depth values). Reports compare holdout RMSE/MAE/R² with the Pregnolato literature baseline; fitted candidates are never auto-activated.
- Added explicit current data-source notes: BWDB SW69 is river-stage context only, not road depth. No local road depth/velocity/speed observations have been inserted.
- Fixed the Leaflet map teardown race by disabling animated zoom for the analytical map and stopping map motion before removing panes. The main-branch browser CI had exposed a late zoom-transition callback after map teardown.
- PR checks passed, but the post-merge main browser workflow reproduced a Leaflet `_leaflet_pos` teardown error in the operations map. The follow-up branch disables map transition animations and stops/removes map event handlers before teardown.


## 2026-12-11 — Healthcare-access intervention optimisation v1 (in progress pending CI and artifact review)

- [x] Reuse the committed Savar/Bhayli directed road, OSM healthcare and WorldPop cell datasets and the validated population-weighted criticality v2 outputs as the intervention baseline.
- [x] Add independent hypothetical existing-link speed-improvement scenarios, limited to links whose speeds are road-class assumptions; explicit OSM maxspeed values remain fixed.
- [x] Screen short candidate connectors between existing graph nodes; preserve node identities, do not auto-connect endpoints, and label straight-line links as hypothetical candidates requiring field/engineering verification.
- [x] Recompute post-intervention directed access and one-/exactly-two-/at-least-three-edge-disjoint route distributions; distinguish newly reachable population from comparable travel-time savings.
- [x] Compare each intervention against the same five highest-ranked individual critical-link disruption scenarios.
- [x] Add cost-independent Pareto-front priorities without additive weights or invented costs/feasibility scores.
- [x] Add connector speed, direction, length-threshold, existing-link speed-uplift and uniform population-weight sensitivity diagnostics.
- [x] Add per-origin CSV, scenario/disruption CSVs, JSON summaries, intervention-priority/alternative-route/benefit-origin GeoJSON and reproducible validation script.
- [x] Add regression tests for disconnected networks, directed one-way links, bottlenecks, alternative routes, numeric/boolean route-count CSV validation and origin coverage, intervention benefit accounting (including P50/P90), Pareto trade-offs and source-road geometry orientation.
- [ ] Run the expanded workflow on the latest main baseline; resolve all lint/test/analysis/validator failures.
- [ ] Inspect both study artifacts and verify candidate counts, route-class totals, origin-benefit distributions, disruption comparisons and geometry.
- [ ] Complete frontend decision-support integration and browser E2E coverage.
- [ ] Merge only after all backend/frontend/browser/data-artifact checks pass.

Methodology and limitations: docs/HEALTHCARE_ACCESS_INTERVENTION_OPTIMISATION.md. This is a cost-independent modelled benefit screen, not a construction-ready project list or cost-benefit analysis.


## 2026-12-11 — Independent validation evidence audit

- [x] Reviewed Savar 6 October 2023 N5 media evidence and corrected the interpretation of the point/road references: landmark proxy and OSM centerline only, not surveyed event GPS or flood extent.
- [x] Reconciled the Savar ASF catalogue with local event time: 11 scenes intersect the landmark proxy, zero acquisitions on 6 October local date, two same-geometry pre/post catalogue candidates; no imagery downloaded or classified.
- [x] Corrected Bhayli TP-3/TP-4 chronology: 1 July 2019 is the article publication date, not a discrete flood-event date. Two representative parcel anchors and nearby road candidates are not event GPS or confirmed flooded roads.
- [x] Separated the 31 July 2019 Vadodara regional heavy-rain context from the TP-3/TP-4 report; the explicit road cutoff in the 5 August article is at Undera and is not attributed to Bhayli.
- [x] Added a source-availability register for BBS 2022, DGHS Facility Registry, LGED/RHD road sources, Survey of India boundaries, Bharat Maps/Gram Manchitra, Census India 2011, NIN-to-HFI, Vadodara district facilities and NRSC flood products.
- [x] Added a reproducible evidence audit that generates JSON, CSV and point-proxy GeoJSON outputs with input hashes and fail-closed regression checks.
- [ ] Acquire and spatially reconcile official independent road, facility, administrative-boundary and population data for both studies.
- [ ] Query the ASF Sentinel-1 archive for Bhayli's two media-report contexts; catalogue metadata must not be described as a classified flood observation.
- [ ] Obtain event-specific satellite-derived inundation products or field/agency road observations before hazard-conditioned road-failure calibration.

**Current scientific status:** independent source discovery and evidence-precision audit complete; independent spatial validation and local event-scale flood classification remain open. The two study areas remain separate. No observed road closure or event-specific inundation extent has been added.


- [x] Identified BBS 2022 Savar union geocode/population table as an aggregate benchmark lead; no polygon join claimed.
- [x] Identified Bhayli (OG) Ward 26 in Census India 2011 PCA TV (location code 24 486 03898 802596 0026); no population value or ward polygon claimed.

- [x] Queried ASF Sentinel-1 catalogue for Bhayli 2019 report contexts: 5 unique scenes, zero on the 31 July regional rainfall date, first later acquisition 31 days afterwards; catalogue metadata only.
