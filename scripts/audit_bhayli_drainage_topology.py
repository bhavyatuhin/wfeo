from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
from shapely.ops import nearest_points

ROOT = Path(__file__).resolve().parents[1]
CRS = "EPSG:32643"
CONTEXT_DIR = (
    ROOT
    / "data/processed/bhayli/engineering/drainage_context_2km_v1"
)
ROADS_FILE = (
    ROOT
    / "data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson"
)
CANDIDATES_FILE = (
    ROOT
    / "data/processed/bhayli/engineering/"
    / "candidate_site_prioritisation_v1/candidate_sites_30m.geojson"
)
OUTPUT_DIR = (
    ROOT
    / "data/processed/bhayli/engineering/drainage_topology_audit_v1"
)
P1_IDS = {
    "BHY-30M-C29FA48608",
    "BHY-30M-C6941365ED",
    "BHY-30M-37070D13C7",
}
NEAR_CROSSING_M = 15.0
TOPOLOGY_GAP_M = 0.5


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def osm_ref(row: pd.Series) -> str:
    osm_type = row.get("osm_type")
    osm_id = row.get("id")
    if pd.isna(osm_id):
        return ""
    return f"{osm_type if pd.notna(osm_type) else 'unknown'}:{osm_id}"


def _tag(row: pd.Series, key: str) -> str:
    value = row.get(key)
    return str(value) if pd.notna(value) else ""


def _intersection_point(geometry: Any, left: Any, right: Any) -> Point:
    if geometry is not None and not geometry.is_empty:
        return geometry.representative_point()
    left_point, right_point = nearest_points(left, right)
    return left_point.interpolate(0.5, right_point) if False else Point(
        (left_point.x + right_point.x) / 2,
        (left_point.y + right_point.y) / 2,
    )


