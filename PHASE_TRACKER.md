# Phase tracker

Legend: [x] done and verified by execution, [ ] not done, [~] done but unverified.
Every phase ends at a **review gate**; the next phase starts only on explicit approval.

## Current state

**Project status: research and platform implementation in progress.** The original Phase 0-only status is obsolete.

Two independent working candidate study areas are now in the repository: Savar, Bangladesh and Bhayli, Vadodara, India (approximately 14 km² each). Both boundaries are project-defined circles and remain pending visual/geographic validation.

Raw source data and processed engineering outputs are committed, with large files stored in Git LFS. Bhayli currently has the more extensive engineering investigation: terrain-conditioning sensitivity, candidate road-investigation zones, candidate-site prioritisation, mapped-ford review and a hypothetical healthcare-route closure comparison. Savar has terrain/hydrology and sensitivity outputs, but its comparable road-network and service-access analysis remains a priority.

See [docs/RESEARCH_STATUS.md](docs/RESEARCH_STATUS.md) for the evidence register, current numerical results and limitations.

## Phase 0 - Foundation

- [x] Inspect development environment (sandbox, not the researcher's machine; see report)
- [x] Repository structure and `git init`
- [x] PROJECT_MASTERPLAN, PROJECT_DECISIONS, DATA_SOURCES, API_INVENTORY, SCIENTIFIC_METHOD, PHASE_TRACKER, CLAUDE.md
- [x] FastAPI foundation: `/api/health`, `/api/evidence-classes`, `/api/study-area/validate`
- [x] Evidence/provenance model with validation (observed vs susceptibility vs simulated vs synthetic)
- [x] React + TypeScript + Leaflet foundation (status panel + base map)
- [x] Backend tests (30) and frontend tests (4) passing; typecheck and production build pass
- [~] GitHub CI workflow written but **never run** on GitHub
- [x] Connect to GitHub remote; data commit a597038 pushed to main with 133 Git LFS objects (2.0 GB)
- [ ] Verify provider facts in DATA_SOURCES.md / API_INVENTORY.md (scheduled in Phase 1-2)

## Phase 1 - Study area and road network

Exit criteria: study area approved (D-013); OSM drivable network acquired with manifest; baseline connectivity and
single-edge criticality computed and tested; facility screening table produced.

- [~] Candidate boundaries and regional source datasets acquired; boundary review and source manifests still required
- [ ] P1-T2 Validate and approve the two working study-area boundaries (human review)
- [~] P1-T3 Regional OSM extracts committed; build and validate study-area-specific road/facility graphs with provenance
- [~] P1-T4 Initial network/accessibility analyses exist for Bhayli; comparable Savar baseline and reproducibility audit required
- [ ] P1-T5 Complete comparable topological and functional criticality analyses for both case studies

## Phase 2 - Terrain, rainfall and flood-observation data
Verify provider docs; DEM tiles; IMERG for chosen dates; query real Sentinel-1 catalogue; choose events (D-015); manifests.

## Phase 3 - Hazard layers
SAR-detected inundation per acquisition (`observed_flood`); DEM susceptibility index (`environmental_susceptibility`); comparison with caveats.

## Phase 4 - Disruption simulation and criticality
Scenario families S1-S3; functional criticality; speed assumptions documented (D-017).

## Phase 5 - Accessibility and population impact
WorldPop selection; facility types (D-016); access metrics; baseline vs disrupted.

## Phase 6 - Intervention optimisation
Candidates and cost sources (D-018); budget-constrained solver; sensitivity.

## Phase 7 - Integration, validation, reporting
UI for layers/scenarios/results with evidence labels; validation and sensitivity; reproducibility audit; write-up.

## Next task - Phase 1, P1-T1 (do not start before Phase 0 is approved)

**Candidate-area screening and a reproducible OSM acquisition tool.**

1. Write the screening criteria in SCIENTIFIC_METHOD.md section 2 (proposed: mixed built-up fabric; low-lying
   or water-adjacent ground; at least a few mapped essential facilities; adequate OSM tag completeness;
   5-15 km2; within UTM 46N).
2. Implement `backend/app/acquisition/osm.py`: polygon (+ buffer) -> OSMnx drivable graph -> saved file + manifest
   (query, UTC time, osmnx/networkx versions, simplification settings, SHA-256), plus a command-line entry point.
   Unit-test everything except the live Overpass call using a SYNTHETIC toy graph; add one `@pytest.mark.network` test.
3. With 2-3 candidate polygons drawn by the researcher, validate each through `/api/study-area/validate`, and run the tool **on a
   machine that can reach Overpass** (the Phase 0 sandbox could not).
4. Produce a screening table per candidate (area, road km, intersections, graph components, mapped hospitals/clinics/
   schools/fire stations, share of roads with `maxspeed`).
5. **Stop.** Study-area choice (D-013) and facility types (D-016) are decided by a human.

Inputs needed from the researcher: candidate polygons (or permission to propose them on the map) and a machine/network that can reach Overpass.

## Log

| Date | Event |
|---|---|
| 2026-11-21 | Phase 0 foundation built and tested; awaiting review |


## Research work already completed outside the original phase sequence

- [x] Two project-defined candidate boundaries stored with metadata (visual/geographic review pending)
- [x] Copernicus DEM inputs and initial terrain/slope/hydrology products for Savar and Bhayli
- [x] Bhayli 15 km DEM mosaic and drainage-conditioning sensitivity scenarios
- [x] Bhayli robust terrain-derived road-investigation screening and candidate-site grouping sensitivity
- [x] Bhayli mapped-ford geometry review and hypothetical healthcare-route closure comparison
- [x] Gujarat rainfall telemetry quality audit; problematic telemetry rejected for design use
- [x] Bhayli IIT Madras regional IDF portal capture normalized to a 54-record table
- [x] Raw and processed research data committed using Git LFS
- [ ] Verify source licences, retrieval metadata and checksums in a complete manifest register
- [ ] Establish observed flood-event evidence from an authoritative dated source; do not substitute susceptibility for observation
- [ ] Build comparable Savar road/facility and service-access analyses

## CI status (2026-12-07)

- Frontend: typecheck, tests and production build passed.
- Backend: dependency sync passed; Ruff lint/format check failed with 13 existing code-quality findings; pytest was skipped by workflow after lint failure.
- The workflow currently uses actions/checkout with LFS disabled. CI therefore does not validate retrieval of LFS binary objects.
- Next engineering task: resolve lint findings, run backend tests, and decide whether a separate opt-in LFS data-integrity workflow is justified (avoid downloading the full 2 GB research archive on every CI run).
