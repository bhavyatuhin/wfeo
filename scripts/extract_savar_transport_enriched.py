
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
from pyproj import Transformer
from pyrosm import OSM
from shapely import make_valid
from shapely.ops import transform


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

BOUNDARY_FILE = DATA / "boundaries" / "savar_study_area.geojson"
PBF_FILE = DATA / "raw" / "osm_extracts" / "bangladesh-latest.osm.pbf"

NETWORK_DIR = DATA / "processed" / "transport_network"
FACILITY_DIR = DATA / "processed" / "essential_facilities"

METRIC_CRS = "EPSG:32646"
SOURCE_CRS = "EPSG:4326"
BUFFER_METRES = 500

ROAD_FIELDS = [
    "id", "u", "v", "highway", "name", "ref",
    "oneway", "lanes", "maxspeed", "surface",
    "access", "motor_vehicle", "bicycle", "foot",
    "bridge", "tunnel", "layer", "length",
    "osm_type", "version", "timestamp",
]

NODE_FIELDS = ["id", "lon", "lat", "version", "timestamp"]

FACILITY_FIELDS = [
    "id", "name", "amenity", "healthcare", "emergency",
    "operator", "opening_hours", "website", "phone",
    "addr:city", "addr:street", "addr:housenumber",
    "osm_type", "version", "timestamp",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_for_geojson(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Remove unsupported nested OSM fields while retaining scalar attributes."""
    result = gdf.copy()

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


def select_fields(
    gdf: gpd.GeoDataFrame, fields: list[str]
) -> gpd.GeoDataFrame:
    available = [field for field in fields if field in gdf.columns]
    available.append(gdf.geometry.name)
    return clean_for_geojson(gdf[available])


def save_geojson(gdf: gpd.GeoDataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    select = clean_for_geojson(gdf)
    select.to_file(path, driver="GeoJSON", index=False)


def category_counts(series) -> dict:
    counts = series.dropna().astype(str).value_counts()
    return {str(key): int(value) for key, value in counts.items()}


def main() -> None:
    if not BOUNDARY_FILE.is_file():
        raise FileNotFoundError(BOUNDARY_FILE)

    if not PBF_FILE.is_file():
        raise FileNotFoundError(PBF_FILE)

    outputs = [
        NETWORK_DIR / "savar_roads_enriched.geojson",
        NETWORK_DIR / "savar_road_nodes_enriched.geojson",
        NETWORK_DIR / "savar_road_inventory_enriched.json",
        FACILITY_DIR / "savar_healthcare_facilities_enriched.geojson",
        FACILITY_DIR / "savar_essential_facilities_enriched.geojson",
        FACILITY_DIR / "savar_facility_inventory_enriched.json",
    ]

    existing = [str(path) for path in outputs if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing outputs:\n" +
            "\n".join(existing)
        )

    print("Reading Savar study boundary...")
    boundary = gpd.read_file(BOUNDARY_FILE).to_crs(SOURCE_CRS)
    polygon = make_valid(boundary.geometry.union_all())

    forward = Transformer.from_crs(
        SOURCE_CRS, METRIC_CRS, always_xy=True
    ).transform
    backward = Transformer.from_crs(
        METRIC_CRS, SOURCE_CRS, always_xy=True
    ).transform

    metric_polygon = transform(forward, polygon)
    buffered_polygon = transform(
        backward, metric_polygon.buffer(BUFFER_METRES)
    )

    print("Loading local Bangladesh PBF...")
    osm = OSM(
        str(PBF_FILE),
        bounding_box=list(buffered_polygon.bounds),
        keep_node_info=True,
    )

    print("Extracting drivable road network...")
    nodes, edges = osm.get_network(
        network_type="driving",
        nodes=True,
        extra_attributes=[
            "surface", "bridge", "tunnel", "layer",
            "junction", "service", "vehicle", "motorcar",
        ],
    )

    if nodes is None or edges is None or edges.empty:
        raise RuntimeError("PBF extraction returned no road network.")

    if nodes.crs is None:
        nodes = nodes.set_crs(SOURCE_CRS)
    if edges.crs is None:
        edges = edges.set_crs(SOURCE_CRS)

    print("Clipping roads to exact study boundary...")
    edges_metric = edges.to_crs(METRIC_CRS)
    clipped_edges = gpd.clip(edges_metric, metric_polygon)
    clipped_edges = clipped_edges[
        clipped_edges.geometry.notna()
        & ~clipped_edges.geometry.is_empty
    ].copy()

    if clipped_edges.empty:
        raise RuntimeError("No road edges intersect the study boundary.")

    road_length_km = float(
        clipped_edges.geometry.length.sum() / 1000
    )

    clipped_edges = clipped_edges.to_crs(SOURCE_CRS)

    print("Selecting network nodes inside boundary...")
    nodes = nodes.to_crs(SOURCE_CRS)
    clipped_nodes = nodes[
        nodes.geometry.notna()
        & nodes.geometry.intersects(polygon)
    ].copy()

    print("Extracting mapped facilities...")
    facilities = osm.get_data_by_custom_criteria(
        osm_keys_to_keep=["amenity", "healthcare", "emergency"],
        keep_nodes=True,
        keep_ways=True,
        keep_relations=True,
        keep_other_tags=False,
    )

    if facilities is None or facilities.empty:
        raise RuntimeError("No facility features returned by PBF.")

    if facilities.crs is None:
        facilities = facilities.set_crs(SOURCE_CRS)
    else:
        facilities = facilities.to_crs(SOURCE_CRS)

    facilities = facilities[
        facilities.geometry.notna()
        & ~facilities.geometry.is_empty
    ].copy()

    facilities = facilities[
        facilities.geometry.intersects(polygon)
    ].copy()

    amenity = facilities.get(
        "amenity", gpd.pd.Series(index=facilities.index, dtype="object")
    ).fillna("").astype(str)

    healthcare_tag = facilities.get(
        "healthcare",
        gpd.pd.Series(index=facilities.index, dtype="object"),
    ).fillna("").astype(str)

    emergency_tag = facilities.get(
        "emergency",
        gpd.pd.Series(index=facilities.index, dtype="object"),
    ).fillna("").astype(str)

    healthcare_mask = (
        healthcare_tag.ne("")
        | amenity.isin([
            "hospital", "clinic", "doctors",
            "dentist", "pharmacy",
        ])
    )

    essential_mask = (
        healthcare_mask
        | amenity.isin([
            "school", "fire_station", "police",
            "blood_bank",
        ])
        | emergency_tag.ne("")
    )

    healthcare = facilities[healthcare_mask].copy()
    essential = facilities[essential_mask].copy()

    print("Writing GeoJSON datasets...")
    save_geojson(
        clipped_edges,
        NETWORK_DIR / "savar_roads_enriched.geojson",
    )
    save_geojson(
        clipped_nodes,
        NETWORK_DIR / "savar_road_nodes_enriched.geojson",
    )
    save_geojson(
        healthcare,
        FACILITY_DIR / "savar_healthcare_facilities_enriched.geojson",
    )
    save_geojson(
        essential,
        FACILITY_DIR / "savar_essential_facilities_enriched.geojson",
    )

    road_classes = {}
    if "highway" in clipped_edges.columns:
        road_classes = category_counts(
            clipped_edges["highway"].explode()
        )

    road_inventory = {
        "study_id": "savar",
        "study_name": "Savar",
        "source": "OpenStreetMap regional PBF extract",
        "source_file": PBF_FILE.name,
        "source_file_sha256": sha256_file(PBF_FILE),
        "source_license": "ODbL 1.0",
        "source_attribution": "© OpenStreetMap contributors",
        "extraction_timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "network_type": "driving",
        "boundary_file": BOUNDARY_FILE.name,
        "boundary_crs": SOURCE_CRS,
        "metric_crs": METRIC_CRS,
        "acquisition_buffer_metres": BUFFER_METRES,
        "final_clip": "Exact project-defined study polygon",
        "road_segments": int(len(clipped_edges)),
        "road_nodes_inside_boundary": int(len(clipped_nodes)),
        "road_length_inside_boundary_km": round(
            road_length_km, 3
        ),
        "road_classes": road_classes,
        "limitations": [
            "OSM completeness varies by location and feature type.",
            "Mapped roads do not establish current passability.",
            "Road nodes are network vertices, not exclusively intersections.",
            "Driving network extraction does not represent all pedestrian paths.",
            "The study polygon is project-defined, not an official administrative boundary.",
        ],
    }

    facility_inventory = {
        "study_id": "savar",
        "source": "OpenStreetMap regional PBF extract",
        "source_file": PBF_FILE.name,
        "source_file_sha256": sha256_file(PBF_FILE),
        "source_license": "ODbL 1.0",
        "extraction_timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "boundary_file": BOUNDARY_FILE.name,
        "features_intersecting_boundary": int(len(facilities)),
        "healthcare_features": int(len(healthcare)),
        "essential_features": int(len(essential)),
        "amenity_counts_all": category_counts(
            facilities.get(
                "amenity",
                gpd.pd.Series(dtype="object"),
            )
        ),
        "healthcare_tag_counts": category_counts(
            facilities.get(
                "healthcare",
                gpd.pd.Series(dtype="object"),
            )
        ),
        "emergency_tag_counts": category_counts(
            facilities.get(
                "emergency",
                gpd.pd.Series(dtype="object"),
            )
        ),
        "limitations": [
            "These are mapped OSM features, not a verified official facility register.",
            "Healthcare classification uses OSM healthcare and amenity tags.",
            "Feature presence does not establish operational status or service capacity.",
        ],
    }

    (NETWORK_DIR / "savar_road_inventory_enriched.json").write_text(
        json.dumps(road_inventory, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (FACILITY_DIR / "savar_facility_inventory_enriched.json").write_text(
        json.dumps(facility_inventory, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n========== SAVAR EXTRACTION COMPLETE ==========")
    print("Road segments:", len(clipped_edges))
    print("Road nodes inside boundary:", len(clipped_nodes))
    print("Road length (km):", round(road_length_km, 3))
    print("Healthcare features:", len(healthcare))
    print("Essential features:", len(essential))
    print("Road classes:", road_classes)
    print("PBF SHA-256:", sha256_file(PBF_FILE))
    print("\nCreated:")
    for path in outputs:
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
