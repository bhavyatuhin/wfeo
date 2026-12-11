from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compare_admin_population_to_worldpop import (  # noqa: E402
    compare_population_benchmark,
)


def make_raster(path: Path, values: np.ndarray) -> None:
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=values.shape[0],
        width=values.shape[1],
        count=1,
        dtype="float32",
        crs="EPSG:32646",
        transform=from_origin(0, 40, 10, 10),
        nodata=-9999,
    ) as dataset:
        dataset.write(values.astype("float32"), 1)


def make_boundaries() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        [{
            "admin_code": "WARD-01",
            "admin_name": "Test ward",
            "census_population": 100,
            "census_year": 2022,
            "geometry": box(0, 0, 20, 40),
        }],
        crs="EPSG:32646",
    )


def test_population_benchmark_reports_both_zonal_selection_methods(tmp_path: Path):
    raster = tmp_path / "population.tif"
    make_raster(raster, np.arange(1, 17).reshape((4, 4)))
    results, summary = compare_population_benchmark(
        make_boundaries(),
        raster,
        study_id="savar",
        source_id="bbs_census_2022_test",
        raster_year=2022,
    )

    assert len(results) == 1
    assert results[0]["worldpop_zonal_sum_pixel_center"] == pytest.approx(60)
    assert results[0]["worldpop_zonal_sum_all_touched"] >= 60
    assert results[0]["raster_footprint_coverage_fraction"] == pytest.approx(1)
    assert results[0]["reference_year_gap"] == 0
    assert summary["status"] == "benchmark_comparison_generated_not_a_population_truth_test"
    assert "not a direct estimate" in results[0]["interpretation"]


def test_population_benchmark_warns_on_temporal_mismatch(tmp_path: Path):
    raster = tmp_path / "population.tif"
    make_raster(raster, np.ones((4, 4)))
    boundaries = make_boundaries()
    boundaries.loc[0, "census_year"] = 2011
    _results, summary = compare_population_benchmark(
        boundaries, raster, study_id="bhayli",
        source_id="census_india_2011", raster_year=2025,
    )
    assert any("differ by 14 years" in warning for warning in summary["warnings"])


def test_population_benchmark_rejects_duplicate_administrative_codes(tmp_path: Path):
    raster = tmp_path / "population.tif"
    make_raster(raster, np.ones((4, 4)))
    boundaries = gpd.GeoDataFrame(
        [
            {"admin_code": "A", "admin_name": "A", "census_population": 1,
             "census_year": 2022, "geometry": box(0, 0, 10, 10)},
            {"admin_code": "A", "admin_name": "B", "census_population": 2,
             "census_year": 2022, "geometry": box(10, 10, 20, 20)},
        ],
        crs="EPSG:32646",
    )
    with pytest.raises(ValueError, match="non-empty and unique"):
        compare_population_benchmark(
            boundaries, raster, study_id="savar", source_id="test", raster_year=2022
        )


def test_population_benchmark_rejects_negative_census_population(tmp_path: Path):
    raster = tmp_path / "population.tif"
    make_raster(raster, np.ones((4, 4)))
    boundaries = make_boundaries()
    boundaries.loc[0, "census_population"] = -1
    with pytest.raises(ValueError, match="cannot be negative"):
        compare_population_benchmark(
            boundaries, raster, study_id="savar", source_id="test", raster_year=2022
        )


def test_population_benchmark_rejects_negative_valid_raster_cells(tmp_path: Path):
    raster = tmp_path / "population.tif"
    values = np.ones((4, 4))
    values[0, 0] = -2
    make_raster(raster, values)
    with pytest.raises(ValueError, match="negative unmasked"):
        compare_population_benchmark(
            make_boundaries(), raster, study_id="savar", source_id="test", raster_year=2022
        )
