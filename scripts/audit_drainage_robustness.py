
from pathlib import Path
from datetime import datetime, timezone
import json

import numpy as np
import geopandas as gpd
import rasterio

from rasterio.features import shapes, rasterize
from shapely.geometry import shape
from shapely.ops import unary_union


DATA = Path("../data")
PROCESSED = DATA / "processed"

SCENARIOS = {
    "unlimited_baseline": None,
    "fill_0p5m": "fill_0p5m",
    "fill_1m": "fill_1m",
    "fill_2m": "fill_2m",
}

AREA_THRESHOLDS_HA = [10, 100]

STUDIES = {
    "savar": {
        "boundary": DATA / "boundaries/savar_study_area.geojson",
    },
    "bhayli": {
        "boundary": DATA / "boundaries/bhayli_study_area.geojson",
    },
}


def find_unique_road_file(study):
    matches = list(
        PROCESSED.rglob(f"{study}_roads.geojson")
    )

    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly one {study}_roads.geojson; "
            f"found {len(matches)}:\n"
            + "\n".join(str(p) for p in matches)
        )

    return matches[0]


def accumulation_path(study, scenario_folder):
    if scenario_folder is None:
        return (
            PROCESSED / study / "hydrology_terrain"
            / "flow_accumulation_ha.tif"
        )

    return (
        PROCESSED / study / "hydrology_sensitivity"
        / scenario_folder / "flow_accumulation_ha.tif"
    )


def read_raster(path):
    with rasterio.open(path) as src:
        array = src.read(1)
        profile = src.profile.copy()
        transform = src.transform
        crs = src.crs
        nodata = src.nodata

    if nodata is None:
        raise ValueError(f"No NoData value: {path}")

    valid = np.isfinite(array) & (array != nodata)

    return array, profile, transform, crs, valid


def make_polygon(mask, transform):
    if not mask.any():
        return None

    parts = []

    for geom, value in shapes(
        mask.astype("uint8"),
        mask=mask,
        transform=transform,
        connectivity=8,
    ):
        if value == 1:
            parts.append(shape(geom))

    if not parts:
        return None

    return unary_union(parts)


def save_mask(path, mask, profile):
    output = profile.copy()
    output.update(
        driver="GTiff",
        count=1,
        dtype="uint8",
        nodata=255,
        compress="deflate",
        predictor=2,
        tiled=True,
    )

    with rasterio.open(path, "w", **output) as dst:
        dst.write(mask.astype("uint8"), 1)


def save_corridor_geojson(path, geometry, crs, threshold, category):
    if geometry is None:
        frame = gpd.GeoDataFrame(
            {
                "category": [],
                "threshold_ha": [],
            },
            geometry=[],
            crs=crs,
        )
    else:
        frame = gpd.GeoDataFrame(
            {
                "category": [category],
                "threshold_ha": [threshold],
            },
            geometry=[geometry],
            crs=crs,
        )

    frame.to_file(path, driver="GeoJSON")


def road_intersection_stats(roads, road_ids, corridor_mask):
    touched = np.unique(road_ids[corridor_mask])
    touched = touched[touched > 0]

    if len(touched) == 0:
        return {
            "intersecting_road_features": 0,
            "sum_full_lengths_of_intersecting_features_km": 0.0,
        }

    # IDs correspond to original row positions + 1.
    selected = roads.iloc[touched - 1]

    return {
        "intersecting_road_features": int(len(selected)),
        # This is the full length of touched OSM features,
        # NOT the length of road physically inside corridors.
        "sum_full_lengths_of_intersecting_features_km": float(
            selected.geometry.length.sum() / 1000
        ),
    }


