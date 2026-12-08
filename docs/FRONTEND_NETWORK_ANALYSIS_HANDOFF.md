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
- Origin coordinate inputs; origin and healthcare facilities are projected onto their nearest road segment. The selected segment is split into virtual routable sub-edges so routes can start/end mid-link; one-way direction and original closure-link identity are preserved.
- Baseline/disrupted route polylines retain intermediate road geometry. Origin and facility snap offsets are surfaced, with a warning when the origin is more than 250 m from mapped roads.
- Baseline route and alternative route recalculation when exposure-screened road links are hypothetically closed.
- Closure candidates are drawn from stable and sensitivity-tested 10-hectare terrain-flow/road intersection datasets. A candidate is a screening lead, not a confirmed flooded road.
- Precomputed top-50 one-link stress-test shortlists were added at `data/processed/savar/network_resilience/route_criticality_candidates.json` and `data/processed/bhayli/network_resilience/route_criticality_candidates.json`. They are ranked by facility disconnections and aggregate detour from each region's reference origin; the browser recalculates those candidate impacts for the active origin.
- Leaflet route map: blue baseline path, red disrupted path, amber dashed simulated closures, green trip origin, healthcare facility markers.
- Healthcare facility accessibility matrix comparing baseline/disrupted network distance and reachability, including each facility's road snap offset.
- Population-weighted healthcare access recalculated for the active closure selection using boundary-weighted 2025 WorldPop cells, their nearest directed road-node assignments and snap distances. The population data-build scripts export a compact per-cell JSON dataset; the UI computes baseline and disrupted nearest-healthcare network distances against the same buffered graph. A precomputed reference result remains the fallback until the cell export is published.
- Scenario export actions: versioned JSON report for the active origin/closure set and CSV facility impact matrix. CSV quoting and spreadsheet formula-prefix neutralization are covered by unit tests.
- Multi-closure marginal contribution analysis: for each selected closure, the interface temporarily restores that one link while keeping the other selected links closed, then reports facilities recovered and aggregate network-distance savings. This distinguishes combined-scenario marginal impact from independent single-link screening scores.
- Intervention ranking for selected closure links using facilities disconnected and aggregate extra network distance, with action recommendations that change according to modeled access impact.
- Synthetic water-level/incident workflow remains below the network analysis.
- Styles added to `frontend/src/styles.css`.
- Deterministic routing and all-destination distance tests added in `frontend/src/NetworkAnalysis.test.ts`.

## Data sources used
Savar:
- `data/processed/savar/transport_network/savar_roads_buffer_2km.geojson`
- `data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson`
- `data/processed/savar/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson`
- `data/processed/savar/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson`

Bhayli:
- `data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson`
- `data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities_buffer_2km.geojson`
- `data/processed/bhayli/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson`
- `data/processed/bhayli/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson`

The four road/facility/exposure datasets plus the region-specific ranked-candidate JSON are fetched from public repository raw-content URLs at runtime. No backend API is required for this module.

## Important scientific limitations
- The closures are hypothetical stress-test inputs. Terrain-derived flow corridor overlap does not prove floodwater is present on a road.
- No live road-passability, traffic, or calibrated flood-depth data is used.
- Estimated travel time uses indicative default speeds by road class and is not a measured journey time.
- The facility matrix remains origin-to-healthcare-facility routing. The separate population panel uses population-cell-to-nearest-healthcare network distances and does not model facility capacity, quality, affordability or actual service use.
- Facilities and trip origin are projected onto the nearest mapped road segment and connected through virtual split edges; snap distances are approximate and should be field-checked.
- The model uses the committed OSM driving network. OSM completeness and road access restrictions may vary.
- The intervention rank is a screening priority for the selected closure candidates, not a construction-ready engineering design.

