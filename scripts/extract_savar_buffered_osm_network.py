from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from pyproj import Transformer
from pyrosm import OSM
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BOUNDARY_PATH = DATA / "boundaries/savar_study_area.geojson"
LANDMARK_PATH = (
    DATA / "processed/savar/observed_flood_evidence/"
    / "savar_reported_waterlogging_evidence_2023.geojson"
)
PBF_PATH = DATA / "raw/osm_extracts/bangladesh-latest.osm.pbf"
NETWORK_DIR = DATA / "processed/savar/transport_network"
FACILITY_DIR = DATA / "processed/savar/essential_facilities"
METRIC_CRS = "EPSG:32646"
SOURCE_CRS = "EPSG:4326"
BUFFER_M = 2000
ACQUISITION_BUFFER_M = 3000
# Hydrography features are extracted separately from roads and are never treated as field-verified drains.

ROADS_OUTPUT = NETWORK_DIR / "savar_roads_buffer_2km.geojson"
NODES_OUTPUT = NETWORK_DIR / "savar_road_nodes_buffer_2km.geojson"
FACILITIES_OUTPUT = FACILITY_DIR / "savar_healthcare_facilities_buffer_2km.geojson"
INVENTORY_OUTPUT = NETWORK_DIR / "savar_osm_buffer_2km_inventory.json"
WATERWAYS_OUTPUT = NETWORK_DIR / "savar_waterways_buffer_2km.geojson"
WATERBODIES_OUTPUT = NETWORK_DIR / "savar_waterbodies_buffer_2km.geojson"
DRAINAGE_OUTPUT = NETWORK_DIR / "savar_drainage_assets_buffer_2km.geojson"
DRAINAGE_PRIORITY_OUTPUT = (
    NETWORK_DIR / "savar_drainage_candidate_field_priority_2km.csv"
)

