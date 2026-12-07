
from pathlib import Path
from datetime import datetime, timezone
import csv
import json

import numpy as np
import rasterio
import pyflwdir
import geopandas as gpd
from rasterio.features import geometry_mask


ROOT = Path("../data")
NODATA = -9999.0
FLOW_NODATA = 247

THRESHOLDS = {
    "fill_0p5m": 0.5,
    "fill_1m": 1.0,
    "fill_2m": 2.0,
}

STUDIES = {
    "savar": {
        "crs": "EPSG:32646",
        "boundary": ROOT / "boundaries/savar_study_area.geojson",
    },
    "bhayli": {
        "crs": "EPSG:32643",
        "boundary": ROOT / "boundaries/bhayli_study_area.geojson",
    },
}


def write_raster(path, array, profile, dtype, nodata):
    output_profile = profile.copy()
    output_profile.update(
        driver="GTiff",
        count=1,
        dtype=dtype,
        nodata=nodata,
        compress="deflate",
        predictor=3 if dtype.startswith("float") else 2,
        tiled=True,
    )

    with rasterio.open(path, "w", **output_profile) as dst:
        dst.write(array.astype(dtype), 1)


def summarize_scenario(
    name,
    threshold,
    fill,
    direction,
    accumulation,
    study_valid,
):
    fill_valid = (
        study_valid
        & np.isfinite(fill)
        & (fill != NODATA)
    )

    direction_valid = (
        study_valid
        & (direction != FLOW_NODATA)
    )

    accumulation_valid = (
        study_valid
        & np.isfinite(accumulation)
        & (accumulation != NODATA)
    )

    depths = fill[fill_valid]
    areas = accumulation[accumulation_valid]
    directions = direction[direction_valid]

    if len(depths) == 0 or len(areas) == 0:
        raise ValueError(f"Invalid scenario output: {name}")

    codes, code_counts = np.unique(
        directions,
        return_counts=True,
    )

    return {
        "scenario": name,
        "max_depth_threshold_m": threshold,
        "valid_study_cells": int(study_valid.sum()),
        "valid_fill_cells": int(len(depths)),
        "mean_fill_depth_m": float(np.mean(depths)),
        "maximum_fill_depth_m": float(np.max(depths)),
        "cells_filled_over_0_1m": int(np.sum(depths > 0.1)),
        "cells_filled_over_0_5m": int(np.sum(depths > 0.5)),
        "cells_filled_over_1m": int(np.sum(depths > 1.0)),
        "cells_filled_over_3m": int(np.sum(depths > 3.0)),
        "retained_pit_cells": int(np.sum(directions == 0)),
        "d8_direction_codes": {
            str(int(k)): int(v)
            for k, v in zip(codes, code_counts)
        },
        "valid_accumulation_cells": int(len(areas)),
        "accumulation_median_ha": float(np.median(areas)),
        "accumulation_p90_ha": float(np.quantile(areas, 0.90)),
        "accumulation_p95_ha": float(np.quantile(areas, 0.95)),
        "accumulation_p99_ha": float(np.quantile(areas, 0.99)),
        "accumulation_max_ha": float(np.max(areas)),
        "cells_over_1ha": int(np.sum(areas >= 1)),
        "cells_over_10ha": int(np.sum(areas >= 10)),
        "cells_over_100ha": int(np.sum(areas >= 100)),
        "cells_over_500ha": int(np.sum(areas >= 500)),
        "cells_over_1000ha": int(np.sum(areas >= 1000)),
    }


