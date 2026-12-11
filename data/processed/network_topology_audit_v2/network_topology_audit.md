# R-ACCESS road-network topology audit v2

Generated UTC: 2026-12-11T13:35:49.492655+00:00

## Comparable buffered graph inventory

| Metric | Savar | Bhayli |
|---|---:|---:|
| Road segments | 13,993 | 23,302 |
| Unique OSM ways | 1,523 | 5,150 |
| All OSM endpoint node IDs | 13,137 | 20,749 |
| Routable graph nodes | 13,075 | 20,749 |
| Routable road features / unknown direction / access restricted | 13,926 / 67 / 0 | 23,302 / 0 / 0 |
| Directed edges | 27,358 | 41,828 |
| Weak components | 11 | 40 |
| Strong components | 62 | 372 |
| Isolated nodes | 0 | 0 |
| Node IDs with endpoint spread over 1 m | 0 | 0 |
| Maximum pairwise endpoint spread (m) | 0.000 | 0.000 |
| Duplicate geometries | 0 | 0 |
| Invalid geometries | 0 | 0 |
| Zero-length geometries | 0 | 0 |
| Skipped road features | 0 | 0 |

## Directionality and road classes

- Savar direction counts (segments): {'forward': 494, 'reverse': 0, 'both': 13432, 'unknown': 67}.
- Bhayli direction counts (segments): {'forward': 4776, 'reverse': 0, 'both': 18526, 'unknown': 0}.
- Full road-class counts and endpoint-level candidate details are in the JSON report.

## Facility snapping

| Metric | Savar | Bhayli |
|---|---:|---:|
| Mapped features | 98 | 88 |
| Features with nearest graph node | 98 | 88 |
| Median snap (m) | 18.54 | 24.16 |
| P90 snap (m) | 39.43 | 42.02 |
| Maximum snap (m) | 102.94 | 124.69 |
| Features snapped over 50 m | 7 | 5 |
| Features over 250 m from graph | 0 | 0 |

## Population-cell snapping context

The following values are copied from the committed population-access runs, not recalculated by this audit. Savar source: `data/processed/savar/engineering/population_weighted_access_v2/population_access_metrics.json` (revision 6); Bhayli source: `data/processed/bhayli/engineering/population_weighted_access_v1/population_access_metrics.json` (revision 4).

| Metric | Savar | Bhayli |
|---|---:|---:|
| Weak components in population analysis | 11 | 40 |
| Modelled population without healthcare in its weak component | 81.48 | 280.12 |
| Weighted median road snap (m) | 27.01 | 25.69 |
| Weighted P90 road snap (m) | 65.88 | 67.86 |
| Maximum cell snap (m) | 252.20 | 404.13 |

## Savar clipped-to-buffered comparison

| Metric | Legacy clipped | Corrected buffered |
|---|---:|---:|
| Road segments | 5,930 | 13,993 |
| Unique OSM ways | 722 | 1,523 |
| Graph nodes | 5,537 | 13,075 |
| Directed edges | 11,583 | 27,358 |
| Nodes with endpoint spread over 1 m | 1 | 0 |
| Maximum pairwise spread (m) | 47.992 | 0.000 |

## Near-miss endpoint candidates

- Savar: 2 cross-component endpoint pairs within 15 m.
- Bhayli: 14 cross-component endpoint pairs within 15 m.
- These are review candidates, not confirmed missing links. Bridges, tunnels, parallel carriageways and grade-separated intersections may explain proximity.
- Pair counts are not unique gap counts; multiple candidates can share the same endpoint node.
- No nearby endpoints were automatically connected.

## Interpretation and limitations

- The OSM networks are current snapshots and are not field-verified road surveys.
- The 2 km buffers are analytical extents, not complete citywide networks.
- Mapped healthcare features are not exhaustive facility registers; OSM absence does not imply real-world absence.
- Facility points and polygon representative points are snapping proxies, not verified public entrances.
- Population-cell snap and disconnected-population values are inherited from committed WorldPop analysis outputs and remain modelled estimates.
- A disconnected graph component is a candidate network completeness issue, not proof that residents are physically isolated.
- Endpoint proximity does not establish road connectivity. No edges are created by this audit.
- See the JSON output for source hashes, CRS, OSM timestamp ranges, class/oneway counts, component sizes and candidate-pair details.
