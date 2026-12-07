# Network disruption engine

**Status:** backend recomputation service and API implemented; Ruff, backend tests, frontend tests and build passed in GitHub Actions run 47891185484. The browser Operations panel currently presents committed precomputed research results and is not yet connected to this API. The repository does not yet include a production backend deployment route.

## Endpoints

- **GET /api/network/scenarios** — list the two versioned scenarios and check whether their input files are present.
- **POST /api/network/scenarios/savar_n5_2023/run** — rebuild the Savar directed road graph, remove the configured N5 segment, and recompute routes to the 95 mapped healthcare features.
- **POST /api/network/scenarios/bhayli_ford/run** — rebuild the Bhayli directed road graph, remove the configured mapped-ford way, and recompute routes to the 10 selected healthcare features.

## Local run

From the repository root:

\`\`\`bash
cd backend
uv sync --locked
uv run uvicorn app.main:app --reload
\`\`\`

Then:

\`\`\`bash
curl http://127.0.0.1:8000/api/network/scenarios
curl -X POST http://127.0.0.1:8000/api/network/scenarios/savar_n5_2023/run
curl -X POST http://127.0.0.1:8000/api/network/scenarios/bhayli_ford/run
\`\`\`

The service reads committed GeoJSON inputs from the configured data directory. It recomputes the graph and shortest paths on each request and returns baseline/closure distances, reachability, detour distances, facility snap distances, graph quality and scenario limitations. It does not write or mutate research files.

## Graph method

1. Read the study-area OSM road GeoJSON and transform road/facility/origin geometries to the scenario's projected metric CRS.
2. Build a directed MultiDiGraph from OSM u and v endpoint IDs. Respect oneway=yes, oneway=-1 and bidirectional/unspecified tags.
3. Aggregate endpoint coordinate samples per OSM node; retain coordinate-spread diagnostics.
4. Snap mapped facility points to their nearest graph node. Polygon facilities use a representative point, not an assumed entrance.
5. Compute baseline shortest paths in both directions between the scenario origin and each facility.
6. Remove only the configured closure segment or way, then recompute the same routes.
7. Report newly unreachable facilities, longer routes, median detour among affected routes and maximum detour.

Distances are network lengths in metres, not travel times. Traffic, capacity, emergency-vehicle rules, water depth, flood extent, drainage capacity and road passability are not modelled.

## Scenario definitions

### Savar N5 reported-event segment

- Origin: OSM node 5619406354, the endpoint nearest the media-reported 6 October 2023 landmark on the selected N5 segment.
- Closure: OSM way 384957857, segment from node 5619406354 to 2987573545.
- The matched segment is 111.08 m long and one-way.
- The event landmark is 57.24 m from the selected segment and 59.88 m from its nearest endpoint.
- Inputs: data/processed/transport_network/savar_roads_enriched.geojson and data/processed/essential_facilities/savar_healthcare_facilities_enriched.geojson.
- Archived research output: data/processed/savar/network_resilience/n5_event_accessibility_v2/.

### Bhayli mapped-ford scenario

- Origin: candidate ford point in data/processed/bhayli/engineering/ford_service_access_screening_v1/ford_crossing_point.geojson, snapped to the nearest network node.
- Closure: all directed edges carrying OSM way 929704234.
- Inputs: data/processed/bhayli/transport_network/bhayli_roads.geojson and the ten selected healthcare features in ford_service_access_screening_v1/.
- Archived research output: data/processed/bhayli/engineering/ford_network_accessibility_v1/.

## Validation and caveats

- The service has unit tests for one-way direction, graph construction, closure comparison and separate study configurations.
- Integration tests recompute both case-study scenarios from the actual repository GeoJSON files and compare headline metrics with the archived research results.
- The Savar scenario's event landmark is not event GPS; the selected segment is a nearby OSM proxy.
- The Bhayli OSM ford=yes tag does not prove a watercourse or a flooded crossing.
- Both closures are hypothetical stress tests, not records of observed full road closures.
- Study-area graph clipping can make some routes appear unreachable when a real route outside the clipped network exists.
- No hydraulic or flood forecast is implied.
