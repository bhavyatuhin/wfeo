from __future__ import annotations

import json
from datetime import datetime, timezone

import geopandas as gpd
import pandas as pd

import audit_bhayli_drainage_topology as audit


def run_audit() -> dict:
    if audit.OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing output: {audit.OUTPUT_DIR}"
        )

    required = [
        audit.CONTEXT_DIR / "waterways_2km.geojson",
        audit.CONTEXT_DIR / "explicit_drainage_candidates_2km.geojson",
        audit.ROADS_FILE,
        audit.CANDIDATES_FILE,
    ]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)

    waterways = gpd.read_file(required[0])
    explicit_drainage = gpd.read_file(required[1])
    roads = gpd.read_file(audit.ROADS_FILE)
    candidates = gpd.read_file(audit.CANDIDATES_FILE)

    for name, frame in [
        ("waterways", waterways),
        ("roads", roads),
        ("candidates", candidates),
    ]:
        if frame.empty or frame.crs is None:
            raise ValueError(f"{name} layer is empty or has no CRS")

    if not waterways.geometry.geom_type.isin(
        ["LineString", "MultiLineString"]
    ).all():
        raise ValueError("Waterway context must contain only line geometries")

    waterways = waterways.to_crs(audit.CRS).reset_index(drop=True)
    roads = roads.to_crs(audit.CRS).reset_index(drop=True)
    candidates = (
        candidates[candidates["candidate_id"].isin(audit.P1_IDS)]
        .to_crs(audit.CRS)
        .reset_index(drop=True)
    )
    explicit_drainage = explicit_drainage.to_crs(audit.CRS).reset_index(
        drop=True
    )
    if set(candidates["candidate_id"]) != audit.P1_IDS:
        raise ValueError("All three required P1 candidate IDs must be present")

    topology = audit.build_waterway_topology(waterways)
    crossings, crossing_points = audit.build_road_crossings(
        roads, waterways, candidates
    )
    p1_summary = audit.build_p1_summary(
        candidates, crossings, crossing_points, waterways
    )

    audit.OUTPUT_DIR.mkdir(parents=True)
    topology.to_csv(
        audit.OUTPUT_DIR / "waterway_topology_relations.csv", index=False
    )
    crossings.to_csv(
        audit.OUTPUT_DIR / "road_waterway_crossing_candidates.csv",
        index=False,
    )
    p1_summary.to_csv(
        audit.OUTPUT_DIR / "p1_connectivity_evidence_summary.csv",
        index=False,
    )
    crossing_geojson = (
        audit.OUTPUT_DIR / "road_waterway_crossing_candidates.geojson"
    )
    if crossing_points.empty:
        crossing_geojson.write_text(
            json.dumps(
                {
                    "type": "FeatureCollection",
                    "name": "road_waterway_crossing_candidates",
                    "features": [],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    else:
        crossing_points.to_crs("EPSG:4326").to_file(
            crossing_geojson, driver="GeoJSON"
        )

    exact_crossings = (
        crossings[crossings["geometry_intersects"]]
        if not crossings.empty
        else pd.DataFrame()
    )
    summary = {
        "study_area": "Bhayli, Vadodara, India",
        "audit_version": "v1",
        "processed_utc": datetime.now(timezone.utc).isoformat(),
        "metric_crs": audit.CRS,
        "inputs": {
            str(path.relative_to(audit.ROOT)): audit.sha256_file(path)
            for path in required
        },
        "mapped_waterway_line_count": int(len(waterways)),
        "mapped_road_segment_count": int(len(roads)),
        "explicit_drainage_candidate_count": int(len(explicit_drainage)),
        "waterway_pair_relations_with_intersection_or_gap_le_0_5m": int(
            len(topology)
        ),
        "waterway_pair_exact_geometry_intersections": (
            int(topology["geometry_intersects"].sum())
            if not topology.empty
            else 0
        ),
        "road_waterway_pairs_within_15m": int(len(crossings)),
        "road_waterway_exact_geometry_intersections": int(
            len(exact_crossings)
        ),
        "road_waterway_nearby_nonintersections": int(
            len(crossings) - len(exact_crossings)
        ),
        "field_verified_crossings": 0,
        "field_verified_hydraulic_links": 0,
        "p1_candidate_count": int(len(candidates)),
        "interpretation_rules": [
            "A geometric line intersection is a mapped crossing-investigation lead, not a verified physical crossing.",
            "Bridge, tunnel and layer tags are context only; they do not prove a water passage or hydraulic connection.",
            "Near-crossing records within 15 m are proximity candidates and are not intersections.",
            "Waterway line intersections are map-topology evidence only; flow direction and hydraulic continuity remain unknown.",
            "No feature is field verified by this audit.",
            "No drainage capacity, discharge, flood depth, overtopping or road passability is calculated.",
            "OSM absence is not evidence of physical absence.",
        ],
        "outputs": [
            "waterway_topology_relations.csv",
            "road_waterway_crossing_candidates.csv",
            "road_waterway_crossing_candidates.geojson",
            "p1_connectivity_evidence_summary.csv",
        ],
    }
    (
        audit.OUTPUT_DIR / "topology_audit_summary.json"
    ).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
