# Bhayli mapped drainage and road-topology audit

**Status:** reproducible desktop topology screening. No physical crossing, hydraulic connection or field observation is confirmed.

## Purpose

The 2 km buffered OSM context now contains seven mapped canal line features, six mapped waterbodies and two explicitly tagged culvert-tunnel candidates. The three P1 terrain-screening road candidates are several kilometres from the nearest mapped waterways and explicitly tagged culvert features. Straight-line proximity alone cannot answer whether mapped waterways cross roads or whether mapped line features form a continuous network.

This audit adds a separate, reproducible geometry-topology pass over the committed road and waterway layers. It is intended to identify where a field team should inspect road-waterway intersections and possible gaps in mapped waterway continuity.

## Inputs and outputs

Core functions: `scripts/audit_bhayli_drainage_topology.py`\nRunner: `scripts/run_bhayli_drainage_topology_audit.py`

Inputs:
- `data/processed/bhayli/engineering/drainage_context_2km_v1/waterways_2km.geojson`
- `data/processed/bhayli/engineering/drainage_context_2km_v1/explicit_drainage_candidates_2km.geojson`
- `data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson`
- `data/processed/bhayli/engineering/candidate_site_prioritisation_v1/candidate_sites_30m.geojson`

Outputs:
- `waterway_topology_relations.csv`: pairwise mapped line intersections and near gaps up to 0.5 m.
- `road_waterway_crossing_candidates.csv`: road/waterway pairs that geometrically intersect or lie within 15 m.
- `road_waterway_crossing_candidates.geojson`: point locations for map review; for near-only records the point is a midpoint between nearest geometries.
- `p1_connectivity_evidence_summary.csv`: nearest mapped waterway, nearest road/waterway investigation record (which may be proximity-only), nearest exact mapped line intersection, and exact intersections within a 500 m P1 review radius.
- `topology_audit_summary.json`: counts, input hashes, processing CRS and interpretation rules.

## Interpretation rules

- Exact line intersections are classified as mapped geometry intersections. They are field-investigation leads, not proof of a culvert, bridge opening, open channel, flow direction or hydraulic continuity.
- Road bridge/tunnel/layer tags are retained as context. A bridge-tagged road intersecting a mapped waterway line does not establish that the waterway passes beneath it or that a functioning opening exists.
- Road/waterway pairs within 15 m but without an exact intersection are retained as proximity-only candidates and are explicitly not called crossings. P1 reporting keeps these proximity records separate from exact mapped intersections; the 500 m P1 review radius is a prioritization tolerance, not an engineering standard.
- Waterway pairs with a geometry gap no greater than 0.5 m are recorded as near gaps, not connected links. Exact intersections are still only map-topology evidence.
- Every physical crossing and hydraulic link remains `UNKNOWN`; every record remains `NOT_SURVEYED`.
- Distances use EPSG:32643. The 15 m and 0.5 m thresholds are screening tolerances, not engineering standards.
- No inferred flow direction, discharge, capacity, flood depth, road overtopping, closure or passability is produced.
- OSM is volunteered mapping. An absent line or crossing is not evidence that a physical drain or crossing is absent.

## Field verification gate

A mapped crossing can be promoted only after field confirmation of road identity and coordinates, visible structure type, upstream/downstream continuity, opening dimensions, material, inlet/outlet invert and road levels tied to a stated vertical datum, condition/blockage, dated photographs and independent review. Use the existing drainage asset and flood incident templates. Do not connect a P1 outlet to a nearby canal, waterbody or culvert based only on distance or line intersection.

The P1 sites remain terrain/road-overlap investigation candidates. Their DEM-derived outlet cells are not surveyed drains or crossings. No hydraulic design or road-closure simulation should use these topology records as verified physical network links.

## Reproducibility

Workflow: `.github/workflows/bhayli-drainage-topology-audit.yml`

The workflow reads only committed GeoJSON inputs, installs the locked backend environment, runs regression tests and the audit, validates the three P1 summary records, uploads a 90-day artifact and commits the versioned outputs. Input SHA256 values are recorded in the summary.
