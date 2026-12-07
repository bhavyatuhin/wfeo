
from pathlib import Path
import json

import geopandas as gpd
import numpy as np
import pyflwdir
import rasterio
from rasterio.features import geometry_mask


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

SOURCE_DEM = (
    DATA / "processed" / "bhayli" / "engineering"
    / "dem_mosaic_15km_v1" / "bhayli_dem_mosaic_30m_utm.tif"
)

BOUNDARY_FILE = DATA / "boundaries" / "bhayli_study_area.geojson"

OUTPUT_DIR = (
    DATA / "processed" / "bhayli" / "engineering"
    / "conditioning_sensitivity_15km_v1"
)

NODATA = -9999.0
FLOW_NODATA = 247

SCENARIOS = [
    ("fill_0_5m", 0.5),
    ("fill_1_0m", 1.0),
    ("fill_2_0m", 2.0),
    ("fill_unlimited", -1.0),
]

THRESHOLDS_HA = [10, 100]


def raster_profile(source_profile, dtype, nodata):
    profile = source_profile.copy()
    profile.update(
        driver="GTiff",
        count=1,
        dtype=dtype,
        nodata=nodata,
        compress="deflate",
        predictor=3 if dtype == "float32" else 2,
        BIGTIFF="IF_SAFER",
    )
    return profile


def write_raster(path, array, profile, dtype, nodata):
    output_profile = raster_profile(profile, dtype, nodata)

    with rasterio.open(path, "w", **output_profile) as dst:
        dst.write(array.astype(dtype), 1)


def summarize(values):
    values = values[np.isfinite(values)]

    if values.size == 0:
        return {"count": 0}

    return {
        "count": int(values.size),
        "median_ha": float(np.median(values)),
        "p90_ha": float(np.percentile(values, 90)),
        "p95_ha": float(np.percentile(values, 95)),
        "p99_ha": float(np.percentile(values, 99)),
        "maximum_ha": float(np.max(values)),
        "cells_ge_10ha": int(np.sum(values >= 10)),
        "cells_ge_100ha": int(np.sum(values >= 100)),
    }


