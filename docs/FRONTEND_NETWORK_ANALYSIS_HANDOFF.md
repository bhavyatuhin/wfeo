# R-ACCESS frontend network-analysis handoff

Last updated: 2026-12-09

## Project
- Repository: https://github.com/bhavyatuhin/wfeo
- Challenge: WFEO Challenge 4 — R-ACCESS (2027)
- Study areas: Savar, Bangladesh and Bhayli, Vadodara, India
- Current scope: frontend-only decision-support prototype. Do not change backend or deployment unless the project owner explicitly changes that instruction.

## What has been implemented
- New `frontend/src/NetworkAnalysis.tsx` component integrated into the Scenarios tab in `frontend/src/App.tsx`.
- Browser-side road graph built from committed GeoJSON road segments using their OSM `u` and `v` node identifiers.
- Heap-based Dijkstra routing, with one-way road direction respected and two-way roads represented in both directions.
- Origin coordinate inputs; origin and healthcare facilities are snapped to the nearest graph node.
- Baseline route and alternative route recalculation when exposure-screened road links are hypothetically closed.
- Closure candidates are drawn from stable and sensitivity-tested 10-hectare terrain-flow/road intersection datasets. A candidate is a screening lead, not a confirmed flooded road.
- Precomputed top-50 one-link stress-test shortlists were added at `data/processed/savar/network_resilience/route_criticality_candidates.json` and `data/processed/bhayli/network_resilience/route_criticality_candidates.json`. They are ranked by facility disconnections and aggregate detour from each region's reference origin; the browser recalculates those candidate impacts for the active origin.
- Leaflet route map: blue baseline path, red disrupted path, amber dashed simulated closures, green trip origin, healthcare facility markers.
- Healthcare facility accessibility matrix comparing baseline/disrupted network distance and reachability.
- Intervention ranking for selected closure links using facilities disconnected and aggregate extra network distance, with action recommendations that change according to modeled access impact.
- Synthetic water-level/incident workflow remains below the network analysis.
- Styles added to `frontend/src/styles.css`.
- Deterministic routing and all-destination distance tests added in `frontend/src/NetworkAnalysis.test.ts`.

## Data sources used
Savar:
- `data/processed/transport_network/savar_roads_enriched.geojson`
- `data/processed/essential_facilities/savar_healthcare_facilities_enriched.geojson`
- `data/processed/savar/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson`
- `data/processed/savar/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson`

Bhayli:
- `data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson`
- `data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities.geojson`
- `data/processed/bhayli/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson`
- `data/processed/bhayli/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson`

The four road/facility/exposure datasets plus the region-specific ranked-candidate JSON are fetched from public repository raw-content URLs at runtime. No backend API is required for this module.

## Important scientific limitations
- The closures are hypothetical stress-test inputs. Terrain-derived flow corridor overlap does not prove floodwater is present on a road.
- No live road-passability, traffic, or calibrated flood-depth data is used.
- Estimated travel time uses indicative default speeds by road class and is not a measured journey time.
- The current accessibility matrix is origin-to-healthcare-facility routing, not a full population catchment or population-weighted accessibility model.
- Facilities and trip origin are snapped to the nearest graph node; snap distances are approximate.
- The model uses the committed OSM driving network. OSM completeness and road access restrictions may vary.
- The intervention rank is a screening priority for the selected closure candidates, not a construction-ready engineering design.

## Validation status
- Frontend typecheck, all 15 tests, and production build passed in GitHub Actions run `48146133312` (commit `52d734d7e03639d320e8def41b7a4d93df8d6e12`).
- The frontend job is green; the unrelated backend job was still running when this handoff was updated. Backend remains outside the requested scope.
- Browser-level testing is still required for raw GeoJSON loading, Leaflet tiles, Savar/Bhayli switching, and whether the selected closure changes routes in the live UI.

## Next work
1. Verify the latest frontend CI run and fix any failures.
2. Run the frontend in a browser and confirm all five data requests succeed for both study areas.
3. Verify the 50 ranked closure candidates match the road graph for both areas; inspect OSM node identifiers and exposure schemas if any are missing. Data audit: 593/594 Savar exposure features and 728/738 Bhayli exposure features matched unique road links. The top reference-origin stress-test link disconnected 5/87 Savar healthcare points and 12/12 Bhayli healthcare points.
4. Improve route snapping by splitting the nearest road edge rather than snapping only to its endpoint node.
5. Add multi-origin/community demand points and validated population weights where available; then calculate population-weighted access loss.
6. Improve intervention ranking by testing each candidate against all facilities and adding cost/feasibility evidence where grounded.
7. Add scenario export (CSV/JSON) and a concise evidence/methodology report for the prototype demonstration.

## New-chat continuation prompt
Continue the WFEO R-ACCESS project in repository `bhavyatuhin/wfeo`. Read `docs/FRONTEND_NETWORK_ANALYSIS_HANDOFF.md` first. Work frontend-only unless explicitly told otherwise. The immediate goal is to validate and improve the new browser-side road-network routing, hypothetical flood-related closure simulation, alternative route calculation, healthcare accessibility matrix, and intervention ranking. Do not describe simulated closures as observed floods. Check the latest CI run and inspect actual GeoJSON schemas before making assumptions.
