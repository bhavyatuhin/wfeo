# Network disruption engine

**Status:** the FastAPI recomputation service and endpoints are implemented and tested. The browser Network Analysis workspace independently loads committed GeoJSON/WorldPop inputs and recomputes selected-link scenarios client-side. The Operations workspace can also invoke the backend's two fixed reference scenarios on explicit operator action, inspect facility-level results and export the server response. The adjacent incident-workflow demonstration still uses synthetic readings and session-only state.

## Browser workflow and backend API boundary

The browser Network Analysis workspace is a static-host-compatible implementation. It loads versioned road, facility, terrain-flow exposure and population-cell datasets from the repository's raw-content URLs, builds a directed road graph in the browser, snaps the selected origin and mapped healthcare features, and recalculates route and population-access metrics when screened links are selected or a stress preset is changed. Its exports are generated from the active browser calculation. This is a real recomputation from committed source datasets, not a display of the archived scenario output.

The FastAPI endpoints documented below rebuild the study-specific directed graph and execute the two versioned Savar/Bhayli closure stress tests when the backend and required data files are available. The Operations workspace checks scenario availability and invokes the selected run endpoint only after the operator presses its run button. It displays graph diagnostics, closure provenance, bidirectional facility impacts, detour summaries and limitations; the facility matrix can be searched and exported as CSV, and the complete response including route geometries can be downloaded as JSON. API failures and missing inputs are shown explicitly, with no silent fallback to archived results. The synthetic incident panel remains a human-review demonstration only; its readings and audit log are not live or persistent.

## Endpoints

- **GET /api/network/scenarios** — list the two versioned scenarios and check whether their input files are present.
- **POST /api/network/scenarios/savar_n5_2023/run** — rebuild the Savar directed road graph, remove the configured N5 segment, and recompute routes to the 98 mapped healthcare features in the active 2 km buffered extract.
- **POST /api/network/scenarios/bhayli_ford/run** — rebuild the Bhayli directed road graph, remove the configured mapped-ford way, and recompute routes to the mapped healthcare/emergency features in the 2 km buffer (88 in the current extract).

## Browser integration

The Operations workspace uses `VITE_API_URL` as the API base URL. Leave it empty for a same-origin API or local Vite proxy; set it to the deployed FastAPI origin for a separately hosted frontend. The API's `CORS_ORIGINS` setting must include the exact frontend origin when the services are on different origins. The UI makes no network-scenario request until the operator explicitly selects **Run Savar N5 server scenario** or **Run Bhayli ford server scenario**. These are fixed, versioned reference scenarios; arbitrary road-link selection and combined-closure analysis remain in the browser Network Analysis workspace.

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

1. Read the scenario OSM road GeoJSON and transform road/facility/origin geometries to the scenario's projected metric CRS. Both Savar and Bhayli use complete road segments intersecting a 2 km metric buffer; line geometries are not clipped to the project circle.
2. Build a directed MultiDiGraph from OSM u and v endpoint IDs. Respect oneway=yes, oneway=-1 and bidirectional/unspecified tags.
3. Aggregate endpoint coordinate samples per OSM node and calculate maximum pairwise endpoint spread. API routing fails closed when any OSM node ID has endpoint disagreement over 1 m; nearby nodes are never automatically joined.
4. Snap mapped facility points to their nearest graph node. Polygon facilities use a representative point, not an assumed entrance.
5. Compute baseline shortest paths in both directions between the scenario origin and each facility.
6. Remove only the configured closure segment or way, then recompute the same routes.
7. Report newly unreachable facilities, longer routes, median detour among affected routes and maximum detour.

Distances are network lengths in metres, not travel times. Traffic, capacity, emergency-vehicle rules, water depth, flood extent, drainage capacity and road passability are not modelled.

## Routing topology gate and graph diagnostics

The browser-side route engine also converts explicit OSM speed-limit units to km/h, sums the full road polyline when a declared length is invalid, and excludes roads with dynamic or unrecognized one-way direction tags instead of assuming they are bidirectional. An untagged roundabout is treated as one-way unless explicitly tagged `oneway=no`. Travel-time routing rejects non-positive or non-finite edge lengths and speeds. These safeguards do not change the assumed road-class speed defaults or establish local traffic calibration.

The backend graph response reports both weakly and strongly connected component counts and largest-component sizes, isolated nodes, zero-in/zero-out-degree nodes, one-way direction counts, road-class counts, exact duplicate geometries, invalid geometries, zero-length features, skipped road features and endpoint-coordinate spread. The same component/degree diagnostics are recalculated after the hypothetical closure.

Routing is blocked when the maximum pairwise endpoint disagreement for any reused OSM node ID exceeds 1 m. This prevents a shared but spatially inconsistent OSM identifier from silently joining unrelated road geometry. Route geometry endpoints are aligned to the graph node coordinate only when the adjustment is at most 1 m; a larger endpoint mismatch or a discontinuous route geometry raises an error rather than returning a misleading line.

The comparable Savar/Bhayli audit is generated by `scripts/audit_network_topology.py`. It includes facility nearest-node distances, population-cell snap context from the committed WorldPop analyses, component size summaries, a legacy clipped-versus-buffered Savar comparison, and near-miss endpoints in different weak components within 15 m. Near-miss pairs are review-only: bridges, tunnels, parallel carriageways and grade-separated intersections can explain proximity, and the audit never creates edges. Machine-readable JSON and human-readable Markdown are written to `data/processed/network_topology_audit_v1/` by the companion workflow; output generation is pending its first run.

