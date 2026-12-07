
from pathlib import Path
from datetime import datetime, timezone
import json

import geopandas as gpd
from pyproj import CRS
from shapely.ops import unary_union


# Resolve paths relative to the project, not the terminal's working directory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED = PROJECT_ROOT / "data" / "processed"

STUDIES = {
    "savar": {
        "crs": "EPSG:32646",
    },
    "bhayli": {
        "crs": "EPSG:32643",
    },
}

THRESHOLDS = [10, 100]
WATERWAY_BUFFER_M = 30


def find_study_file(study, filename, preferred_folder=None):
    """
    Prefer a file inside the study folder.
    If it is stored in a shared folder, search the full processed directory.
    """
    study_folder = PROCESSED / study

    if preferred_folder:
        preferred = preferred_folder / filename
        if preferred.exists():
            return preferred

    local_matches = list(study_folder.rglob(filename))

    if len(local_matches) == 1:
        return local_matches[0]

    if len(local_matches) > 1:
        raise FileNotFoundError(
            f"Multiple {filename} files found inside {study}:\n"
            + "\n".join(str(p) for p in local_matches)
        )

    all_matches = list(PROCESSED.rglob(filename))

    if len(all_matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly one {filename} for {study}; "
            f"found {len(all_matches)}:\n"
            + "\n".join(str(p) for p in all_matches)
        )

    return all_matches[0]


def find_inputs(study):
    roads = find_study_file(
        study,
        f"{study}_roads.geojson",
        PROCESSED / "transport_network",
    )

    waterways = find_study_file(
        study,
        "waterways.geojson",
    )

    healthcare = find_study_file(
        study,
        f"{study}_healthcare_facilities.geojson",
    )

    corridor_dir = (
        PROCESSED / study / "hydrology_robustness"
    )

    corridors = {}

    for threshold in THRESHOLDS:
        for category in ("stable", "sensitive"):
            key = f"{category}_{threshold}ha"
            corridors[key] = (
                corridor_dir / f"{key}.geojson"
            )

    paths = {
        "roads": roads,
        "waterways": waterways,
        "healthcare": healthcare,
        **corridors,
    }

    for label, path in paths.items():
        if not path.exists():
            raise FileNotFoundError(
                f"Missing {label} input for {study}: {path}"
            )

    return paths


def read_vector(path, allow_empty=False):
    frame = gpd.read_file(path)

    frame = frame[
        frame.geometry.notna()
        & ~frame.geometry.is_empty
    ].copy()

    if frame.empty and not allow_empty:
        raise ValueError(
            f"No usable geometries found in: {path}"
        )

    return frame


def validate_analysis_crs(crs_value):
    crs = CRS.from_user_input(crs_value)

    if not crs.is_projected:
        raise ValueError(
            f"Analysis CRS must be projected: {crs}"
        )

    if len(crs.axis_info) < 2:
        raise ValueError(
            f"Cannot verify coordinate units for: {crs}"
        )

    for axis in crs.axis_info[:2]:
        factor = axis.unit_conversion_factor

        if factor is None or abs(factor - 1.0) > 1e-9:
            raise ValueError(
                f"Analysis CRS must use metres. "
                f"Found {axis.unit_name!r} in {crs}"
            )

    return crs


def safe_union(frame):
    if frame is None or frame.empty:
        return None

    geometries = [
        geom
        for geom in frame.geometry
        if geom is not None and not geom.is_empty
    ]

    if not geometries:
        return None

    return unary_union(geometries)


def make_output_frame(records, geometries, crs):
    if not records:
        return gpd.GeoDataFrame(
            {"source_row": []},
            geometry=gpd.GeoSeries([], crs=crs),
            crs=crs,
        )

    return gpd.GeoDataFrame(
        records,
        geometry=geometries,
        crs=crs,
    )


def write_geojson(frame, path):
    """
    Write GeoJSON in WGS84.
    Empty outputs are written as valid empty FeatureCollections.
    """
    if frame.empty:
        path.write_text(
            json.dumps({
                "type": "FeatureCollection",
                "features": [],
            }),
            encoding="utf-8",
        )
        return

    output = frame.to_crs("EPSG:4326")
    output.to_file(path, driver="GeoJSON", index=False)


