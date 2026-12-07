
from pathlib import Path
import hashlib
import json
from datetime import datetime, timezone

import geopandas as gpd
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
TARGET_CRS = "EPSG:32643"
OUTPUT_DIR = (
    ROOT
    / "data/processed/bhayli/engineering/"
    / "field_investigation_register_v1"
)

ROADS_FILE = (
    ROOT / "data/processed/bhayli/transport_network/"
    / "bhayli_roads.geojson"
)

HEALTHCARE_FILE = (
    ROOT / "data/processed/bhayli/essential_facilities/"
    / "bhayli_healthcare_facilities.geojson"
)

ZONE_FILES = {
    "CORE_10HA_ALL_4_SCENARIOS": (
        ROOT / "data/processed/bhayli/engineering/"
        "robust_road_investigation_zones_v1/"
        "core_10ha_all4_road_overlaps.geojson"
    ),
    "PERSISTENT_10HA_3_OF_4_SCENARIOS": (
        ROOT / "data/processed/bhayli/engineering/"
        "robust_road_investigation_zones_v1/"
        "persistent_10ha_3of4_road_overlaps.geojson"
    ),
    "LARGE_100HA_3_OF_4_SCENARIOS": (
        ROOT / "data/processed/bhayli/engineering/"
        "robust_road_investigation_zones_v1/"
        "large_100ha_3of4_road_overlaps.geojson"
    ),
}

CLASS_PRIORITY = {
    "LARGE_100HA_3_OF_4_SCENARIOS": 1,
    "CORE_10HA_ALL_4_SCENARIOS": 2,
    "PERSISTENT_10HA_3_OF_4_SCENARIOS": 3,
}

GEOMETRY_MATCH_TOLERANCE_M = 1.0


def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def require_file(path):
    if not path.exists():
        raise FileNotFoundError(f"Required input missing: {path}")


def safe_value(value):
    if pd.isna(value):
        return None
    return str(value)


