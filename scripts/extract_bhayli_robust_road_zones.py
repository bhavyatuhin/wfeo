
from pathlib import Path
import json

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import shapes
from scipy import ndimage
from shapely.geometry import shape


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

BASE = (
    DATA / "processed" / "bhayli" / "engineering"
    / "conditioning_sensitivity_15km_v1"
)

ROADS_FILE = (
    DATA / "processed" / "bhayli" / "transport_network"
    / "bhayli_roads.geojson"
)

OUTPUT_DIR = (
    DATA / "processed" / "bhayli" / "engineering"
    / "robust_road_investigation_zones_v1"
)

SCENARIOS = [
    "fill_0_5m",
    "fill_1_0m",
    "fill_2_0m",
    "fill_unlimited",
]

CLASSES = [
    ("core_10ha_all4", 10, 4),
    ("persistent_10ha_3of4", 10, 3),
    ("large_100ha_3of4", 100, 3),
]


def main():

    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing output: {OUTPUT_DIR}"
        )

    if not ROADS_FILE.exists():
        raise FileNotFoundError(ROADS_FILE)

    frequency_paths = {
        10: BASE / "scenario_frequency_ge_10ha.tif",
        100: BASE / "scenario_frequency_ge_100ha.tif",
    }

    for path in frequency_paths.values():
        if not path.exists():
            raise FileNotFoundError(path)

    roads = gpd.read_file(ROADS_FILE)

    if roads.empty or roads.crs is None:
        raise ValueError("Road network is empty or has no CRS.")

    OUTPUT_DIR.mkdir(parents=True)

    report = {
        "study_id": "bhayli",
        "method": (
            "8-connected components of terrain accumulation "
            "robustness masks, intersected with mapped OSM roads."
        ),
        "classes": {},
        "limitations": [
            "These are terrain-derived investigation zones, not verified channels.",
            "Road overlap does not establish a culvert or hydraulic bottleneck.",
            "A polygon can contain multiple raster flow paths.",
            "The 30 m DEM cannot resolve roadside drains or small culverts.",
            "No observed flood discharge or flood extent is represented.",
            "Field inspection and detailed survey are required.",
        ],
    }

    for class_name, threshold_ha, minimum_scenarios in CLASSES:

        raster_path = frequency_paths[threshold_ha]

        with rasterio.open(raster_path) as src:

            frequency = src.read(1)
            transform = src.transform
            crs = src.crs
            profile = src.profile.copy()

            if src.nodata is not None:
                valid = frequency != src.nodata
            else:
                valid = frequency != 255

            selected = (
                valid
                & (frequency >= minimum_scenarios)
            )

        roads_local = roads.to_crs(crs)

        # Label adjacent selected cells as one connected component.
        structure = np.ones((3, 3), dtype=np.uint8)

        labels, component_count = ndimage.label(
            selected,
            structure=structure,
        )

        polygon_records = []
        road_records = []

        for component_id in range(1, component_count + 1):

            component_mask = labels == component_id
            cell_count = int(component_mask.sum())

            if cell_count == 0:
                continue

            component_shapes = []

            for geom, value in shapes(
                labels.astype(np.int32),
                mask=component_mask,
                transform=transform,
                connectivity=8,
            ):
                if int(value) == component_id:
                    component_shapes.append(shape(geom))

            if not component_shapes:
                continue

            polygon = gpd.GeoSeries(
                component_shapes,
                crs=crs,
            ).union_all()

            maximum_frequency = int(
                frequency[component_mask].max()
            )

            polygon_records.append({
                "component_id": component_id,
                "cells_30m": cell_count,
                "area_ha": cell_count * 0.09,
                "max_scenario_frequency": maximum_frequency,
                "threshold_ha": threshold_ha,
                "minimum_scenarios": minimum_scenarios,
                "geometry": polygon,
            })

            # Find mapped road features intersecting this corridor.
            candidate_indices = roads_local.sindex.query(
                polygon,
                predicate="intersects",
            )

            for road_index in candidate_indices:

                road = roads_local.iloc[int(road_index)]
                intersection = road.geometry.intersection(polygon)

                if intersection.is_empty:
                    continue

                # Keep only positive-length road portions.
                if intersection.length <= 0:
                    continue

                road_records.append({
                    "component_id": component_id,
                    "road_feature_index": int(road_index),
                    "road_name": (
                        str(road["name"])
                        if "name" in roads_local.columns
                        and road.get("name") is not None
                        else None
                    ),
                    "road_class": (
                        str(road["highway"])
                        if "highway" in roads_local.columns
                        and road.get("highway") is not None
                        else None
                    ),
                    "overlap_length_m": float(intersection.length),
                    "geometry": intersection,
                })

        polygon_gdf = gpd.GeoDataFrame(
            polygon_records,
            geometry="geometry",
            crs=crs,
        )

        road_gdf = gpd.GeoDataFrame(
            road_records,
            geometry="geometry",
            crs=crs,
        )

        polygon_path = OUTPUT_DIR / f"{class_name}_corridors.geojson"
        road_path = OUTPUT_DIR / f"{class_name}_road_overlaps.geojson"

        polygon_gdf.to_file(
            polygon_path,
            driver="GeoJSON",
        )

        road_gdf.to_file(
            road_path,
            driver="GeoJSON",
        )

        total_overlap_length = (
            float(road_gdf["overlap_length_m"].sum())
            if not road_gdf.empty else 0.0
        )

        class_report = {
            "threshold_ha": threshold_ha,
            "minimum_scenarios": minimum_scenarios,
            "selected_cells": int(selected.sum()),
            "connected_components": int(component_count),
            "road_features_intersecting_corridors": int(
                road_gdf["road_feature_index"].nunique()
                if not road_gdf.empty else 0
            ),
            "road_overlap_records": int(len(road_gdf)),
            "total_road_overlap_length_m": total_overlap_length,
            "corridor_file": polygon_path.name,
            "road_overlap_file": road_path.name,
        }

        report["classes"][class_name] = class_report

        print("\n" + "=" * 70)
        print(class_name)
        print("=" * 70)
        print(json.dumps(class_report, indent=2))

        if not road_gdf.empty:
            print("\nLargest road overlap segments:")
            print(
                road_gdf.nlargest(
                    10, "overlap_length_m"
                )[
                    [
                        "component_id",
                        "road_feature_index",
                        "road_name",
                        "road_class",
                        "overlap_length_m",
                    ]
                ].to_string(index=False)
            )

    report_path = OUTPUT_DIR / "road_zone_summary.json"

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\n" + "=" * 70)
    print("ROAD INVESTIGATION ZONES EXPORTED")
    print("=" * 70)
    print("Summary:", report_path)
    print("Output directory:", OUTPUT_DIR)
    print("Original datasets were not modified.")


if __name__ == "__main__":
    main()
