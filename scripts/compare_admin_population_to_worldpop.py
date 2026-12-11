#!/usr/bin/env python3
"""Compare administrative census totals with WorldPop zonal sums.

This is an aggregate benchmark, not a project-circle population estimate.
Pixel-centre and all-touched sums expose boundary-cell sensitivity.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.mask import mask
from shapely.geometry import box, mapping


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def finite_number(value: Any, field_name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be numeric; received {value!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field_name} must be finite; received {value!r}")
    return number


def zonal_sum(
    dataset: rasterio.io.DatasetReader, geometry: Any, *, all_touched: bool
) -> float:
    values, _transform = mask(
        dataset, [mapping(geometry)], crop=True, all_touched=all_touched, filled=False
    )
    valid = values[0].compressed().astype("float64", copy=False)
    if valid.size == 0:
        return 0.0
    if not np.isfinite(valid).all():
        raise ValueError("Population raster contains non-finite unmasked cell values.")
    if (valid < 0).any():
        raise ValueError("Population-count raster contains negative unmasked cell values.")
    scale = float(dataset.scales[0] if dataset.scales else 1.0)
    offset = float(dataset.offsets[0] if dataset.offsets else 0.0)
    return float((valid * scale + offset).sum())


def compare_population_benchmark(
    boundaries: gpd.GeoDataFrame,
    raster_path: Path,
    *,
    study_id: str,
    source_id: str,
    raster_year: int,
    code_field: str = "admin_code",
    name_field: str = "admin_name",
    population_field: str = "census_population",
    census_year_field: str = "census_year",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if study_id not in {"savar", "bhayli"}:
        raise ValueError("study_id must be 'savar' or 'bhayli'.")
    if boundaries.empty:
        raise ValueError("Administrative boundary layer is empty.")
    if boundaries.crs is None:
        raise ValueError("Administrative boundary layer must declare a CRS.")
    required = {code_field, name_field, population_field, census_year_field}
    missing = sorted(required - set(boundaries.columns))
    if missing:
        raise ValueError(f"Administrative boundary layer is missing fields: {missing}")
    if boundaries.geometry.isna().any() or boundaries.geometry.is_empty.any():
        raise ValueError("Administrative boundaries contain null or empty geometries.")
    if not boundaries.geometry.is_valid.all():
        raise ValueError("Administrative boundaries contain invalid geometries.")
    codes = boundaries[code_field].astype(str).str.strip()
    if (codes == "").any() or codes.duplicated().any():
        raise ValueError("Administrative unit codes must be non-empty and unique.")

    results: list[dict[str, Any]] = []
    warnings: list[str] = []
    with rasterio.open(raster_path) as dataset:
        if dataset.count < 1 or dataset.crs is None:
            raise ValueError("Population raster must have a data band and declared CRS.")
        raster_bounds = box(*dataset.bounds)
        aligned = boundaries.to_crs(dataset.crs)
        for _, row in aligned.iterrows():
            geometry = row.geometry
            code = str(row[code_field]).strip()
            population = finite_number(row[population_field], population_field)
            census_year_value = finite_number(row[census_year_field], census_year_field)
            if population < 0:
                raise ValueError(f"{code}: census population cannot be negative.")
            census_year = int(census_year_value)
            if census_year != census_year_value:
                raise ValueError(f"{code}: census year must be an integer.")
            if geometry.area <= 0:
                raise ValueError(f"{code}: administrative polygon has zero area.")
            coverage = geometry.intersection(raster_bounds).area / geometry.area
            coverage = min(1.0, max(0.0, float(coverage)))
            if coverage < 0.999:
                warnings.append(
                    f"{code}: raster footprint covers only {coverage:.3%} "
                    "of the administrative polygon."
                )
            try:
                centre_sum = zonal_sum(dataset, geometry, all_touched=False)
                touched_sum = zonal_sum(dataset, geometry, all_touched=True)
            except ValueError as exc:
                if "do not overlap" not in str(exc).lower():
                    raise
                warnings.append(f"{code}: no overlap with population raster.")
                centre_sum = touched_sum = 0.0
            year_gap = int(raster_year) - census_year
            if abs(year_gap) > 3:
                warnings.append(
                    f"{code}: census year {census_year} and WorldPop year "
                    f"{raster_year} differ by {abs(year_gap)} years."
                )
            ratio = centre_sum / population if population > 0 else None
            difference = (centre_sum - population) / population * 100 if population > 0 else None
            results.append({
                "study_id": study_id,
                "source_id": source_id,
                "admin_code": code,
                "admin_name": str(row[name_field]).strip(),
                "census_year": census_year,
                "census_population": population,
                "worldpop_product_year": int(raster_year),
                "worldpop_zonal_sum_pixel_center": centre_sum,
                "worldpop_zonal_sum_all_touched": touched_sum,
                "worldpop_to_census_ratio_pixel_center": ratio,
                "percent_difference_pixel_center": difference,
                "raster_footprint_coverage_fraction": coverage,
                "reference_year_gap": year_gap,
                "boundary_geometry_valid": True,
                "interpretation": (
                    "Administrative aggregate comparison only; not a direct estimate "
                    "for the project-defined circular study area."
                ),
            })
    summary = {
        "schema_version": 1,
        "status": "benchmark_comparison_generated_not_a_population_truth_test",
        "study_id": study_id,
        "source_id": source_id,
        "raster_year": int(raster_year),
        "raster_value_semantics": "population_count_per_pixel",
        "zonal_methods": {
            "pixel_center": "cells selected by pixel centre",
            "all_touched": "sensitivity only; includes every cell touched by polygon",
        },
        "boundary_count": len(results),
        "warnings": warnings,
        "limitations": [
            "Census and WorldPop reference years may differ; the year gap is reported per unit.",
            "Pixel-centre and all-touched sums are boundary-selection sensitivities, not exact fractional-cell allocation.",
            "A difference is not automatically a WorldPop error or a census error.",
            "Administrative units are not interchangeable with project-defined study circles.",
            "This comparison does not validate the 100 m population surface at household scale.",
        ],
    }
    return results, summary


def write_outputs(
    results: list[dict[str, Any]],
    summary: dict[str, Any],
    *,
    boundary_path: Path,
    raster_path: Path,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary["inputs"] = {
        "administrative_boundaries": {
            "path": str(boundary_path), "sha256": sha256(boundary_path)
        },
        "worldpop_raster": {"path": str(raster_path), "sha256": sha256(raster_path)},
    }
    (output_dir / "population_benchmark_comparison.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    fields = list(results[0]) if results else []
    with (output_dir / "population_benchmark_comparison.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        if fields:
            writer.writeheader()
            writer.writerows(results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boundaries", type=Path, required=True)
    parser.add_argument("--raster", type=Path, required=True)
    parser.add_argument("--study-id", choices=("savar", "bhayli"), required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--raster-year", type=int, required=True)
    parser.add_argument("--code-field", default="admin_code")
    parser.add_argument("--name-field", default="admin_name")
    parser.add_argument("--population-field", default="census_population")
    parser.add_argument("--census-year-field", default="census_year")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    boundaries = gpd.read_file(args.boundaries)
    results, summary = compare_population_benchmark(
        boundaries, args.raster, study_id=args.study_id, source_id=args.source_id,
        raster_year=args.raster_year, code_field=args.code_field,
        name_field=args.name_field, population_field=args.population_field,
        census_year_field=args.census_year_field,
    )
    write_outputs(
        results, summary, boundary_path=args.boundaries,
        raster_path=args.raster, output_dir=args.output,
    )
    print(json.dumps({
        "status": summary["status"], "study_id": args.study_id,
        "administrative_units": len(results), "warnings": len(summary["warnings"]),
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