## Savar buffered-network remediation

The active Savar backend scenario and the reproducible N5 event-origin analysis now read the corrected buffered extract, not the earlier
study-circle-clipped files:

- Roads: data/processed/savar/transport_network/savar_roads_buffer_2km.geojson
- Facilities: data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson
- Source extract: data/raw/osm_extracts/bangladesh-latest.osm.pbf
- Inventory: data/processed/savar/transport_network/savar_osm_buffer_2km_inventory.json
- Processing CRS: EPSG:32646; complete road segments intersecting a 2,000 m metric buffer are retained.
- Source extract SHA-256: b77e291ff8491f1d6f067c49d1c91f9cba2d333ab0a832ec39f10379e539b2ff.

The previous clipped network had 5,930 road features, 722 OSM ways and 5,537 endpoint IDs.
A preliminary coordinate comparison identified one reused node ID with approximately 48 m
endpoint disagreement. The corrected buffered extract has 13,993 road features, 1,523 OSM
ways, 13,137 distinct endpoint IDs, 27,492 directed edges under the OSM oneway tags, and
zero endpoint-coordinate disagreements in the committed metric audit. Its mapped healthcare
extract contains 98 features (not a completeness claim). The old data remains available as
the before-state; it is not used by the active Savar reference scenario.

The inventory records a 2026-12-08 processing timestamp and the source PBF identity/checksum.
OSM is a current snapshot, not a historical reconstruction of the October 2023 road network.
The 2 km buffer is an analytical context boundary, not a complete citywide network. The
backend graph response additionally reports weakly connected components, largest component,
isolated nodes, one-way counts, road-class counts, duplicate geometry count, invalid geometry
count, zero-length count, and corresponding component/isolated-node counts after the
hypothetical closure. Nearby endpoints are not automatically connected.

## Scenario definitions

### Savar N5 reported-event segment

- Origin: OSM node 5619406354, the endpoint nearest the media-reported 6 October 2023 landmark on the selected N5 segment.
- Closure: OSM way 384957857, segment from node 5619406354 to 2987573545.
- The matched segment is approximately 111 m long and one-way in the active buffered extract; the runner selects it by OSM way and endpoint IDs.
- The event landmark is 57.24 m from the selected segment and 59.88 m from its nearest endpoint.
- Inputs: data/processed/savar/transport_network/savar_roads_buffer_2km.geojson and data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson.
- Legacy clipped-network output: data/processed/savar/network_resilience/n5_event_accessibility_v2/. Current buffered-network output (generated 2026-12-11): data/processed/savar/network_resilience/n5_event_accessibility_v3/.

### Bhayli mapped-ford scenario

- Origin: candidate ford point in data/processed/bhayli/engineering/ford_service_access_screening_v1/ford_crossing_point.geojson, snapped to the nearest network node.
- Closure: all directed edges carrying OSM way 929704234.
- Inputs: data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson and data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities_buffer_2km.geojson.
- Current network inventory: data/processed/bhayli/transport_network/bhayli_osm_buffer_2km_inventory.json.
- Current route output: data/processed/bhayli/engineering/ford_network_accessibility_v2/.
- Population-weighted access output: data/processed/bhayli/engineering/population_weighted_access_v1/.

## Validation and caveats

- The service has unit tests for one-way direction, graph construction, closure comparison and separate study configurations.
- Integration tests recompute both case-study scenarios from the actual repository GeoJSON files and compare headline metrics with the archived research results.
- The Savar scenario's event landmark is not event GPS; the selected segment is a nearby OSM proxy.
- The Bhayli OSM ford=yes tag does not prove a watercourse or a flooded crossing.
- The previous clipped Bhayli graph had 12 OSM node IDs with endpoint spread over 1 m (maximum 110.74 m); this was caused by clipping geometry while preserving original u/v IDs. The active buffered graph has zero node IDs with spread over 1 m and maximum spread 0.00 m.
- The current buffered Bhayli graph contains 88 mapped healthcare/emergency features; OSM completeness, public access, entrances and service status are unverified.
- Population-weighted analysis uses WorldPop Global2 R2025A constrained 100 m estimates. About 280 modelled residents are assigned to two small disconnected OSM residential components with no mapped healthcare node; this is a mapping/connectivity gap, not proof of actual inaccessibility.
- About 2,397 modelled residents are in 100 m cells more than 100 m from the nearest mapped driving-road node. Cell-to-road snapping is not a surveyed household access distance.
- The active Bhayli graph is buffered 2 km beyond the project boundary, not a complete citywide network. Roads beyond that buffer may be omitted.
- Savar now uses a separate complete-segment 2 km buffered extract. Its committed inventory records 13,993 segments, 1,523 unique OSM ways, 13,137 graph endpoint IDs, 98 mapped healthcare features and zero node IDs with endpoint spread over 1 m (maximum spread 0.00 m). The previous clipped input had 5,930 segments, 722 ways and one node ID with approximately 48 m endpoint disagreement; it is retained only as the before-state for comparison.
- Both closures are hypothetical stress tests, not records of observed full road closures.
- The 2 km buffers are analytical context extents, not complete citywide networks; routes beyond the buffer may be omitted. The buffered network retains complete segments that intersect the buffer, so a small part of a retained segment can lie outside it.
- No hydraulic or flood forecast is implied.