def build_waterway_topology(waterways: gpd.GeoDataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for left_index in range(len(waterways)):
        left = waterways.iloc[left_index]
        for right_index in range(left_index + 1, len(waterways)):
            right = waterways.iloc[right_index]
            distance = float(left.geometry.distance(right.geometry))
            intersects = bool(left.geometry.intersects(right.geometry))
            if not intersects and distance > TOPOLOGY_GAP_M:
                continue
            intersection = left.geometry.intersection(right.geometry)
            rows.append(
                {
                    "waterway_a_osm_ref": osm_ref(left),
                    "waterway_a_tag": _tag(left, "waterway"),
                    "waterway_b_osm_ref": osm_ref(right),
                    "waterway_b_tag": _tag(right, "waterway"),
                    "geometry_distance_m": distance,
                    "geometry_intersects": intersects,
                    "intersection_geometry_type": (
                        intersection.geom_type if intersects else ""
                    ),
                    "topology_evidence_class": (
                        "mapped_geometry_intersection"
                        if intersects
                        else "nearby_geometry_gap_not_connected"
                    ),
                    "hydraulic_connectivity_status": "UNKNOWN",
                    "field_verification_status": "NOT_SURVEYED",
                }
            )
    return pd.DataFrame(rows)


def build_road_crossings(
    roads: gpd.GeoDataFrame,
    waterways: gpd.GeoDataFrame,
    candidates: gpd.GeoDataFrame,
) -> tuple[pd.DataFrame, gpd.GeoDataFrame]:
    rows: list[dict[str, Any]] = []
    point_features: list[dict[str, Any]] = []

    for road_index, road in roads.iterrows():
        road_geometry = road.geometry
        if road_geometry is None or road_geometry.is_empty:
            continue
        for _, waterway in waterways.iterrows():
            water_geometry = waterway.geometry
            if water_geometry is None or water_geometry.is_empty:
                continue
            distance = float(road_geometry.distance(water_geometry))
            intersects = bool(road_geometry.intersects(water_geometry))
            if not intersects and distance > NEAR_CROSSING_M:
                continue

            intersection = (
                road_geometry.intersection(water_geometry)
                if intersects
                else None
            )
            point = _intersection_point(
                intersection, road_geometry, water_geometry
            )
            bridge = _tag(road, "bridge").lower()
            tunnel = _tag(road, "tunnel").lower()
            if intersects:
                if bridge in {"yes", "viaduct", "aqueduct"}:
                    evidence = "mapped_intersection_road_bridge_tagged"
                elif tunnel in {"yes", "culvert"}:
                    evidence = "mapped_intersection_road_tunnel_tagged"
                else:
                    evidence = "mapped_geometry_intersection_unclassified"
            else:
                evidence = "nearby_geometry_only_not_intersecting"

            row = {
                "road_feature_index": int(road_index),
                "road_osm_ref": osm_ref(road),
                "road_u_node": _tag(road, "u"),
                "road_v_node": _tag(road, "v"),
                "road_name": _tag(road, "name"),
                "road_class": _tag(road, "highway"),
                "road_bridge_tag": bridge,
                "road_tunnel_tag": tunnel,
                "road_layer_tag": _tag(road, "layer"),
                "road_segment_length_m": float(road_geometry.length),
                "waterway_osm_ref": osm_ref(waterway),
                "waterway_tag": _tag(waterway, "waterway"),
                "waterway_tunnel_tag": _tag(waterway, "tunnel"),
                "geometry_distance_m": distance,
                "geometry_intersects": intersects,
                "intersection_geometry_type": (
                    intersection.geom_type if intersection is not None else ""
                ),
                "crossing_evidence_class": evidence,
                "nearest_p1_candidate_id": "",
                "distance_to_nearest_p1_candidate_m": None,
                "field_verification_status": "NOT_SURVEYED",
                "physical_crossing_status": "UNKNOWN",
                "hydraulic_connectivity_status": "UNKNOWN",
                "interpretation": (
                    "Mapped line intersection is a crossing-investigation "
                    "lead only; bridge/tunnel tags and geometry do not "
                    "establish a functioning drainage connection."
                    if intersects
                    else "Proximity threshold only; no geometric crossing "
                    "is established."
                ),
                "geometry": point,
            }
            if not candidates.empty:
                distances = candidates.geometry.distance(point)
                nearest_index = distances.idxmin()
                nearest = candidates.loc[nearest_index]
                row["nearest_p1_candidate_id"] = str(nearest["candidate_id"])
                row["distance_to_nearest_p1_candidate_m"] = float(
                    distances.loc[nearest_index]
                )
            rows.append({key: value for key, value in row.items() if key != "geometry"})
            point_features.append(row)

    if point_features:
        points = gpd.GeoDataFrame(
            point_features, geometry="geometry", crs=CRS
        ).to_crs("EPSG:4326")
    else:
        points = gpd.GeoDataFrame(
            columns=["crossing_evidence_class", "geometry"],
            geometry="geometry",
            crs=CRS,
        ).to_crs("EPSG:4326")
    return pd.DataFrame(rows), points


def build_p1_summary(
    candidates: gpd.GeoDataFrame,
    crossings: pd.DataFrame,
    waterways: gpd.GeoDataFrame,
) -> pd.DataFrame:
    rows = []
    for _, candidate in candidates.iterrows():
        point = candidate.geometry
        nearest_waterway = (
            float(waterways.geometry.distance(point).min())
            if not waterways.empty
            else None
        )
        subset = crossings[
            crossings["nearest_p1_candidate_id"] == str(candidate["candidate_id"])
        ] if not crossings.empty else pd.DataFrame()
        exact = (
            subset[subset["geometry_intersects"]]
            if not subset.empty
            else pd.DataFrame()
        )
        rows.append(
            {
                "candidate_id": candidate["candidate_id"],
                "osm_road_ids": candidate.get("osm_road_ids", ""),
                "nearest_mapped_waterway_distance_m": nearest_waterway,
                "nearby_road_waterway_records_within_15m": int(len(subset)),
                "exact_mapped_road_waterway_intersections": int(len(exact)),
                "nearest_crossing_investigation_distance_m": (
                    float(subset["distance_to_nearest_p1_candidate_m"].min())
                    if not subset.empty
                    else None
                ),
                "crossing_evidence_status": (
                    "MAPPED_INTERSECTION_REQUIRES_FIELD_CHECK"
                    if not exact.empty
                    else "NO_EXACT_MAPPED_INTERSECTION_IN_SCREENED_CONTEXT"
                ),
                "physical_crossing_status": "UNKNOWN",
                "hydraulic_connectivity_status": "UNKNOWN",
                "field_verification_status": "NOT_SURVEYED",
            }
        )
    return pd.DataFrame(rows)


def run_audit() -> dict[str, Any]:
    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing output: {OUTPUT_DIR}"
        )
    required = [
        CONTEXT_DIR / "waterways_2km.geojson",
        CONTEXT_DIR / "explicit_drainage_candidates_2km.geojson",
        ROADS_FILE,
        CANDIDATES_FILE,
    ]
    for path in required:
        if not path.is_file():
            raise FileNotFoundError(path)

    waterways = gpd.read_file(required[0])
    explicit_drainage = gpd.read_file(required[1])
    roads = gpd.read_file(ROADS_FILE)
    candidates = gpd.read_file(CANDIDATES_FILE)
    for name, frame in [
        ("waterways", waterways),
        ("roads", roads),
        ("candidates", candidates),
    ]:
        if frame.empty or frame.crs is None:
            raise ValueError(f"{name} layer is empty or has no CRS")
    if waterways.geometry.geom_type.isin(["LineString", "MultiLineString"]).sum() != len(waterways):
        raise ValueError("Waterway context must contain only line geometries")

    waterways = waterways.to_crs(CRS).reset_index(drop=True)
    roads = roads.to_crs(CRS).reset_index(drop=True)
    candidates = candidates[
        candidates["candidate_id"].isin(P1_IDS)
    ].to_crs(CRS).reset_index(drop=True)
    explicit_drainage = explicit_drainage.to_crs(CRS).reset_index(drop=True)
    if set(candidates["candidate_id"]) != P1_IDS:
        raise ValueError("All three required P1 candidate IDs must be present")

    topology = build_waterway_topology(waterways)
    crossings, crossing_points = build_road_crossings(
        roads, waterways, candidates
    )
    p1_summary = build_p1_summary(candidates, crossings, waterways)

    OUTPUT_DIR.mkdir(parents=True)
    topology.to_csv(OUTPUT_DIR / "waterway_topology_relations.csv", index=False)
    crossings.to_csv(OUTPUT_DIR / "road_waterway_crossing_candidates.csv", index=False)
    p1_summary.to_csv(OUTPUT_DIR / "p1_connectivity_evidence_summary.csv", index=False)
    crossing_points.to_file(
        OUTPUT_DIR / "road_waterway_crossing_candidates.geojson",
        driver="GeoJSON",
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
        "metric_crs": CRS,
        "inputs": {
            str(path.relative_to(ROOT)): sha256_file(path)
            for path in required
        },
        "mapped_waterway_line_count": int(len(waterways)),
        "mapped_road_segment_count": int(len(roads)),
        "explicit_drainage_candidate_count": int(len(explicit_drainage)),
        "waterway_pair_relations_with_intersection_or_gap_le_0_5m": int(len(topology)),
        "waterway_pair_exact_geometry_intersections": int(
            topology["geometry_intersects"].sum()
        ) if not topology.empty else 0,
        "road_waterway_pairs_within_15m": int(len(crossings)),
        "road_waterway_exact_geometry_intersections": int(len(exact_crossings)),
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
            "OSM absence is not evidence of physical absence."
        ],
        "outputs": [
            "waterway_topology_relations.csv",
            "road_waterway_crossing_candidates.csv",
            "road_waterway_crossing_candidates.geojson",
            "p1_connectivity_evidence_summary.csv",
        ],
    }
    (OUTPUT_DIR / "topology_audit_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