ROAD_FIELDS = [
    "id", "u", "v", "highway", "name", "ref", "oneway", "lanes",
    "maxspeed", "surface", "access", "motor_vehicle", "bicycle", "foot",
    "bridge", "tunnel", "layer", "length", "osm_type", "version", "timestamp",
]
NODE_FIELDS = ["id", "lon", "lat", "version", "timestamp"]
FACILITY_FIELDS = [
    "id", "name", "amenity", "healthcare", "emergency", "operator",
    "opening_hours", "website", "phone", "addr:city", "addr:street",
    "addr:housenumber", "osm_type", "version", "timestamp",
]
HYDRO_FIELDS = [
    "id", "name", "waterway", "natural", "water", "landuse", "man_made",
    "width", "depth", "intermittent", "seasonal", "layer", "tunnel",
    "culvert", "covered", "substance", "bridge", "operator", "source",
    "osm_type", "version", "timestamp",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_geojson(frame: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    result = frame.copy()
    for column in result.columns:
        if column == result.geometry.name:
            continue
        if result[column].dtype == "object":
            result[column] = result[column].map(
                lambda value: (
                    json.dumps(value, ensure_ascii=False)
                    if isinstance(value, (list, dict, tuple))
                    else value
                )
            )
    return result


def select_fields(frame: gpd.GeoDataFrame, fields: list[str]) -> gpd.GeoDataFrame:
    available = [field for field in fields if field in frame.columns]
    available.append(frame.geometry.name)
    return clean_geojson(frame[available])


def category_counts(series: pd.Series) -> dict[str, int]:
    return {
        str(key): int(value)
        for key, value in series.dropna().astype(str).value_counts().items()
    }


def node_coordinate_audit(edges: gpd.GeoDataFrame) -> dict[str, Any]:
    samples: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for row in edges.itertuples():
        geometry = row.geometry
        if geometry is None or geometry.is_empty or geometry.geom_type != "LineString":
            continue
        coordinates = list(geometry.coords)
        if len(coordinates) < 2:
            continue
        samples[str(row.u)].append((float(coordinates[0][0]), float(coordinates[0][1])))
        samples[str(row.v)].append((float(coordinates[-1][0]), float(coordinates[-1][1])))

    records = []
    for node_id, points in samples.items():
        max_pairwise = 0.0
        for index, first in enumerate(points):
            for second in points[index + 1 :]:
                max_pairwise = max(
                    max_pairwise,
                    math.hypot(first[0] - second[0], first[1] - second[1]),
                )
        if max_pairwise > 1.0:
            records.append({
                "node_id": node_id,
                "endpoint_observations": len(points),
                "max_pairwise_spread_m": max_pairwise,
            })

    return {
        "unique_graph_nodes": len(samples),
        "nodes_with_spread_over_1m": len(records),
        "nodes_with_spread_over_5m": sum(row["max_pairwise_spread_m"] > 5 for row in records),
        "nodes_with_spread_over_10m": sum(row["max_pairwise_spread_m"] > 10 for row in records),
        "maximum_pairwise_spread_m": max(
            (row["max_pairwise_spread_m"] for row in records), default=0.0
        ),
        "largest_discrepancies": sorted(
            records, key=lambda row: row["max_pairwise_spread_m"], reverse=True
        )[:20],
    }



DRAINAGE_WATERWAY_VALUES = {"drain", "ditch"}
POSITIVE_TAG_VALUES = {"yes", "true", "1", "culvert", "pipe", "box", "arch"}
WATER_PIPE_SUBSTANCES = {"water", "stormwater", "rainwater"}


def _tag_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip().lower()


def classify_drainage_candidates(frame: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Keep only OSM features with explicit drainage-related tags."""
    if frame.empty:
        result = frame.copy()
        result["drainage_candidate_type"] = pd.Series(dtype="string")
        result["drainage_evidence_tags"] = pd.Series(dtype="string")
        return result

    selected = []
    candidate_types = []
    evidence_tags = []
    for _, row in frame.iterrows():
        waterway = _tag_text(row.get("waterway"))
        culvert = _tag_text(row.get("culvert"))
        tunnel = _tag_text(row.get("tunnel"))
        man_made = _tag_text(row.get("man_made"))
        substance = _tag_text(row.get("substance"))
        covered = _tag_text(row.get("covered"))
        tags = []
        candidate_type = None

        if tunnel == "culvert" or culvert in POSITIVE_TAG_VALUES or man_made == "culvert":
            candidate_type = "mapped_culvert_candidate"
        elif waterway == "drain" and covered in POSITIVE_TAG_VALUES:
            candidate_type = "mapped_covered_drain_candidate"
        elif waterway == "drain":
            candidate_type = "mapped_drain_candidate"
        elif waterway == "ditch":
            candidate_type = "mapped_ditch_candidate"
        elif man_made == "drain":
            candidate_type = "mapped_man_made_drain_candidate"
        elif man_made == "outfall":
            candidate_type = "mapped_outfall_candidate"
        elif man_made == "pumping_station":
            candidate_type = "mapped_pumping_station_candidate"
        elif man_made == "pipeline" and substance in WATER_PIPE_SUBSTANCES:
            candidate_type = "mapped_water_or_stormwater_pipeline"

        if candidate_type:
            for tag_name, tag_value in (
                ("waterway", waterway),
                ("culvert", culvert),
                ("tunnel", tunnel),
                ("man_made", man_made),
                ("substance", substance),
                ("covered", covered),
            ):
                if tag_value:
                    tags.append(f"{tag_name}={tag_value}")
            selected.append(row)
            candidate_types.append(candidate_type)
            evidence_tags.append(";".join(tags))

    if not selected:
        result = frame.iloc[0:0].copy()
        result["drainage_candidate_type"] = pd.Series(dtype="string")
        result["drainage_evidence_tags"] = pd.Series(dtype="string")
        return result

    result = gpd.GeoDataFrame(selected, geometry=frame.geometry.name, crs=frame.crs)
    result["drainage_candidate_type"] = candidate_types
    result["drainage_evidence_tags"] = evidence_tags
    identity = [field for field in ["osm_type", "id", "version"] if field in result.columns]
    if identity:
        result = result.drop_duplicates(subset=identity)
    return result


def drainage_candidate_priority_records(
    drainage_assets_metric: gpd.GeoDataFrame,
    metric_polygon: Any,
    landmark_metric: Any,
) -> list[dict[str, Any]]:
    records = []
    for index, row in drainage_assets_metric.iterrows():
        geometry = row.geometry
        distance_m = float(geometry.distance(landmark_metric))
        intersects_boundary = bool(geometry.intersects(metric_polygon))
        if intersects_boundary and distance_m <= 500:
            priority = "within_boundary_near_n5_landmark"
        elif intersects_boundary:
            priority = "within_boundary"
        elif distance_m <= 1000:
            priority = "buffer_only_near_n5_landmark"
        else:
            priority = "buffer_only"
        records.append({
            "source_row_index": str(index),
            "osm_type": row.get("osm_type"),
            "osm_id": row.get("id"),
            "drainage_candidate_type": row.get("drainage_candidate_type"),
            "waterway": row.get("waterway"),
            "culvert": row.get("culvert"),
            "tunnel": row.get("tunnel"),
            "man_made": row.get("man_made"),
            "length_m": round(float(geometry.length), 3),
            "distance_to_reported_n5_landmark_m": round(distance_m, 3),
            "intersects_project_boundary": intersects_boundary,
            "field_survey_priority": priority,
        })
    return sorted(
        records,
        key=lambda record: record["distance_to_reported_n5_landmark_m"],
    )


def main() -> None:
    required = (BOUNDARY_PATH, LANDMARK_PATH, PBF_PATH)
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing Savar OSM extraction inputs: {missing}")
    outputs = (
        ROADS_OUTPUT,
        NODES_OUTPUT,
        FACILITIES_OUTPUT,
        INVENTORY_OUTPUT,
        WATERWAYS_OUTPUT,
        WATERBODIES_OUTPUT,
        DRAINAGE_OUTPUT,
        DRAINAGE_PRIORITY_OUTPUT,
    )
    existing = [str(path) for path in outputs if path.exists()]
    if existing:
        raise FileExistsError(f"Refusing to overwrite existing outputs: {existing}")

    boundary = gpd.read_file(BOUNDARY_PATH).to_crs(SOURCE_CRS)
    if boundary.empty or boundary.crs is None:
        raise ValueError("Savar study boundary is empty or lacks CRS.")
    polygon = boundary.geometry.union_all()
    forward = Transformer.from_crs(SOURCE_CRS, METRIC_CRS, always_xy=True).transform
    backward = Transformer.from_crs(METRIC_CRS, SOURCE_CRS, always_xy=True).transform
    metric_polygon = transform(forward, polygon)
    buffered_metric_polygon = metric_polygon.buffer(BUFFER_M)
    buffered_polygon = transform(backward, buffered_metric_polygon)
    acquisition_polygon = transform(
        backward, metric_polygon.buffer(ACQUISITION_BUFFER_M)
    )

    print("Opening regional Bangladesh OSM PBF...")
    osm = OSM(
        str(PBF_PATH),
        bounding_box=list(acquisition_polygon.bounds),
        keep_node_info=True,
    )
    print("Extracting full driving-network segments...")
    nodes, edges = osm.get_network(
        network_type="driving",
        nodes=True,
        extra_attributes=[
            "surface", "bridge", "tunnel", "layer", "junction",
            "service", "vehicle", "motorcar",
        ],
    )
    if nodes is None or nodes.empty or edges is None or edges.empty:
        raise RuntimeError("Pyrosm returned an empty road network.")
    if nodes.crs is None:
        nodes = nodes.set_crs(SOURCE_CRS)
    else:
        nodes = nodes.to_crs(SOURCE_CRS)
    if edges.crs is None:
        edges = edges.set_crs(SOURCE_CRS)
    else:
        edges = edges.to_crs(SOURCE_CRS)

    # Keep complete original OSM edge geometries. Do not clip lines at the
    # study boundary: clipping changes endpoints but leaves original u/v IDs.
    edges = edges[
        edges.geometry.notna()
        & ~edges.geometry.is_empty
        & edges.geometry.intersects(buffered_polygon)
    ].copy()
    if edges.empty:
        raise RuntimeError("No complete road segments intersect the 2 km buffer.")

    nodes = nodes[
        nodes.geometry.notna()
        & ~nodes.geometry.is_empty
        & nodes.geometry.intersects(buffered_polygon)
    ].copy()

    facility_raw = osm.get_data_by_custom_criteria(
        osm_keys_to_keep=["amenity", "healthcare", "emergency"],
        keep_nodes=True,
        keep_ways=True,
        keep_relations=True,
        keep_other_tags=False,
    )
    if facility_raw is None or facility_raw.empty:
        raise RuntimeError("No healthcare/emergency features returned from PBF.")
    if facility_raw.crs is None:
        facility_raw = facility_raw.set_crs(SOURCE_CRS)
    else:
        facility_raw = facility_raw.to_crs(SOURCE_CRS)
    facility_raw = facility_raw[
        facility_raw.geometry.notna()
        & ~facility_raw.geometry.is_empty
        & facility_raw.geometry.intersects(buffered_polygon)
    ].copy()

    amenity = facility_raw.get(
        "amenity", pd.Series(index=facility_raw.index, dtype="object")
    ).fillna("").astype(str)
    healthcare = facility_raw.get(
        "healthcare", pd.Series(index=facility_raw.index, dtype="object")
    ).fillna("").astype(str)
    emergency = facility_raw.get(
        "emergency", pd.Series(index=facility_raw.index, dtype="object")
    ).fillna("").astype(str)
    healthcare_mask = (
        healthcare.ne("")
        | amenity.isin(["hospital", "clinic", "doctors", "dentist", "pharmacy"])
        | emergency.ne("")
    )
    facilities = facility_raw[healthcare_mask].copy()
    if facilities.empty:
        raise RuntimeError("No healthcare facilities found inside the 2 km buffer.")

    print("Extracting mapped OSM waterways and waterbodies...")
    hydro_raw = osm.get_data_by_custom_criteria(
        osm_keys_to_keep=[
            "waterway", "natural", "water", "landuse", "man_made",
            "culvert", "tunnel", "substance", "covered",
        ],
        keep_nodes=False,
        keep_ways=True,
        keep_relations=True,
        keep_other_tags=False,
    )
    if hydro_raw is None or hydro_raw.empty:
        hydro_raw = gpd.GeoDataFrame(geometry=[], crs=SOURCE_CRS)
    elif hydro_raw.crs is None:
        hydro_raw = hydro_raw.set_crs(SOURCE_CRS)
    else:
        hydro_raw = hydro_raw.to_crs(SOURCE_CRS)
    if not hydro_raw.empty:
        hydro_raw = hydro_raw[
            hydro_raw.geometry.notna()
            & ~hydro_raw.geometry.is_empty
            & hydro_raw.geometry.intersects(buffered_polygon)
        ].copy()
        waterway_tag = hydro_raw.get(
            "waterway", pd.Series(index=hydro_raw.index, dtype="object")
        ).fillna("").astype(str)
        natural_tag = hydro_raw.get(
            "natural", pd.Series(index=hydro_raw.index, dtype="object")
        ).fillna("").astype(str)
        water_tag = hydro_raw.get(
            "water", pd.Series(index=hydro_raw.index, dtype="object")
        ).fillna("").astype(str)
        landuse_tag = hydro_raw.get(
            "landuse", pd.Series(index=hydro_raw.index, dtype="object")
        ).fillna("").astype(str)
        man_made_tag = hydro_raw.get(
            "man_made", pd.Series(index=hydro_raw.index, dtype="object")
        ).fillna("").astype(str)
        geometry_types = hydro_raw.geometry.geom_type
        line_mask = (
            geometry_types.isin(["LineString", "MultiLineString"])
            & (
                waterway_tag.ne("")
                | man_made_tag.isin(["drain", "pipeline", "pumping_station"])
            )
        )
        polygon_mask = (
            geometry_types.isin(["Polygon", "MultiPolygon"])
            & (
                natural_tag.eq("water")
                | water_tag.ne("")
                | landuse_tag.eq("reservoir")
                | waterway_tag.eq("riverbank")
            )
        )
        waterways = hydro_raw[line_mask].copy()
        waterbodies = hydro_raw[polygon_mask].copy()
        drainage_assets = classify_drainage_candidates(hydro_raw)
    else:
        waterways = hydro_raw.copy()
        waterbodies = hydro_raw.copy()
        drainage_assets = classify_drainage_candidates(hydro_raw)

    landmark_frame = gpd.read_file(LANDMARK_PATH)
    landmark_frame = landmark_frame[
        landmark_frame["feature_role"].eq("reported_event_landmark_reference")
    ]
    if len(landmark_frame) != 1:
        raise ValueError("Expected one reported N5 landmark proxy for drainage prioritisation.")
    landmark_metric = landmark_frame.to_crs(METRIC_CRS).geometry.iloc[0]
    drainage_assets_metric = drainage_assets.to_crs(METRIC_CRS)
    priority_records = drainage_candidate_priority_records(
        drainage_assets_metric, metric_polygon, landmark_metric
    )
    priority_by_index = {
        record["source_row_index"]: record for record in priority_records
    }
    if not drainage_assets.empty:
        drainage_assets["distance_to_reported_n5_landmark_m"] = [
            priority_by_index[str(index)]["distance_to_reported_n5_landmark_m"]
            for index in drainage_assets.index
        ]
        drainage_assets["intersects_project_boundary"] = [
            priority_by_index[str(index)]["intersects_project_boundary"]
            for index in drainage_assets.index
        ]
        drainage_assets["field_survey_priority"] = [
            priority_by_index[str(index)]["field_survey_priority"]
            for index in drainage_assets.index
        ]
    else:
        drainage_assets["distance_to_reported_n5_landmark_m"] = pd.Series(dtype="float64")
        drainage_assets["intersects_project_boundary"] = pd.Series(dtype="bool")
        drainage_assets["field_survey_priority"] = pd.Series(dtype="string")

    roads_out = select_fields(edges, ROAD_FIELDS)
    nodes_out = select_fields(nodes, NODE_FIELDS)
    facilities_out = select_fields(facilities, FACILITY_FIELDS)
    waterways_out = select_fields(waterways, HYDRO_FIELDS)
    waterbodies_out = select_fields(waterbodies, HYDRO_FIELDS)
    drainage_out = select_fields(
        drainage_assets,
        HYDRO_FIELDS
        + [
            "drainage_candidate_type",
            "drainage_evidence_tags",
            "distance_to_reported_n5_landmark_m",
            "intersects_project_boundary",
            "field_survey_priority",
        ],
    )
    for path in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
    roads_out.to_file(ROADS_OUTPUT, driver="GeoJSON", index=False)
    nodes_out.to_file(NODES_OUTPUT, driver="GeoJSON", index=False)
    facilities_out.to_file(FACILITIES_OUTPUT, driver="GeoJSON", index=False)
    for frame, path in (
        (waterways_out, WATERWAYS_OUTPUT),
        (waterbodies_out, WATERBODIES_OUTPUT),
        (drainage_out, DRAINAGE_OUTPUT),
    ):
        if frame.empty:
            path.write_text(
                json.dumps({"type": "FeatureCollection", "features": []}),
                encoding="utf-8",
            )
        else:
            frame.to_file(path, driver="GeoJSON", index=False)

    priority_csv = pd.DataFrame(priority_records).drop(
        columns=["source_row_index"], errors="ignore"
    )
    if priority_csv.empty:
        priority_csv = pd.DataFrame(columns=[
            "osm_type", "osm_id", "drainage_candidate_type", "waterway",
            "culvert", "tunnel", "man_made", "length_m",
            "distance_to_reported_n5_landmark_m", "intersects_project_boundary",
            "field_survey_priority",
        ])
    priority_csv.to_csv(DRAINAGE_PRIORITY_OUTPUT, index=False)

    coordinate_audit = node_coordinate_audit(edges.to_crs(METRIC_CRS))
    timestamp_values = pd.to_numeric(
        edges.get("timestamp", pd.Series(dtype="float64")), errors="coerce"
    ).dropna()
    timestamp_range = None
    if not timestamp_values.empty:
        timestamp_range = {
            "oldest_edge_timestamp_utc": datetime.fromtimestamp(
                int(timestamp_values.min()), UTC
            ).isoformat(),
            "newest_edge_timestamp_utc": datetime.fromtimestamp(
                int(timestamp_values.max()), UTC
            ).isoformat(),
        }

    inventory = {
        "study_area": "Savar, Dhaka, Bangladesh",
        "source": "OpenStreetMap Bangladesh PBF extract",
        "source_file": str(PBF_PATH.relative_to(ROOT)),
        "source_file_bytes": PBF_PATH.stat().st_size,
        "source_file_sha256": sha256_file(PBF_PATH),
        "source_license": "Open Database License (ODbL) 1.0",
        "attribution": "© OpenStreetMap contributors",
        "processed_utc": datetime.now(UTC).isoformat(),
        "network_type": "driving",
        "project_boundary": str(BOUNDARY_PATH.relative_to(ROOT)),
        "project_boundary_crs": SOURCE_CRS,
        "metric_crs": METRIC_CRS,
        "network_buffer_m": BUFFER_M,
        "pbf_acquisition_bbox_buffer_m": ACQUISITION_BUFFER_M,
        "geometry_policy": (
            "Retain complete OSM road segment geometries intersecting the 2 km "
            "buffer; do not clip edges to the study boundary, preserving original "
            "OSM u/v node endpoint identity."
        ),
        "road_segment_count": int(len(roads_out)),
        "unique_osm_way_count": int(roads_out["id"].nunique()) if "id" in roads_out else None,
        "road_node_count": int(len(nodes_out)),
        "healthcare_feature_count": int(len(facilities_out)),
        "waterway_feature_count": int(len(waterways_out)),
        "waterway_tag_counts": category_counts(
            waterways.get("waterway", pd.Series(dtype="object"))
        ),
        "waterbody_feature_count": int(len(waterbodies_out)),
        "drainage_candidate_count": int(len(drainage_out)),
        "drainage_candidate_type_counts": category_counts(
            drainage_assets.get("drainage_candidate_type", pd.Series(dtype="object"))
        ),
        "drainage_candidates_within_project_boundary": int(
            sum(record["intersects_project_boundary"] for record in priority_records)
        ),
        "drainage_candidates_outside_project_boundary": int(
            sum(not record["intersects_project_boundary"] for record in priority_records)
        ),
        "drainage_candidates_within_1km_of_reported_n5_landmark": int(
            sum(
                record["distance_to_reported_n5_landmark_m"] <= 1000
                for record in priority_records
            )
        ),
        "nearest_drainage_candidate_to_reported_n5_landmark_m": min(
            (
                record["distance_to_reported_n5_landmark_m"]
                for record in priority_records
            ),
            default=None,
        ),
        "drainage_candidate_field_priority_csv": str(
            DRAINAGE_PRIORITY_OUTPUT.relative_to(ROOT)
        ),
        "waterbody_tag_counts": category_counts(
            waterbodies.get("water", pd.Series(dtype="object"))
        ),
        "waterbody_natural_counts": category_counts(
            waterbodies.get("natural", pd.Series(dtype="object"))
        ),
        "amenity_counts": category_counts(amenity.loc[facilities.index]),
        "healthcare_tag_counts": category_counts(healthcare.loc[facilities.index]),
        "emergency_tag_counts": category_counts(emergency.loc[facilities.index]),
        "road_node_coordinate_audit": coordinate_audit,
        "osm_edge_timestamp_range": timestamp_range,
        "outputs": [
            str(ROADS_OUTPUT.relative_to(ROOT)),
            str(NODES_OUTPUT.relative_to(ROOT)),
            str(FACILITIES_OUTPUT.relative_to(ROOT)),
            str(WATERWAYS_OUTPUT.relative_to(ROOT)),
            str(WATERBODIES_OUTPUT.relative_to(ROOT)),
            str(DRAINAGE_OUTPUT.relative_to(ROOT)),
            str(DRAINAGE_PRIORITY_OUTPUT.relative_to(ROOT)),
        ],
        "limitations": [
            "OSM completeness varies; this is not an official road or healthcare register.",
            "The Bangladesh latest PBF is a current snapshot, not a historical October 2023 network reconstruction.",
            "Drainage-candidate distances are measured to a media-landmark proxy, not a surveyed flood location.",
            "Field-survey priority is a proximity screen only; it does not verify a physical drain, culvert, hydraulic connection or flood pathway.",
            "OSM element timestamps describe database edits, not construction dates, asset installation dates or verified operating dates.",
            "The 2 km buffer is an analytical context extent, not an administrative boundary.",
            "The driving network excludes pedestrian-only links and may not represent every emergency access mode.",
            "Facility locations are mapped OSM objects, not verified entrances or service availability.",
            "Retaining complete edge geometries can include short portions outside the buffer where a full OSM segment crosses the buffer boundary.",
            "No road condition, flood passability, drainage capacity or observed closure is established.",
        ],
    }
    INVENTORY_OUTPUT.write_text(
        json.dumps(inventory, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "road_segments": inventory["road_segment_count"],
        "unique_ways": inventory["unique_osm_way_count"],
        "nodes": inventory["road_node_count"],
        "healthcare_features": inventory["healthcare_feature_count"],
        "waterway_features": inventory["waterway_feature_count"],
        "waterbody_features": inventory["waterbody_feature_count"],
        "drainage_candidates": inventory["drainage_candidate_count"],
        "drainage_candidate_types": inventory["drainage_candidate_type_counts"],
        "node_spread_over_1m": coordinate_audit["nodes_with_spread_over_1m"],
        "maximum_node_spread_m": coordinate_audit["maximum_pairwise_spread_m"],
        "outputs": inventory["outputs"],
    }, indent=2))


if __name__ == "__main__":
    main()