def corridor_road_intersections(roads, corridor):
    records = []
    geometries = []

    if corridor is None or corridor.is_empty:
        return records, geometries

    for position, (_, road) in enumerate(roads.iterrows()):
        road_geometry = road.geometry

        if not road_geometry.intersects(corridor):
            continue

        clipped = road_geometry.intersection(corridor)

        if clipped.is_empty or clipped.length <= 0:
            continue

        record = road.drop(labels=["geometry"]).to_dict()
        record["source_row"] = int(position)
        record["intersect_length_m"] = float(clipped.length)

        records.append(record)
        geometries.append(clipped)

    return records, geometries


def waterway_road_intersections(roads, waterways):
    water_union = safe_union(waterways)

    direct_records = []
    direct_geometries = []
    nearby_records = []
    nearby_geometries = []

    if water_union is None:
        return {
            "water_union": None,
            "direct_records": direct_records,
            "direct_geometries": direct_geometries,
            "nearby_records": nearby_records,
            "nearby_geometries": nearby_geometries,
        }

    water_buffer = water_union.buffer(WATERWAY_BUFFER_M)

    for position, (_, road) in enumerate(roads.iterrows()):
        geom = road.geometry

        if geom.intersects(water_union):
            intersection = geom.intersection(water_union)

            if not intersection.is_empty:
                record = road.drop(labels=["geometry"]).to_dict()
                record["source_row"] = int(position)
                record["intersection_length_m"] = float(
                    intersection.length
                )

                direct_records.append(record)
                direct_geometries.append(intersection)

        if geom.intersects(water_buffer):
            nearby = geom.intersection(water_buffer)

            if nearby.is_empty or nearby.length <= 0:
                continue

            record = road.drop(labels=["geometry"]).to_dict()
            record["source_row"] = int(position)
            record["road_length_within_30m_m"] = float(
                nearby.length
            )
            record["distance_to_waterway_m"] = float(
                geom.distance(water_union)
            )

            nearby_records.append(record)
            nearby_geometries.append(nearby)

    return {
        "water_union": water_union,
        "direct_records": direct_records,
        "direct_geometries": direct_geometries,
        "nearby_records": nearby_records,
        "nearby_geometries": nearby_geometries,
    }


def calculate_healthcare_distances(
    facilities,
    corridor_geometries,
    water_union,
):
    result = facilities.copy()

    for name, corridor in corridor_geometries.items():
        field = f"nearest_{name}_corridor_m"

        if corridor is None or corridor.is_empty:
            result[field] = None
        else:
            result[field] = result.geometry.distance(corridor)

    if water_union is None:
        result["nearest_mapped_waterway_m"] = None
    else:
        result["nearest_mapped_waterway_m"] = (
            result.geometry.distance(water_union)
        )

    return result


def distance_statistics(series):
    values = series.dropna()

    if len(values) == 0:
        return {
            "facilities_with_distance": 0,
            "minimum_distance_m": None,
            "median_distance_m": None,
            "maximum_distance_m": None,
        }

    return {
        "facilities_with_distance": int(len(values)),
        "minimum_distance_m": float(values.min()),
        "median_distance_m": float(values.median()),
        "maximum_distance_m": float(values.max()),
    }


def expected_outputs(output_dir):
    paths = [
        output_dir / "transport_evidence_summary.json",
        output_dir / "roads_mapped_waterway_intersections.geojson",
        output_dir / "roads_within_30m_mapped_waterways.geojson",
        output_dir / "healthcare_proximity.geojson",
    ]

    for threshold in THRESHOLDS:
        paths.extend([
            output_dir / f"roads_stable_{threshold}ha.geojson",
            output_dir / f"roads_sensitive_{threshold}ha.geojson",
        ])

    return paths