def process_study(study_id, config):
    print("\n" + "=" * 70)
    print("STUDY:", study_id.upper())
    print("=" * 70)

    baseline_dir = ROOT / "processed" / study_id / "hydrology_terrain"

    sensitivity_dir = (
        ROOT / "processed" / study_id / "hydrology_sensitivity"
    )

    dem_path = baseline_dir / "dem_utm_30m.tif"

    baseline_files = {
        "fill": baseline_dir / "fill_depth_m.tif",
        "direction": baseline_dir / "flow_direction_d8.tif",
        "accumulation": baseline_dir / "flow_accumulation_ha.tif",
    }

    required = [dem_path, *baseline_files.values()]

    for path in required:
        if not path.exists():
            raise FileNotFoundError(path)

    # Read and preserve the original baseline.
    with rasterio.open(dem_path) as src:
        dem = src.read(1)
        profile = src.profile.copy()
        transform = src.transform
        crs = src.crs
        dem_nodata = src.nodata

    if str(crs) != config["crs"]:
        raise ValueError(
            f"{study_id}: unexpected DEM CRS {crs}"
        )

    if dem_nodata is None:
        raise ValueError("DEM must have a defined NoData value")

    valid = np.isfinite(dem) & (dem != dem_nodata)

    boundary = gpd.read_file(
        config["boundary"]
    ).to_crs(crs)

    polygon = boundary.geometry.union_all()

    inside = geometry_mask(
        [polygon.__geo_interface__],
        out_shape=dem.shape,
        transform=transform,
        invert=True,
    )

    study_valid = inside & valid

    if not study_valid.any():
        raise ValueError("No valid DEM cells in study polygon")

    sensitivity_dir.mkdir(parents=True, exist_ok=True)

    # Check every output before writing anything.
    summary_json = sensitivity_dir / "sensitivity_comparison.json"
    summary_csv = sensitivity_dir / "sensitivity_comparison.csv"

    output_paths = [summary_json, summary_csv]

    for scenario in THRESHOLDS:
        scenario_dir = sensitivity_dir / scenario

        output_paths.extend([
            scenario_dir / "dem_conditioned.tif",
            scenario_dir / "fill_depth.tif",
            scenario_dir / "flow_direction_d8.tif",
            scenario_dir / "flow_accumulation_ha.tif",
        ])

    existing = [str(p) for p in output_paths if p.exists()]

    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing files:\n"
            + "\n".join(existing)
        )

    results = []

    # Existing unlimited-fill baseline: read only.
    print("\nReading existing unlimited-fill baseline...")

    baseline_arrays = {}

    for name, path in baseline_files.items():
        with rasterio.open(path) as src:
            baseline_arrays[name] = src.read(1)

            if (
                src.shape != dem.shape
                or src.transform != transform
                or src.crs != crs
            ):
                raise ValueError(
                    f"Baseline grid mismatch: {path}"
                )

    baseline_result = summarize_scenario(
        name="unlimited_baseline",
        threshold=-1.0,
        fill=baseline_arrays["fill"],
        direction=baseline_arrays["direction"],
        accumulation=baseline_arrays["accumulation"],
        study_valid=study_valid,
    )

    results.append(baseline_result)

    print(
        "Baseline maximum accumulation:",
        round(baseline_result["accumulation_max_ha"], 2),
        "ha",
    )

    # Generate three new conditioning scenarios.
    for scenario, threshold in THRESHOLDS.items():
        print("\nSCENARIO:", scenario)
        print("Maximum pour-point depth:", threshold, "m")

        conditioned, d8 = pyflwdir.dem.fill_depressions(
            dem,
            nodata=float(dem_nodata),
            max_depth=threshold,
            outlets="edge",
            connectivity=8,
        )

        fill_depth = np.full(
            dem.shape,
            NODATA,
            dtype=np.float32,
        )

        fill_depth[valid] = np.maximum(
            conditioned[valid] - dem[valid],
            0.0,
        )

        flow = pyflwdir.from_array(
            d8,
            ftype="d8",
            transform=transform,
            latlon=False,
        )

        accumulation = flow.upstream_area(unit="ha")

        scenario_dir = sensitivity_dir / scenario
        scenario_dir.mkdir(parents=True, exist_ok=True)

        write_raster(
            scenario_dir / "dem_conditioned.tif",
            conditioned,
            profile,
            "float32",
            NODATA,
        )

        write_raster(
            scenario_dir / "fill_depth.tif",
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

        result = summarize_scenario(
            name=scenario,
            threshold=threshold,
            fill=fill_depth,
            direction=d8,
            accumulation=accumulation,
            study_valid=study_valid,
        )

        results.append(result)

        print(
            "Mean fill:",
            round(result["mean_fill_depth_m"], 4),
            "m",
        )
        print(
            "Maximum fill:",
            round(result["maximum_fill_depth_m"], 3),
            "m",
        )
        print(
            "Retained pits:",
            result["retained_pit_cells"],
        )
        print(
            "Maximum accumulation:",
            round(result["accumulation_max_ha"], 2),
            "ha",
        )
        print(
            "Cells >= 100 ha:",
            result["cells_over_100ha"],
        )

    report = {
        "study_id": study_id,
        "processed_utc": datetime.now(timezone.utc).isoformat(),
        "software": {
            "pyflwdir": pyflwdir.__version__,
        },
        "dem": str(dem_path),
        "crs": str(crs),
        "resolution_m": [
            float(transform.a),
            float(abs(transform.e)),
        ],
        "flow_algorithm": "D8",
        "outlets": "edge",
        "connectivity": 8,
        "accumulation_unit": "hectares",
        "scenarios": results,
        "methodology": {
            "baseline": (
                "Existing unlimited depression-fill outputs, "
                "read without modification."
            ),
            "threshold_scenarios": (
                "Depressions whose pour-point depth is greater "
                "than or equal to max_depth are retained as pits."
            ),
        },
        "limitations": [
            "Retained pits are closed sinks in the terrain model, "
            "not confirmed real-world water storage locations.",
            "The 5 km buffered DEM boundary remains an artificial "
            "outer boundary for contributing areas.",
            "D8 represents one downslope direction per cell.",
            "DEM-derived drainage is not observed flood extent or depth.",
            "Buildings, culverts, storm drains and embankments are not "
            "represented hydraulically.",
            "Threshold scenarios are sensitivity tests, not calibrated "
            "hydrological models.",
        ],
    }

    summary_json.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    columns = list(results[0].keys())

    with summary_csv.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=columns,
            extrasaction="ignore",
        )
        writer.writeheader()

        for result in results:
            row = result.copy()
            row["d8_direction_codes"] = json.dumps(
                row["d8_direction_codes"]
            )
            writer.writerow(row)

    print("\nCOMPARISON TABLE")

    for result in results:
        print(
            result["scenario"],
            "| max accumulation:",
            round(result["accumulation_max_ha"], 2),
            "ha | >=100 ha:",
            result["cells_over_100ha"],
            "| pits:",
            result["retained_pit_cells"],
        )

    print("\nSaved:", sensitivity_dir)


def main():
    for study_id, config in STUDIES.items():
        process_study(study_id, config)

    print("\nBOTH SENSITIVITY TESTS COMPLETED")


if __name__ == "__main__":
    main()