## Validation status
- The segment-snapping and scenario-export feature was merged via PR #2 (merge commit `0a8ad8ee4b2af4182ccd85761116341c0e3d9b2f`). Its frontend and backend CI checks passed in run `48149247158` (PR head `e4507808894a940e4c12e8bd594ac24e266be551`).
- Post-merge review found a facility-loader filter that discarded valid points before snapping. Fixed and merged via PR #3 (merge commit `20ee5ea3dff7dd31ff098b2302af60f5a83d17b2`). The hotfix frontend typecheck, all 23 tests, and production build passed in run `48149916252`.
- PR #4 was merged with merge commit `2db370ea03b67b89e9bc53f4c56ea4f9a2b9bda6`. It preserves exact Dijkstra-selected edge geometry, handles OSM `oneway=-1`, retains distinct parallel OSM road features with unique segment identities, and includes polygon/multipolygon healthcare features using an interior representative point. Its frontend and backend CI checks passed.
- Current frontend routing uses the same buffered network inputs as the population pipelines: 13,993 Savar road features and 23,302 Bhayli road features, with 95 Savar healthcare features (87 Point, 8 Polygon) and 12 Bhayli Point facilities. The refreshed candidate audit resolves all 50/50 ranked candidates to exactly one road feature in each study area; all 594/594 Savar and 738/738 Bhayli stable/sensitivity exposure features match exactly one road feature. No unmatched or ambiguous exposure records remain. This confirms parallel links are not silently merged during closure selection.
- PR #4 final frontend and backend checks passed in run `48153496978`.
- PR #5 was merged with merge commit `25669b2cf309fe54a868609885555d766df78284`. It adds unique per-feature closure identities, ambiguity-safe matching of legacy endpoint-pair candidate records, per-cell WorldPop exports in both study-area pipelines, and active-scenario population recalculation. Frontend typecheck, all 32 frontend tests, production build, backend tests, script tests and API/data smoke checks passed in CI run `48158532782`.
- Both population-data workflows completed successfully after the merge: Savar run `48158861713`, Bhayli run `48158861598`. The generated `population_cells.json` files are committed for both study areas. Savar has 1,737 positive-population cells totalling 362,679.87 people; Bhayli has 1,609 cells totalling 73,123.52. For both areas, cell counts match the reference metrics, cell weights reconcile to the WorldPop API boundary totals within 0.01 people, and every cell has a road-node ID and finite snap distance. Active-scenario population recalculation now has its required data inputs.

## Next work
1. Run browser-level verification of buffered roads/facilities, exposure candidates, generated population-cell JSON and live population impact updates for both study areas; verify Leaflet tiles, region switching and scenario downloads.
2. Validate road-segment snapping distances against the real OSM geometries and review any origin/facility offsets above 250 m.
3. Verify the 50 ranked closure candidates resolve to exactly one OSM source feature each. Legacy candidates that remain ambiguous across parallel roads are deliberately excluded instead of closing multiple features.
4. Verify the population-cell build workflows publish `population_cells.json`; confirm cell counts and population sums match the validated metrics, then test live population access changes across one-link and multi-link closure scenarios.
5. Add map-based multi-origin/community demand selection and population-weighted accessibility thresholds without treating disconnected map components as proof of real-world inaccessibility.
6. Improve intervention ranking by testing each candidate against all facilities and adding cost/feasibility evidence where grounded.
7. Add a concise evidence/methodology report for the prototype demonstration, and include export provenance and analysis version metadata.

## New-chat continuation prompt
Continue the WFEO R-ACCESS project in repository `bhavyatuhin/wfeo`. Read `docs/FRONTEND_NETWORK_ANALYSIS_HANDOFF.md` first. Work frontend-only unless explicitly told otherwise. The immediate goal is to browser-verify the road-segment-snapped routing, hypothetical flood-related closure simulation, alternative route calculation, healthcare accessibility matrix, population-weighted reference panel, and intervention ranking. Do not describe simulated closures as observed floods. Check the latest CI run and inspect actual GeoJSON schemas before making assumptions.