def process_study(study, paths):
    print("\n" + "=" * 72)
    print(f"TRANSPORT EVIDENCE: {study.upper()}")
    print("=" * 72)

    analysis_crs = validate_analysis_crs(
        STUDIES[study]["crs"]
    )

    # Load existing source layers.
    roads = read_vector(paths["roads"])
    waterways = read_vector(
        paths["waterways"],
        allow_empty=True,
    )
    facilities = read_vector(paths["healthcare"])

    # Reproject all source layers into the correct local UTM zone.
    roads = roads.to_crs(analysis_crs).reset_index(drop=True)
    waterways = waterways.to_crs(analysis_crs)
    facilities = facilities.to_crs(analysis_crs)

    if not roads.geom_type.isin(
        ["LineString", "MultiLineString"]
    ).all():
        raise ValueError(
            f"{study}: unexpected road geometry type"
        )

    if not waterways.empty and not waterways.geom_type.isin(
        ["LineString", "MultiLineString"]
    ).all():
        raise ValueError(
            f"{study}: unexpected waterway geometry type"
        )

    output_dir = (
        PROCESSED
        / study
        / "hydrology_robustness"
        / "transport_evidence"
    )

    existing = [
        str(path)
        for path in expected_outputs(output_dir)
        if path.exists()
    ]

    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing analysis outputs:\n"
            + "\n".join(existing)
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "study_id": study,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "analysis_crs": analysis_crs.to_string(),
        "source_files": {
            label: str(path.relative_to(PROJECT_ROOT))
            for label, path in paths.items()
        },
        "input_counts": {
            "road_features": int(len(roads)),
            "mapped_waterway_features": int(len(waterways)),
            "healthcare_facilities": int(len(facilities)),
        },
        "corridor_road_intersections": {},
        "mapped_waterway_road_relationships": {},
        "healthcare_proximity": {},
        "limitations": [
            "Terrain-derived corridors are not observed flood extents.",
            "OSM waterways are incomplete and are not a complete drainage inventory.",
            "Road lengths inside corridors are geometric intersections "
            "with terrain-derived corridor polygons.",
            "Road proximity to mapped waterways is not proof of flood exposure.",
            "The 30 m waterway buffer is an analytical proximity threshold, "
            "not a validated flood-risk distance.",
            "Healthcare distances are straight-line geometry distances, "
            "not road-network travel distances or proof of accessibility.",
            "No flood depth, rainfall, traffic, culvert capacity, "
            "or hydraulic modelling is included.",
        ],
    }

    # ---------------------------------------------------------
    # 1. Road intersections with stable and sensitive corridors
    # ---------------------------------------------------------

    corridor_geometries = {}

    for threshold in THRESHOLDS:
        for category in ("stable", "sensitive"):
            key = f"{category}_{threshold}ha"
            corridor_path = paths[key]

            corridor_frame = read_vector(
                corridor_path,
                allow_empty=True,
            )

            # These corridor layers were generated in each study's
            # UTM CRS. If an empty file has no CRS metadata, its
            # known source CRS is assigned explicitly.
            if corridor_frame.crs is None:
                if not corridor_frame.empty:
                    raise ValueError(
                        f"Missing CRS in non-empty corridor: "
                        f"{corridor_path}"
                    )
                corridor_frame = corridor_frame.set_crs(
                    analysis_crs
                )

            corridor_frame = corridor_frame.to_crs(analysis_crs)
            corridor = safe_union(corridor_frame)
            corridor_geometries[key] = corridor

            records, geometries = corridor_road_intersections(
                roads,
                corridor,
            )

            output_frame = make_output_frame(
                records,
                geometries,
                analysis_crs,
            )

            write_geojson(
                output_frame,
                output_dir / f"roads_{key}.geojson",
            )

            actual_length = sum(
                geometry.length for geometry in geometries
            )

            full_feature_length = sum(
                roads.iloc[record["source_row"]].geometry.length
                for record in records
            )

            report["corridor_road_intersections"][key] = {
                "corridor_geometry_available": (
                    corridor is not None
                    and not corridor.is_empty
                ),
                "intersecting_road_features": int(len(records)),
                "actual_road_length_inside_corridors_km": float(
                    actual_length / 1000
                ),
                "full_length_of_intersecting_features_km": float(
                    full_feature_length / 1000
                ),
            }

            print(
                f"{key}: {len(records)} road features; "
                f"{actual_length / 1000:.4f} km inside corridors"
            )

    # ---------------------------------------------------------
    # 2. Road relationships with mapped waterways
    # ---------------------------------------------------------

    water_results = waterway_road_intersections(
        roads,
        waterways,
    )

    direct_frame = make_output_frame(
        water_results["direct_records"],
        water_results["direct_geometries"],
        analysis_crs,
    )

    nearby_frame = make_output_frame(
        water_results["nearby_records"],
        water_results["nearby_geometries"],
        analysis_crs,
    )

    write_geojson(
        direct_frame,
        output_dir / "roads_mapped_waterway_intersections.geojson",
    )

    write_geojson(
        nearby_frame,
        output_dir / "roads_within_30m_mapped_waterways.geojson",
    )

    direct_length = sum(
        geom.length for geom in direct_frame.geometry
    ) if not direct_frame.empty else 0.0

    nearby_length = sum(
        geom.length for geom in nearby_frame.geometry
    ) if not nearby_frame.empty else 0.0

    report["mapped_waterway_road_relationships"] = {
        "mapped_waterway_features": int(len(waterways)),
        "road_features_directly_intersecting_waterways": int(
            len(water_results["direct_records"])
        ),
        "direct_intersection_geometry_length_km": float(
            direct_length / 1000
        ),
        "road_features_within_30m_of_waterways": int(
            len(water_results["nearby_records"])
        ),
        "road_geometry_length_within_30m_of_waterways_km": float(
            nearby_length / 1000
        ),
        "proximity_buffer_m": WATERWAY_BUFFER_M,
    }

    print(
        "Road features intersecting mapped waterways:",
        len(water_results["direct_records"]),
    )
    print(
        f"Road length within 30 m of mapped waterways: "
        f"{nearby_length / 1000:.4f} km"
    )

    # ---------------------------------------------------------
    # 3. Healthcare proximity to corridors and mapped waterways
    # ---------------------------------------------------------

    health_output = calculate_healthcare_distances(
        facilities,
        corridor_geometries,
        water_results["water_union"],
    )

    write_geojson(
        health_output,
        output_dir / "healthcare_proximity.geojson",
    )

    distance_fields = [
        "nearest_stable_10ha_corridor_m",
        "nearest_sensitive_10ha_corridor_m",
        "nearest_stable_100ha_corridor_m",
        "nearest_sensitive_100ha_corridor_m",
        "nearest_mapped_waterway_m",
    ]

    for field in distance_fields:
        report["healthcare_proximity"][field] = (
            distance_statistics(health_output[field])
        )

    # ---------------------------------------------------------
    # 4. Save the study summary
    # ---------------------------------------------------------

    summary_path = (
        output_dir / "transport_evidence_summary.json"
    )

    summary_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nHealthcare proximity:")
    for field, stats in report["healthcare_proximity"].items():
        print(
            f"{field}: median = "
            f"{stats['median_distance_m']} m"
        )

    print("\nSaved outputs to:")
    print(output_dir)


