
import csv
import statistics
from pathlib import Path

import rasterio
from rasterio.warp import transform


ROOT = Path(__file__).resolve().parents[1]

CANDIDATES = (
    ROOT / "data/processed/bhayli/engineering/"
    "candidate_site_prioritisation_v1/candidate_sites_30m.csv"
)

SCENARIO_DIR = (
    ROOT / "data/processed/bhayli/engineering/"
    "conditioning_sensitivity_15km_v1"
)

OUTPUT_DIR = (
    ROOT / "data/processed/bhayli/engineering/"
    "candidate_catchment_area_extraction_v1"
)

SCENARIOS = {
    "fill_0_5m": SCENARIO_DIR / "fill_0_5m/flow_accumulation_ha.tif",
    "fill_1_0m": SCENARIO_DIR / "fill_1_0m/flow_accumulation_ha.tif",
    "fill_2_0m": SCENARIO_DIR / "fill_2_0m/flow_accumulation_ha.tif",
    "fill_unlimited": SCENARIO_DIR / "fill_unlimited/flow_accumulation_ha.tif",
}


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with CANDIDATES.open(
        "r", newline="", encoding="utf-8-sig"
    ) as f:
        candidates = list(csv.DictReader(f))

    datasets = {
        name: rasterio.open(path)
        for name, path in SCENARIOS.items()
    }

    try:
        reference = datasets["fill_0_5m"]

        # Ensure all scenario rasters use the same grid.
        for name, ds in datasets.items():
            if (
                ds.crs != reference.crs
                or ds.transform != reference.transform
                or ds.width != reference.width
                or ds.height != reference.height
            ):
                raise ValueError(
                    f"Raster grid mismatch in scenario: {name}"
                )

        output_rows = []

        for candidate in candidates:
            lon = float(candidate["longitude"])
            lat = float(candidate["latitude"])

            # Convert WGS84 coordinates to the raster CRS.
            xs, ys = transform(
                "EPSG:4326",
                reference.crs,
                [lon],
                [lat],
            )
            x, y = xs[0], ys[0]

            row, col = reference.index(x, y)

            result = dict(candidate)
            result["raster_row"] = row
            result["raster_col"] = col

            values = []

            for name, ds in datasets.items():
                if not (
                    0 <= row < ds.height
                    and 0 <= col < ds.width
                ):
                    value = None
                else:
                    value = float(ds.read(1)[row, col])

                    if (
                        not value == value
                        or (
                            ds.nodata is not None
                            and value == ds.nodata
                        )
                        or value < 0
                    ):
                        value = None

                result[f"{name}_ha"] = value

                if value is not None:
                    values.append(value)

            if len(values) == 4:
                result["scenario_min_ha"] = min(values)
                result["scenario_median_ha"] = statistics.median(values)
                result["scenario_max_ha"] = max(values)
                result["scenario_range_ha"] = max(values) - min(values)
                result["all_four_scenarios_valid"] = True
            else:
                result["scenario_min_ha"] = None
                result["scenario_median_ha"] = None
                result["scenario_max_ha"] = None
                result["scenario_range_ha"] = None
                result["all_four_scenarios_valid"] = False

            output_rows.append(result)

        output_file = OUTPUT_DIR / "candidate_catchment_areas.csv"

        fieldnames = list(output_rows[0].keys())

        with output_file.open(
            "w", newline="", encoding="utf-8"
        ) as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(output_rows)

        print("Candidate catchment extraction completed.")
        print(f"Candidates processed: {len(output_rows)}")
        print(f"Output: {output_file}")
        print()

        print("First five candidate results:")

        for item in output_rows[:5]:
            print(
                item["candidate_id"],
                "min:", item["scenario_min_ha"],
                "median:", item["scenario_median_ha"],
                "max:", item["scenario_max_ha"],
                "all valid:", item["all_four_scenarios_valid"],
            )

        print()
        print(
            "IMPORTANT: These are raster-cell contributing-area "
            "samples, not verified watershed delineations."
        )

    finally:
        for ds in datasets.values():
            ds.close()


if __name__ == "__main__":
    main()
