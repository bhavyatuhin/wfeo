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
        )
    else:
        points = gpd.GeoDataFrame(
            columns=["crossing_evidence_class", "geometry"],
            geometry="geometry",
            crs=CRS,
        )
    return pd.DataFrame(rows), points


def build_p1_summary(
    candidates: gpd.GeoDataFrame,
    crossings: pd.DataFrame,
    crossing_points: gpd.GeoDataFrame,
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
        nearest_record_distance = None
        nearest_record_waterway_ref = ""
        nearest_record_road_ref = ""
        nearest_record_class = ""
        nearest_exact_distance = None
        nearest_exact_waterway_ref = ""
        nearest_exact_road_ref = ""
        exact_crossings_within_500m = 0

        if not crossing_points.empty:
            record_distances = crossing_points.geometry.distance(point)
            nearest_record_index = int(record_distances.idxmin())
            nearest_record_distance = float(
                record_distances.loc[nearest_record_index]
            )
            nearest_record = crossings.iloc[nearest_record_index]
            nearest_record_waterway_ref = str(
                nearest_record["waterway_osm_ref"]
            )
            nearest_record_road_ref = str(nearest_record["road_osm_ref"])
            nearest_record_class = str(
                nearest_record["crossing_evidence_class"]
            )

            exact_mask = crossings["geometry_intersects"].astype(bool)
            exact_crossing_points = (
                crossing_points.loc[exact_mask.to_numpy()].reset_index(drop=True)
            )
            exact_crossing_rows = crossings.loc[exact_mask].reset_index(drop=True)
            if not exact_crossing_points.empty:
                exact_distances = exact_crossing_points.geometry.distance(point)
                nearest_exact_index = int(exact_distances.idxmin())
                nearest_exact_distance = float(
                    exact_distances.loc[nearest_exact_index]
                )
                nearest_exact = exact_crossing_rows.iloc[nearest_exact_index]
                nearest_exact_waterway_ref = str(
                    nearest_exact["waterway_osm_ref"]
                )
                nearest_exact_road_ref = str(nearest_exact["road_osm_ref"])
                exact_crossings_within_500m = int(
                    (exact_distances <= 500).sum()
                )

        rows.append(
            {
                "candidate_id": candidate["candidate_id"],
                "osm_road_ids": candidate.get("osm_road_ids", ""),
                "nearest_mapped_waterway_distance_m": nearest_waterway,
                "nearest_road_waterway_investigation_record_distance_m": nearest_record_distance,
                "nearest_investigation_record_waterway_osm_ref": nearest_record_waterway_ref,
                "nearest_investigation_record_road_osm_ref": nearest_record_road_ref,
                "nearest_investigation_record_evidence_class": nearest_record_class,
                "nearest_exact_mapped_crossing_distance_m": nearest_exact_distance,
                "nearest_exact_crossing_waterway_osm_ref": nearest_exact_waterway_ref,
                "nearest_exact_crossing_road_osm_ref": nearest_exact_road_ref,
                "exact_mapped_crossings_within_500m": exact_crossings_within_500m,
                "crossing_evidence_status": (
                    "EXACT_MAPPED_CROSSING_WITHIN_500M_REQUIRES_FIELD_CHECK"
                    if exact_crossings_within_500m > 0
                    else "NO_EXACT_MAPPED_CROSSING_WITHIN_500M"
                ),
                "mapped_crossing_context_status": (
                    "EXACT_MAPPED_CROSSINGS_EXIST_IN_2KM_CONTEXT"
                    if not crossings.empty
                    and bool(crossings["geometry_intersects"].astype(bool).any())
                    else "NO_EXACT_MAPPED_CROSSINGS_IN_2KM_CONTEXT"
                ),
                "physical_crossing_status": "UNKNOWN",
                "hydraulic_connectivity_status": "UNKNOWN",
                "field_verification_status": "NOT_SURVEYED",
            }
        )
    return pd.DataFrame(rows)
