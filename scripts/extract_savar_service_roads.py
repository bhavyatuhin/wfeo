from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json

import geopandas as gpd
from pyrosm import OSM


ROOT = Path("..")
PBF = ROOT / "data/raw/osm_extracts/bangladesh-latest.osm.pbf"
BOUNDARY_FILE = ROOT / "data/boundaries/savar_study_area.geojson"
DRIVING_FILE = ROOT / "data/processed/transport_network/savar_roads.geojson"

OUTPUT_DIR = ROOT / "data/processed/transport_network"
OUTPUT_GEOJSON = OUTPUT_DIR / "savar_service_roads.geojson"
OUTPUT_JSON = OUTPUT_DIR / "savar_service_road_inventory.json"

SOURCE_CRS = "EPSG:4326"
METRIC_CRS = "EPSG:32646"


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    for path in (PBF, BOUNDARY_FILE, DRIVING_FILE):
        if not path.exists():
            raise FileNotFoundError(path)

    for path in (OUTPUT_GEOJSON, OUTPUT_JSON):
        if path.exists():
            raise FileExistsError(
                f"Refusing to overwrite existing file: {path}"
            )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    boundary = gpd.read_file(BOUNDARY_FILE).to_crs(METRIC_CRS)
    polygon = boundary.geometry.union_all()

    buffered_polygon = gpd.GeoSeries(
        [polygon.buffer(500)], crs=METRIC_CRS
    ).to_crs(SOURCE_CRS).iloc[0]

    study_polygon = gpd.GeoSeries(
        [polygon], crs=METRIC_CRS
    ).to_crs(SOURCE_CRS).iloc[0]

    print("Reading existing driving-network IDs...")
    driving = gpd.read_file(DRIVING_FILE)
    driving_ids = set(
        driving["id"].dropna().astype("int64").tolist()
    )

    print("Extracting highway=service ways from local PBF...")
    osm = OSM(
        str(PBF),
        bounding_box=list(buffered_polygon.bounds),
        keep_node_info=False,
    )

    service = osm.get_data_by_custom_criteria(
        custom_filter={"highway": ["service"]},
        keep_nodes=False,
        keep_ways=True,
        keep_relations=False,
        keep_other_tags=True,
    )

    if service is None or service.empty:
        raise RuntimeError("No service roads returned by Pyrosm.")

    service = service[
        service.geometry.notna()
        & ~service.geometry.is_empty
        & service.geometry.intersects(study_polygon)
    ].copy()

    if service.empty:
        raise RuntimeError(
            "No service roads intersect the exact study boundary."
        )

    service["id"] = service["id"].astype("int64")
    service["in_driving_network"] = service["id"].isin(driving_ids)

    print("Clipping service-road geometries...")
    service_metric = service.to_crs(METRIC_CRS)
    clipped = gpd.clip(service_metric, polygon)

    clipped = clipped[
        clipped.geometry.notna()
        & ~clipped.geometry.is_empty
    ].copy()

    if clipped.empty:
        raise RuntimeError("Clipping produced no service-road geometry.")

    length_km = float(clipped.geometry.length.sum() / 1000)
    clipped = clipped.to_crs(SOURCE_CRS)

    # Keep all source attributes and add a clear study-area measurement.
    clipped["clipped_length_m"] = (
        clipped.to_crs(METRIC_CRS).geometry.length
    )

    subtype_counts = (
        clipped["service"].fillna("untagged").astype(str)
        .value_counts().to_dict()
        if "service" in clipped.columns else {"untagged": len(clipped)}
    )

    overlap_count = int(clipped["in_driving_network"].sum())

    clipped.to_file(OUTPUT_GEOJSON, driver="GeoJSON")

    inventory = {
        "dataset": "Savar service-road inventory",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "study_area": "Savar project-defined study area",
        "source": "OpenStreetMap regional PBF extract",
        "source_file": str(PBF),
        "source_file_sha256": sha256_file(PBF),
        "source_license": "Open Database License (ODbL)",
        "attribution": "© OpenStreetMap contributors",
        "extraction_filter": {"highway": ["service"]},
        "acquisition_buffer_m": 500,
        "clipping_crs": METRIC_CRS,
        "output_crs": SOURCE_CRS,
        "feature_count": len(clipped),
        "unique_osm_way_ids": int(clipped["id"].nunique()),
        "total_clipped_length_km": round(length_km, 3),
        "service_subtype_feature_counts": subtype_counts,
        "features_also_in_driving_network": overlap_count,
        "features_not_in_driving_network": len(clipped) - overlap_count,
        "osm_way_ids": sorted(
            clipped["id"].dropna().astype("int64").unique().tolist()
        ),
        "geometry_type_counts": {
            str(k): int(v)
            for k, v in clipped.geom_type.value_counts().items()
        },
        "caveats": [
            "Mapped OpenStreetMap features, not an official road register.",
            "Service-road tags may be incomplete or absent.",
            "Geometry is clipped to the project-defined study boundary.",
            "Presence does not establish road condition or passability.",
            "This is a separate supplementary layer, not merged into the driving network."
        ]
    }

    OUTPUT_JSON.write_text(
        json.dumps(inventory, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nSERVICE-ROAD EXTRACTION COMPLETE")
    print("Features:", len(clipped))
    print("Unique OSM ways:", clipped["id"].nunique())
    print("Clipped length (km):", round(length_km, 3))
    print("Subtype counts:", subtype_counts)
    print("Also in driving network:", overlap_count)
    print("GeoJSON:", OUTPUT_GEOJSON)
    print("Inventory:", OUTPUT_JSON)


if __name__ == "__main__":
    main()