def main():
    print("=" * 72)
    print("TRANSPORT EVIDENCE AUDIT")
    print("=" * 72)

    # Preflight all inputs before processing either study.
    all_inputs = {}

    for study in STUDIES:
        print(f"\nPreflight: {study.upper()}")

        paths = find_inputs(study)
        all_inputs[study] = paths

        for label, path in paths.items():
            print(f"{label}: {path.relative_to(PROJECT_ROOT)}")

        output_dir = (
            PROCESSED
            / study
            / "hydrology_robustness"
            / "transport_evidence"
        )

        existing = [
            str(path)
            for path in expected_outputs(output_dir)
            if path.exists()
        ]

        if existing:
            raise FileExistsError(
                f"Existing outputs for {study}; refusing to overwrite:\n"
                + "\n".join(existing)
            )

    # Validate all source layers before beginning the output phase.
    for study, paths in all_inputs.items():
        print(f"\nValidating inputs: {study.upper()}")

        roads = read_vector(paths["roads"])
        waterways = read_vector(
            paths["waterways"],
            allow_empty=True,
        )
        facilities = read_vector(paths["healthcare"])

        crs = validate_analysis_crs(
            STUDIES[study]["crs"]
        )

        print("Road features:", len(roads))
        print("Mapped waterways:", len(waterways))
        print("Healthcare facilities:", len(facilities))
        print("Analysis CRS:", crs.to_string())

    # Process both study areas.
    for study, paths in all_inputs.items():
        process_study(study, paths)

    print("\n" + "=" * 72)
    print("TRANSPORT EVIDENCE AUDIT COMPLETED")
    print("=" * 72)


if __name__ == "__main__":
    main()
