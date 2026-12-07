# Bhayli network topology remediation and population-weighted access

**Project:** R-ACCESS — WFEO 2027 Challenge 4  
**Study area:** Bhayli, Vadodara, Gujarat, India  
**Prepared:** 2026-12-08  
**Status:** Desktop OSM/population-network analysis; field validation remains outstanding.

## Executive result

The original Bhayli road network was clipped to the project circle while retaining original OSM `u/v` node IDs. That operation created false endpoint coordinates at the clipping boundary. The corrected network is rebuilt from the regional OSM PBF, retains complete road segments in a 2 km buffer around the study area, and has zero measured endpoint-coordinate disagreement above 1 m.

The corrected graph and WorldPop analysis are now the inputs for the Bhayli ford stress test and population-weighted healthcare-access analysis. The 280 modelled residents without a route in the graph are isolated in two small OSM residential components; this is a network-completeness issue, not evidence that those people are actually cut off.

## 1. Root cause: clipping changed coordinates but preserved node IDs

The earlier input was `data/processed/bhayli/transport_network/bhayli_roads.geojson`. Its road geometries were clipped to the project-defined circular boundary, but the original OSM `u/v` identifiers were retained.

The independent audit found 12 node IDs with endpoint-coordinate spread greater than 1 m. The maximum pairwise spread was **110.74 m**. The discrepant endpoint observations all lay on the approximately 2,111 m project-circle boundary.

### Example: OSM node 8581449428

The old clipped layer contained two different endpoint coordinates for the same OSM node ID:

| Old clipped endpoint | UTM 43N easting | UTM 43N northing |
|---|---:|---:|
| way 924636195, endpoint v | 307,498.387 m | 2,468,240.369 m |
| way 924639711, endpoint v | 307,389.732 m | 2,468,261.758 m |

The original node point in the un-clipped Western Zone PBF is **73.1312332° E, 22.3092553° N**, approximately **307,500.88 m E, 2,468,249.81 m N** in EPSG:32643. The two old clipped points are about 9.76 m and 112.1 m from that source coordinate, respectively. Both clipped points lie on the project-circle boundary.

This confirms a topology error introduced by clipping: two different boundary intersections inherited the same original node ID, although the true OSM node is outside the study circle. Averaging those endpoints cannot repair the topology.

## 2. Corrected OSM network extraction

New script: `scripts/extract_bhayli_buffered_osm_network.py`  
Workflow: `.github/workflows/bhayli-buffered-osm-network.yml`

Input:
- `data/raw/osm_extracts/western-zone-latest.osm.pbf`
- File size: 222,995,348 bytes
- SHA-256: `7f0993add9ace818f7f43a7f92cff580cecedd1d0afff52ac66f5017af0be909`
- OSM feature timestamps in the extracted road set range from 2011-10-25 to 2026-11-18.

Extraction policy:
1. Read the project boundary in EPSG:4326.
2. Create a 2 km metric analysis buffer in EPSG:32643.
3. Query the PBF using a wider 3 km bounding-box acquisition margin.
4. Retain complete OSM driving-road segment geometries that intersect the 2 km analysis buffer.
5. Do **not** clip the line geometries to the project circle or buffer.
6. Extract mapped healthcare/emergency features from the same 2 km buffer.
7. Audit every repeated `u/v` endpoint coordinate in the retained road graph.

<badge color="success">Validated</badge> **Corrected network inventory**

| Measure | Result |
|---|---:|
| Complete road segments | 23,302 |
| Unique OSM road ways | 5,150 |
| Source node point features in buffer | 20,533 |
| Unique graph nodes | 20,749 |
| Directed graph edges | 41,828 |
| Mapped healthcare/emergency features | 88 |
| Nodes with endpoint spread over 1 m | 0 |
| Maximum pairwise node spread | 0.00 m |
| Road features skipped by graph builder | 0 |

Outputs:
- `data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson`
- `data/processed/bhayli/transport_network/bhayli_road_nodes_buffer_2km.geojson`
- `data/processed/bhayli/transport_network/bhayli_osm_buffer_2km_inventory.json`
- `data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities_buffer_2km.geojson`

The old clipped road layer remains unchanged for historical reproducibility. The new graph is the active input for the Bhayli scenario engine.

## 3. Recomputed hypothetical ford-closure scenario

Output: `data/processed/bhayli/engineering/ford_network_accessibility_v2/`  
API scenario: `bhayli_ford`  
Hypothetical closure: OSM way `929704234`, tagged as a ford.

