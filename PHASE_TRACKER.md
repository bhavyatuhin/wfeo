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
- [~] GitHub Actions CI executed on 2026-12-07; frontend passed, backend lint failed (see CI status below)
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

## Next work package — evidence validation and comparable network baselines

1. Visually validate both project-defined study boundaries and document the rationale; do not describe them as official administrative boundaries.
2. Build a reproducible study-area-specific road/facility graph baseline for Savar and Bhayli from the stored OSM extracts, recording extraction date, filter, clipping/buffer, CRS, topology repairs and source licence.
3. Complete topology and completeness audits, including mapped healthcare facilities, road classes, bridges/fords and missing-tag rates.
4. For Bhayli, field-check or corroborate the highest-priority candidate crossings before assigning engineering significance.
5. Source dated flood-event observations and defensible rainfall inputs; do not infer observed flooding from DEM-derived proxies.
6. Integrate validated data layers into the UI with evidence labels and provenance. Keep population impact and intervention optimisation out of claims until their required inputs are available.
7. Resolve backend Ruff findings, run backend tests, and confirm the frontend build remains green.

These tasks replace the original single-Savar Phase 1 acquisition plan. The two study areas remain separate analytical case studies.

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

- [x] Latest GitHub Actions run 47840569972 passed on commit `be3e022`.
- [x] Frontend typecheck, tests and production build passed.
- [x] Backend Ruff lint and format checks passed.
- [x] Backend pytest: 117 passed, 2 opt-in live-network tests deselected.
- [x] Default pytest configuration now excludes `network`-marked tests; run them deliberately with `uv run pytest -m network` when external OSM services are available.
- [x] Dataset catalog recognises unhydrated Git LFS pointers as unavailable rather than malformed. CI does not download the full 2 GB archive; local data workflows require `git lfs pull`.