def main():

    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing output: {OUTPUT_DIR}"
        )

    for path in [SOURCE_DEM, BOUNDARY_FILE]:
        if not path.exists():
            raise FileNotFoundError(path)

    print("Loading common DEM and study boundary...")

    boundary = gpd.read_file(BOUNDARY_FILE)

    if boundary.empty or boundary.crs is None:
        raise ValueError("Study boundary is empty or has no CRS.")

    with rasterio.open(SOURCE_DEM) as src:

        if src.crs is None:
            raise ValueError("Source DEM has no CRS.")

        if abs(src.res[0] - 30) > 0.01 or abs(src.res[1] - 30) > 0.01:
            raise ValueError(f"Unexpected DEM resolution: {src.res}")

        dem = src.read(1).astype(np.float32)
        profile = src.profile.copy()
        transform = src.transform
        crs = src.crs
        nodata = src.nodata

    valid = np.isfinite(dem)

    if nodata is not None:
        valid &= dem != nodata

    valid &= dem != NODATA

    if not valid.any():
        raise ValueError("No valid DEM cells.")

    # Normalize invalid cells to the nodata value expected by PyFlwDir.
    dem[~valid] = NODATA

    boundary = boundary.to_crs(crs)
    study_polygon = boundary.geometry.union_all()

    inside = geometry_mask(
        [study_polygon.__geo_interface__],
        out_shape=dem.shape,
        transform=transform,
        invert=True,
    )

    study_valid = inside & valid

    if not study_valid.any():
        raise ValueError("No valid DEM cells inside the study boundary.")

    print("DEM dimensions:", dem.shape)
    print("Valid DEM cells:", int(valid.sum()))
    print("Study-area DEM cells:", int(study_valid.sum()))
    print("CRS:", crs)
    print("Resolution:", profile["transform"].a, abs(profile["transform"].e))

    OUTPUT_DIR.mkdir(parents=True)

    scenario_summaries = {}
    threshold_masks = {
        threshold: []
        for threshold in THRESHOLDS_HA
    }

    for scenario_name, max_depth in SCENARIOS:

        print("\n" + "=" * 70)
        print("SCENARIO:", scenario_name)
        print("Maximum pour-point depth:", max_depth)
        print("=" * 70)

        filled, d8 = pyflwdir.dem.fill_depressions(
            dem.copy(),
            nodata=NODATA,
            max_depth=max_depth,
            outlets="edge",
            connectivity=8,
        )

        filled = np.asarray(filled, dtype=np.float32)
        d8 = np.asarray(d8, dtype=np.uint8)

        fill_depth = np.full(dem.shape, NODATA, dtype=np.float32)
        fill_depth[valid] = filled[valid] - dem[valid]

        print("Building D8 flow network...")

        flow = pyflwdir.from_array(
            d8,
            ftype="d8",
            transform=transform,
            latlon=False,
        )

        accumulation = np.asarray(
            flow.upstream_area(unit="ha"),
            dtype=np.float32,
        )

        accumulation[~valid] = NODATA

        scenario_dir = OUTPUT_DIR / scenario_name
        scenario_dir.mkdir()

        write_raster(
            scenario_dir / "conditioned_dem.tif",
            filled,
            profile,
            "float32",
            NODATA,
        )

        write_raster(
            scenario_dir / "fill_depth_m.tif",
            fill_depth,
            profile,
            "float32",
            NODATA,
        )

        write_raster(
            scenario_dir / "flow_direction_d8.tif",
            d8,
            profile,
            "uint8",
            FLOW_NODATA,
        )

        write_raster(
            scenario_dir / "flow_accumulation_ha.tif",
            accumulation,
            profile,
            "float32",
            NODATA,
        )

        study_values = accumulation[study_valid]
        study_fill = fill_depth[study_valid]

        summary = {
            "scenario": scenario_name,
            "max_depth_m": max_depth,
            "study_area": summarize(study_values),
            "fill_depth": {
                "mean_m": float(np.mean(study_fill)),
                "median_m": float(np.median(study_fill)),
                "p95_m": float(np.percentile(study_fill, 95)),
                "maximum_m": float(np.max(study_fill)),
                "cells_over_0_1m": int(np.sum(study_fill > 0.1)),
                "cells_over_1m": int(np.sum(study_fill > 1.0)),
            },
        }

        for threshold in THRESHOLDS_HA:
            mask = (
                study_valid
                & (accumulation >= threshold)
            )

            threshold_masks[threshold].append(mask)

        scenario_summaries[scenario_name] = summary

        print("Study-area accumulation:")
        print(json.dumps(summary["study_area"], indent=2))

        print("Fill-depth statistics:")
        print(json.dumps(summary["fill_depth"], indent=2))

        print("Scenario outputs:", scenario_dir)

        del flow, filled, d8, fill_depth, accumulation

    print("\nCreating cross-scenario robustness rasters...")

    for threshold in THRESHOLDS_HA:

        frequency = np.zeros(dem.shape, dtype=np.uint8)

        for mask in threshold_masks[threshold]:
            frequency += mask.astype(np.uint8)

        frequency[~valid] = 255

        write_raster(
            OUTPUT_DIR / f"scenario_frequency_ge_{threshold}ha.tif",
            frequency,
            profile,
            "uint8",
            255,
        )

        values = frequency[study_valid]

        print(
            f"Cells identified in all four scenarios at "
            f">={threshold} ha:",
            int(np.sum(values == len(SCENARIOS))),
        )

        print(
            f"Cells identified in at least three scenarios at "
            f">={threshold} ha:",
            int(np.sum(values >= 3)),
        )

    report = {
        "study_id": "bhayli",
        "source_dem": str(SOURCE_DEM.relative_to(ROOT)),
        "boundary": str(BOUNDARY_FILE.relative_to(ROOT)),
        "crs": str(crs),
        "resolution_m": 30,
        "valid_dem_cells": int(valid.sum()),
        "study_area_valid_cells": int(study_valid.sum()),
        "flow_algorithm": "D8",
        "software": "PyFlwDir",
        "pyflwdir_version": pyflwdir.__version__,
        "conditioning_method": "PyFlwDir fill_depressions",
        "outlets": "edge",
        "connectivity": 8,
        "scenarios": scenario_summaries,
        "robustness_outputs": {
            "10ha": "scenario_frequency_ge_10ha.tif",
            "100ha": "scenario_frequency_ge_100ha.tif",
            "frequency_meaning": (
                "Number of tested conditioning scenarios in which "
                "a cell meets the contributing-area threshold."
            ),
        },
        "limitations": [
            "These are terrain-derived contributing-area scenarios, not observed flood flows.",
            "A finite max_depth retains deep depressions as pits; it does not establish that they are real.",
            "D8 assigns one downslope direction to each cell.",
            "The 30 m DEM cannot resolve small drains, culverts or road embankments.",
            "No rainfall, infiltration, discharge, groundwater or water levels are modelled.",
            "The processing boundary may truncate upstream catchments.",
            "Stable cells across scenarios are screening indicators, not confirmed drainage channels.",
        ],
    }

    report_path = OUTPUT_DIR / "conditioning_sensitivity_summary.json"

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\n" + "=" * 70)
    print("CONDITIONING SENSITIVITY ANALYSIS COMPLETED")
    print("=" * 70)
    print("Summary:", report_path)
    print("Outputs:", OUTPUT_DIR)
    print("Original data and previous model outputs were not modified.")


if __name__ == "__main__":
    main()