| Measure | Origin → healthcare features | Healthcare features → origin |
|---|---:|---:|
| Mapped features tested | 88 | 88 |
| Baseline reachable | 87 | 88 |
| Reachable after hypothetical closure | 87 | 88 |
| Newly unreachable | 0 | 0 |
| Routes with longer network distance | 87 | 88 |
| Minimum positive detour | 105.47 m | 108.80 m |
| Median positive detour | 274.51 m | 274.51 m |
| Maximum detour | 274.51 m | 274.51 m |

The closure removes two directed graph edges representing one 72.23 m physical OSM segment. One origin-to-facility route was already unreachable before the closure. The result is a network-distance stress test, not an observed flood closure or a hydraulic assessment of the ford.

## 4. Population-weighted nearest-healthcare access

Population source:
- WorldPop Global2 R2025A constrained population.
- 2025, 100 m, EPSG:4326.
- Public WorldPop API v3 raster endpoint.
- CC BY 4.0; DOI: `10.5258/SOTON/WP00839`.
- Exact project polygon total returned by the API: **73,123.52 modelled people**.
- Non-zero raster cells intersecting the project boundary: 1,609.
- Population weights are area-fraction clipped to the project boundary and proportionally normalized to the API's modelled polygon total.

The analysis snaps each populated cell centre to the nearest node in the 2 km buffered directed driving graph, then compares shortest network distance to the nearest mapped healthcare/emergency feature before and after the hypothetical ford closure. Cell-to-road and facility-to-road connector distances are included.

| Measure | Result |
|---|---:|
| Modelled population | 73,123.52 |
| Population assigned a baseline route to a mapped feature | 72,843.40 (99.62%) |
| Population with no route in this OSM graph | 280.12 (0.38%) |
| Population newly unreachable under the hypothetical closure | 0 |
| Population with a longer nearest-healthcare route | 83.01 |
| Population with detour over 100 m | 54.30 |
| Population with detour over 500 m | 0 |
| Population-weighted mean network distance, baseline | 922.77 m |
| Population-weighted mean network distance, closure | 922.86 m |
| Population-weighted mean detour among comparable routes | 0.086 m |

The population impact is small for this specific hypothetical closure. This does not establish low flood risk: the closure is hypothetical, only one mapped segment is removed, and the result is based on the current OSM road/facility graph.

## 5. Two disconnected residential components requiring verification

All 280.12 modelled people without a route in the current graph are assigned to two weakly disconnected OSM components that contain no mapped healthcare node. The current graph has 40 weakly connected components, of which one contains mapped healthcare features.

| OSM way | Mapped class | Population weight | Population cells | Component nodes | Nearest healthcare-connected component |
|---|---|---:|---:|---:|---:|
| 1305401271 | residential | 217.14 | 3 | 5 | 214.11 m |
| 929704232 | residential | 62.98 | 3 | 2 | 1,112.02 m |

The first component is a short residential segment near 73.1308° E, 22.2874° N. The second is a short 18.65 m residential segment near 73.1194° E, 22.2892° N. Their node and way IDs, coordinates and nearest healthcare-component node IDs are recorded in `population_access_metrics.json`.

These are candidate OSM connectivity gaps. Do not add synthetic connecting roads. Field-check whether the segments connect to mapped or unmapped roads, lanes, paths or private access, and record the actual connection before changing the graph.

## 6. Remaining road-coverage warning

Even after the topology correction:
- Population-weighted 90th percentile cell-to-driving-road snap distance is 67.86 m.
- About 2,397 modelled people are associated with cells more than 100 m from the nearest mapped driving-road node.
- About 60 modelled people are associated with cells more than 250 m away.
- Maximum cell-to-road snap distance is 404.13 m.

A population raster cell centre is not a surveyed household location. These distances can reflect areal population allocation, unmapped local lanes, gated/private access, or genuine road-network gaps. They must not be interpreted as actual walking distances or proof of isolation.

## 7. Engineering interpretation and next validation gate

What is now fixed:
- False boundary-induced node-coordinate inconsistencies in the active Bhayli routing graph.
- Artificial study-boundary truncation of the active routing graph.
- Use of only the ten ford-specific nearest facilities for population-wide accessibility; the current analysis uses all 88 mapped healthcare/emergency features in the 2 km buffer.
- Lack of population weighting in the ford closure analysis.

What remains open:
- Verify the two disconnected residential components and high-snap population cells in the field.
- Verify healthcare facility entrances, type, public access and service status.
- Obtain municipal as-built drainage, culvert and outfall records and connect them to surveyed coordinates.
- Verify the ford's physical form, watercourse, crossing dimensions and flood passability.
- Extend the network beyond the 2 km buffer if the intended operational catchment requires it.
- Add walking access as a separate mode; do not mix pedestrian paths into an emergency-driving graph.

No peak discharge, road flood probability, flood depth, travel time or real-world access loss is inferred by these analyses.