def main():
    print("\nBhayli Field Investigation Register")
    print("=" * 55)

    # Protect existing project outputs.
    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"\nOutput already exists:\n{OUTPUT_DIR}\n"
            "Nothing was overwritten. Choose a new versioned "
            "output directory before running again."
        )

    all_inputs = [
        ROADS_FILE,
        HEALTHCARE_FILE,
        *ZONE_FILES.values(),
    ]

    for path in all_inputs:
        require_file(path)

    print("\nReading source datasets...")

    roads_source = gpd.read_file(ROADS_FILE)
    healthcare_source = gpd.read_file(HEALTHCARE_FILE)

    if roads_source.crs is None:
        raise ValueError("Road dataset has no CRS.")

    if healthcare_source.crs is None:
        raise ValueError("Healthcare dataset has no CRS.")

    required_road_fields = {"id", "osm_type", "geometry"}
    missing_fields = required_road_fields - set(roads_source.columns)

    if missing_fields:
        raise ValueError(
            f"Road dataset missing required fields: {missing_fields}"
        )

    if "name" not in healthcare_source.columns:
        raise ValueError(
            "Healthcare dataset has no 'name' field."
        )

    roads = roads_source.to_crs(TARGET_CRS).reset_index(drop=True)
    healthcare = (
        healthcare_source
        .to_crs(TARGET_CRS)
        .reset_index(drop=True)
    )

    if roads.empty:
        raise ValueError("Road dataset is empty.")

    if healthcare.empty:
        raise ValueError("Healthcare dataset is empty.")

    print(f"Road features: {len(roads)}")
    print(f"Healthcare facilities: {len(healthcare)}")

    point_records = []
    line_records = []

    print("\nProcessing investigation zones...")

    for zone_class, zone_path in ZONE_FILES.items():
        overlaps = gpd.read_file(zone_path)

        if overlaps.crs is None:
            raise ValueError(
                f"Zone dataset has no CRS: {zone_path}"
            )

        required_zone_fields = {
            "component_id",
            "road_feature_index",
            "overlap_length_m",
            "geometry",
        }

        missing = required_zone_fields - set(overlaps.columns)

        if missing:
            raise ValueError(
                f"{zone_path.name} missing fields: {missing}"
            )

        overlaps = overlaps.to_crs(TARGET_CRS)

        print(
            f"  {zone_class}: {len(overlaps)} overlap records"
        )

        for source_position, overlap in overlaps.iterrows():
            raw_index = overlap["road_feature_index"]

            if pd.isna(raw_index):
                raise ValueError(
                    f"Missing road index in {zone_path.name}"
                )

            road_index = int(raw_index)

            if road_index < 0 or road_index >= len(roads):
                raise IndexError(
                    f"Road index {road_index} is outside the "
                    f"road dataset in {zone_path.name}"
                )

            road = roads.iloc[road_index]
            overlap_geometry = overlap.geometry
            road_geometry = road.geometry

            if (
                overlap_geometry is None
                or overlap_geometry.is_empty
                or road_geometry is None
                or road_geometry.is_empty
            ):
                raise ValueError(
                    f"Empty geometry at road index {road_index}"
                )

            # Verify that the positional index still identifies
            # the road from which this overlap was generated.
            geometry_distance = road_geometry.distance(
                overlap_geometry
            )

            if geometry_distance > GEOMETRY_MATCH_TOLERANCE_M:
                raise ValueError(
                    "\nRoad-index geometry verification failed.\n"
                    f"File: {zone_path.name}\n"
                    f"Road index: {road_index}\n"
                    f"Distance: {geometry_distance:.3f} m\n"
                    "The register was not generated because the "
                    "source-road association is uncertain."
                )

            # A representative point is for field navigation only.
            representative_point = (
                overlap_geometry.representative_point()
            )

            # Find nearest mapped healthcare facility by
            # straight-line distance in projected metres.
            distances = healthcare.geometry.distance(
                representative_point
            )

            nearest_position = int(distances.idxmin())
            nearest_facility = healthcare.loc[nearest_position]
            nearest_distance = float(distances.loc[nearest_position])

            road_id = safe_value(road.get("id"))
            osm_type = safe_value(road.get("osm_type"))

            if road_id is None:
                stable_road_id = f"ROW_{road_index}"
            else:
                stable_road_id = (
                    f"{osm_type or 'OSM'}:{road_id}"
                )

            component_id = safe_value(overlap["component_id"])

            site_id = (
                f"BHY-{zone_class}-"
                f"C{component_id}-R{road_index}"
            )

            # Convert representative point to WGS84.
            point_wgs84 = gpd.GeoSeries(
                [representative_point],
                crs=TARGET_CRS,
            ).to_crs("EPSG:4326").iloc[0]

            record = {
                "site_id": site_id,
                "zone_class": zone_class,
                "priority_order": CLASS_PRIORITY[zone_class],
                "component_id": component_id,
                "road_feature_index": road_index,
                "osm_road_id": stable_road_id,
                "road_name": safe_value(road.get("name")),
                "road_class": safe_value(road.get("highway")),
                "road_surface": safe_value(road.get("surface")),
                "road_bridge": safe_value(road.get("bridge")),
                "road_length_overlap_m": float(
                    overlap["overlap_length_m"]
                ),
                "longitude": float(point_wgs84.x),
                "latitude": float(point_wgs84.y),
                "nearest_healthcare_name": safe_value(
                    nearest_facility.get("name")
                ),
                "nearest_healthcare_osm_id": (
                    f"{safe_value(nearest_facility.get('osm_type'))}:"
                    f"{safe_value(nearest_facility.get('id'))}"
                ),
                "nearest_healthcare_category": safe_value(
                    nearest_facility.get("facility_category")
                ),
                "nearest_healthcare_distance_m": nearest_distance,
                "healthcare_distance_method": (
                    "Straight-line distance from representative "
                    "point to mapped healthcare point"
                ),
                "field_status": "NOT_VISITED",
                "observed_drain": "NOT_ASSESSED",
                "observed_culvert": "NOT_ASSESSED",
                "observed_waterway": "NOT_ASSESSED",
                "observed_blockage": "NOT_ASSESSED",
                "observed_waterlogging": "NOT_ASSESSED",
                "road_embankment_condition": "NOT_ASSESSED",
                "outfall_condition": "NOT_ASSESSED",
                "survey_required": (
                    "Drain and road cross-sections; invert and "
                    "road levels; crossing dimensions; outfall "
                    "and downstream water level"
                ),
                "interpretation": (
                    "Terrain-derived road/corridor overlap for "
                    "field investigation only; not a confirmed "
                    "drainage crossing or flood location."
                ),
            }

            point_records.append({
                **record,
                "geometry": representative_point,
            })

            line_records.append({
                "site_id": site_id,
                "zone_class": zone_class,
                "component_id": component_id,
                "road_feature_index": road_index,
                "osm_road_id": stable_road_id,
                "road_name": safe_value(road.get("name")),
                "road_class": safe_value(road.get("highway")),
                "overlap_length_m": float(
                    overlap["overlap_length_m"]
                ),
                "geometry": overlap_geometry,
            })

    if not point_records:
        raise RuntimeError("No investigation records were generated.")

    points = gpd.GeoDataFrame(
        point_records,
        geometry="geometry",
        crs=TARGET_CRS,
    )

    lines = gpd.GeoDataFrame(
        line_records,
        geometry="geometry",
        crs=TARGET_CRS,
    )

    # Stable ordering for review.
    points = points.sort_values(
        ["priority_order", "zone_class", "component_id",
         "road_feature_index"]
    ).reset_index(drop=True)

    lines = lines.sort_values(
        ["zone_class", "component_id", "road_feature_index"]
    ).reset_index(drop=True)

    # Add a sequential register number without changing source IDs.
    points.insert(
        0,
        "register_number",
        range(1, len(points) + 1),
    )

    lines.insert(
        0,
        "register_number",
        range(1, len(lines) + 1),
    )

    # CSV is convenient for fieldwork and spreadsheet review.
    csv_path = OUTPUT_DIR / "bhayli_field_investigation_register.csv"

    # GeoJSON coordinates are exported in WGS84.
    points_wgs84 = points.to_crs("EPSG:4326")
    lines_wgs84 = lines.to_crs("EPSG:4326")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=False)

    points_wgs84.drop(columns="geometry").to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
    )

    points_wgs84.to_file(
        OUTPUT_DIR / "investigation_site_points.geojson",
        driver="GeoJSON",
    )

    lines_wgs84.to_file(
        OUTPUT_DIR / "investigation_road_overlap_segments.geojson",
        driver="GeoJSON",
    )

    # Summary by evidence class.
    class_summary = {}

    for zone_class in ZONE_FILES:
        subset = points[points["zone_class"] == zone_class]

        class_summary[zone_class] = {
            "records": int(len(subset)),
            "unique_components": int(
                subset["component_id"].nunique()
            ),
            "total_overlap_length_m": round(
                float(subset["road_length_overlap_m"].sum()),
                2,
            ),
        }

    # Exact input hashes support reproducibility.
    input_hashes = {
        str(path.relative_to(ROOT)): sha256_file(path)
        for path in all_inputs
    }

    summary = {
        "project": "WFEO 2027 Challenge 4",
        "study_area": "Bhayli, Vadodara, India",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "register_version": "v1",
        "target_processing_crs": TARGET_CRS,
        "export_crs": "EPSG:4326",
        "total_register_records": int(len(points)),
        "unique_source_road_indices": int(
            points["road_feature_index"].nunique()
        ),
        "unique_osm_road_ids": int(
            points["osm_road_id"].nunique()
        ),
        "nearest_healthcare_method": (
            "Straight-line distance in EPSG:32643 from "
            "representative point to mapped healthcare point"
        ),
        "zone_class_summary": class_summary,
        "road_index_geometry_verification": (
            f"Every overlap was checked against its indexed road; "
            f"maximum allowed separation was "
            f"{GEOMETRY_MATCH_TOLERANCE_M} m."
        ),
        "input_sha256": input_hashes,
        "limitations": [
            "Corridors are terrain-derived screening features.",
            "Road overlap does not confirm a stream crossing.",
            "No actual culvert or drain has been verified.",
            "No observed flood extent or water depth is represented.",
            "Nearest healthcare distance is straight-line, not "
            "road-network travel distance.",
            "OSM road and healthcare mapping may be incomplete.",
            "Representative coordinates are navigation aids, "
            "not surveyed structure coordinates.",
            "Field survey and qualified engineering review are "
            "required before hydraulic design."
        ],
    }

    with open(
        OUTPUT_DIR / "register_summary.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(summary, file, indent=2, ensure_ascii=False)

    print("\nREGISTER CREATED")
    print("=" * 55)
    print(f"Total records: {len(points)}")
    print(f"Unique road indices: {points['road_feature_index'].nunique()}")
    print(f"Unique OSM road IDs: {points['osm_road_id'].nunique()}")

    for zone_class, details in class_summary.items():
        print(
            f"\n{zone_class}\n"
            f"  Records: {details['records']}\n"
            f"  Components: {details['unique_components']}\n"
            f"  Overlap length: "
            f"{details['total_overlap_length_m']:.2f} m"
        )

    print(f"\nOutput directory:\n{OUTPUT_DIR}")
    print("\nCreated files:")
    print("  bhayli_field_investigation_register.csv")
    print("  investigation_site_points.geojson")
    print("  investigation_road_overlap_segments.geojson")
    print("  register_summary.json")

    print(
        "\nIMPORTANT: These are field-investigation candidates, "
        "not confirmed drainage structures or flood hotspots."
    )


if __name__ == "__main__":
    main()
