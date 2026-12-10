# Bhayli buffered drainage connectivity evidence register

**Status:** reproducible OSM desktop screening. No field survey or verified drainage asset is claimed.

## Purpose

The existing Bhayli hydrology extraction was limited to a 500 m PBF acquisition buffer and clipped features to the project-defined study polygon. That produced zero clipped waterway lines and two mapped waterbody polygons. The three P1 road/flow-overlap candidates are not therefore supported by a complete drainage inventory.

This versioned workflow examines a 2 km context around the candidate study boundary and retains full mapped geometries that intersect that context. It creates separate waterway, waterbody and explicitly tagged drainage-candidate layers, plus two tabular registers:

- `p1_candidate_proximity.csv`: nearest mapped drainage/waterway/waterbody context for each of the three P1 terrain-screening candidates.
- `drainage_field_investigation_priority.csv`: explicitly tagged OSM drainage candidates ranked by distance to the nearest P1 candidate, with required field-verification gaps.

## Evidence rules

- Explicit drainage candidates are limited to OSM `waterway=drain/ditch`, positive `culvert=*`, `tunnel=culvert`, and water/stormwater/rainwater pipelines.
- General mapped streams, canals and waterbodies remain context layers; they are not automatically labelled stormwater assets.
- Complete source geometries are retained when they intersect the 2 km buffer; no artificial clipping endpoints are introduced.
- Distances are proximity screens only. They do not establish upstream/downstream connection or prove that a candidate is a culvert, drain, crossing or flood location.
- All generated rows remain `NOT_SURVEYED`. Dimensions, invert levels, condition, ownership, capacity, maintenance and hydraulic connectivity remain unknown.
- OSM absence is not evidence that a physical drain is absent.

## Reproducibility

Script: `scripts/extract_bhayli_drainage_context.py`  
Workflow: `.github/workflows/bhayli-drainage-context.yml`  
Source: `data/raw/osm_extracts/western-zone-latest.osm.pbf` (Git LFS)  
Outputs: `data/processed/bhayli/engineering/drainage_context_2km_v1/`

The workflow hydrates only the regional OSM PBF, validates all outputs and the three P1 candidates, uploads a 90-day artifact and commits the generated register. The source PBF checksum and ODbL attribution are recorded in the summary.

## Physical validation gate

No candidate can be promoted to a confirmed drainage crossing until a field record establishes its physical feature type, road identity, coordinates and accuracy, upstream/downstream connectivity, structure geometry, invert and road levels tied to a stated vertical datum, condition, photographs and independent review. Use `data/templates/drainage_asset_register_template.csv` for confirmed physical assets and `data/templates/flood_incident_observation_template.csv` for dated waterlogging observations.

The VMC Bhayali TP 04 / FP 157 stormwater drawing remains separate documentary design evidence. It is not georeferenced, not confirmed as built, and must not be linked to a P1 candidate without an authoritative approved/as-built layout and spatial verification.