def process_study(study):
    print("\n" + "=" * 72)
    print("STUDY:", study.upper())
    print("=" * 72)

    raster_data = {}
    reference = None

    # Read all four scenarios and validate grid alignment.
    for scenario, folder in SCENARIOS.items():
        path = accumulation_path(study, folder)

        if not path.exists():
            raise FileNotFoundError(path)

        array, profile, transform, crs, valid = read_raster(path)

        if reference is None:
            reference = {
                "shape": array.shape,
                "transform": transform,
                "crs": crs,
                "profile": profile,
            }
        else:
            if (
                array.shape != reference["shape"]
                or transform != reference["transform"]
                or crs != reference["crs"]
            ):
                raise ValueError(
                    f"Raster grid mismatch: {scenario}"
                )

        raster_data[scenario] = {
            "array": array,
            "valid": valid,
        }

    crs = reference["crs"]
    transform = reference["transform"]
    profile = reference["profile"]
    raster_shape = reference["shape"]

    boundary = gpd.read_file(
        STUDIES[study]["boundary"]
    ).to_crs(crs)

    boundary_geometry = unary_union(boundary.geometry)

    from rasterio.features import geometry_mask

    inside = geometry_mask(
        [boundary_geometry.__geo_interface__],
        out_shape=raster_shape,
        transform=transform,
        invert=True,
    )

    # Load and project road features.
    road_path = find_unique_road_file(study)
    roads = gpd.read_file(road_path).to_crs(crs)

    roads = roads[
        roads.geometry.notna()
        & ~roads.geometry.is_empty
    ].copy()

    if roads.empty:
        raise ValueError(f"No usable road geometries: {road_path}")

    # Rasterize each road feature with a unique positive ID.
    road_shapes = [
        (geom, index + 1)
        for index, geom in enumerate(roads.geometry)
    ]

    road_ids = rasterize(
        road_shapes,
        out_shape=raster_shape,
        transform=transform,
        fill=0,
        all_touched=True,
        dtype="int32",
    )

    output_dir = PROCESSED / study / "hydrology_robustness"

    outputs = [
        output_dir / "robustness_summary.json",
    ]

    for threshold in AREA_THRESHOLDS_HA:
        outputs.extend([
            output_dir / f"stable_{threshold}ha.tif",
            output_dir / f"sensitive_{threshold}ha.tif",
            output_dir / f"stable_{threshold}ha.geojson",
            output_dir / f"sensitive_{threshold}ha.geojson",
        ])

    existing = [str(p) for p in outputs if p.exists()]

    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing outputs:\n"
            + "\n".join(existing)
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "study_id": study,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "road_source": str(road_path),
        "crs": str(crs),
        "scenarios": list(SCENARIOS.keys()),
        "scenario_comparison": {},
        "threshold_results": {},
        "interpretation": [
            "Stable corridors occur in all four conditioning scenarios.",
            "Sensitive corridors occur in at least one but not all scenarios.",
            "These are terrain-derived contributing-area indicators, "
            "not observed streams or flood extents.",
            "Road intersections count OSM road features touched by "
            "corridor raster cells.",
            "Reported full road-feature lengths are not exposed road lengths.",
        ],
    }

    # Per-scenario threshold counts.
    for threshold in AREA_THRESHOLDS_HA:
        masks = {}

        for scenario, item in raster_data.items():
            masks[scenario] = (
                item["valid"]
                & inside
                & (item["array"] >= threshold)
            )

        scenario_counts = {
            name: int(mask.sum())
            for name, mask in masks.items()
        }

        # All four scenarios must agree for stability.
        mask_stack = np.stack(list(masks.values()))

        stable = np.all(mask_stack, axis=0)
        possible = np.any(mask_stack, axis=0)
        sensitive = possible & ~stable

        # Pairwise intersection-over-union.
        pairwise_iou = {}

        names = list(masks.keys())

        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a = masks[names[i]]
                b = masks[names[j]]

                union_count = int(np.logical_or(a, b).sum())
                intersection_count = int(np.logical_and(a, b).sum())

                pairwise_iou[
                    f"{names[i]}__{names[j]}"
                ] = (
                    intersection_count / union_count
                    if union_count else None
                )

        stable_geometry = make_polygon(stable, transform)
        sensitive_geometry = make_polygon(sensitive, transform)

        save_mask(
            output_dir / f"stable_{threshold}ha.tif",
            stable,
            profile,
        )

        save_mask(
            output_dir / f"sensitive_{threshold}ha.tif",
            sensitive,
            profile,
        )

        save_corridor_geojson(
            output_dir / f"stable_{threshold}ha.geojson",
            stable_geometry,
            crs,
            threshold,
            "stable_across_all_scenarios",
        )

        save_corridor_geojson(
            output_dir / f"sensitive_{threshold}ha.geojson",
            sensitive_geometry,
            crs,
            threshold,
            "conditioning_sensitive",
        )

        stable_roads = road_intersection_stats(
            roads, road_ids, stable
        )

        sensitive_roads = road_intersection_stats(
            roads, road_ids, sensitive
        )

        possible_roads = road_intersection_stats(
            roads, road_ids, possible
        )

        report["threshold_results"][str(threshold)] = {
            "threshold_ha": threshold,
            "scenario_cell_counts": scenario_counts,
            "stable_cell_count": int(stable.sum()),
            "sensitive_cell_count": int(sensitive.sum()),
            "possible_cell_count": int(possible.sum()),
            "stable_share_of_possible_cells": (
                float(stable.sum() / possible.sum())
                if possible.any() else None
            ),
            "pairwise_iou": pairwise_iou,
            "stable_road_intersections": stable_roads,
            "sensitive_road_intersections": sensitive_roads,
            "possible_road_intersections": possible_roads,
        }

        print(f"\n--- {threshold} ha contributing-area threshold ---")
        print("Scenario cells:", scenario_counts)
        print("Stable cells:", int(stable.sum()))
        print("Sensitive cells:", int(sensitive.sum()))
        print("Possible cells:", int(possible.sum()))
        print(
            "Stable share:",
            round(
                stable.sum() / possible.sum() * 100, 2
            ) if possible.any() else 0,
            "%",
        )
        print("Pairwise IoU:", pairwise_iou)
        print("Stable road intersections:", stable_roads)
        print("Sensitive road intersections:", sensitive_roads)

    summary_path = output_dir / "robustness_summary.json"

    summary_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nSaved:", output_dir)


def main():
    # Preflight both road files before processing either study.
    for study in STUDIES:
        print("Road source:", find_unique_road_file(study))

    for study in STUDIES:
        process_study(study)

    print("\nBOTH STUDIES: ROBUSTNESS AUDIT COMPLETED")


if __name__ == "__main__":
    main()
