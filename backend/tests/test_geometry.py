import math

import pytest
from pyproj import Geod
from shapely.geometry import shape

from app.core.geometry import (
    check_study_area,
    metric_crs_for_geometry,
    polygon_area_km2,
)
from tests.conftest import square_geojson


def test_known_answer_3km_square_is_9_km2():
    # A 3000 m x 3000 m square in the metric CRS is exactly 9 km^2 by construction.
    area = polygon_area_km2(shape(square_geojson(3000)))
    assert area == pytest.approx(9.0, rel=1e-9)


def test_metric_area_agrees_with_independent_geodesic_area():
    # UTM scale factor at ~2.7 deg from the central meridian is ~1.0006 (area error ~0.12%),
    # so planar UTM area must agree with the WGS84 ellipsoid area to well under 0.5%.
    geojson = square_geojson(3000)
    geom = shape(geojson)
    geodesic_m2, _ = Geod(ellps="WGS84").geometry_area_perimeter(geom)
    geodesic_km2 = abs(geodesic_m2) / 1e6
    assert math.isclose(polygon_area_km2(geom), geodesic_km2, rel_tol=5e-3)


@pytest.mark.parametrize(
    ("side_m", "expected_in_range"),
    [
        (2220, False),  # 4.93 km^2, below 5
        (2240, True),  # 5.02 km^2
        (3000, True),  # 9 km^2
        (3870, True),  # 14.98 km^2
        (3890, False),  # 15.13 km^2, above 15
    ],
)
def test_target_range_boundaries(side_m, expected_in_range):
    result = check_study_area(square_geojson(side_m))
    assert result.is_valid
    assert result.within_target_range is expected_in_range


def test_self_intersecting_polygon_is_rejected():
    bowtie = {
        "type": "Polygon",
        "coordinates": [[[90.2, 23.8], [90.3, 23.9], [90.3, 23.8], [90.2, 23.9], [90.2, 23.8]]],
    }
    result = check_study_area(bowtie)
    assert not result.is_valid
    assert result.area_km2 is None
    assert any("invalid polygon" in e for e in result.errors)


def test_swapped_lat_lon_is_rejected():
    # [lat, lon] order puts "longitude" = 23.85 and "latitude" = 90.26 (> 90): out of range.
    swapped = {
        "type": "Polygon",
        "coordinates": [[[23.8, 90.2], [23.8, 90.3], [23.9, 90.3], [23.9, 90.2], [23.8, 90.2]]],
    }
    result = check_study_area(swapped)
    assert not result.is_valid
    assert any("[longitude, latitude]" in e for e in result.errors)


def test_non_polygon_is_rejected():
    result = check_study_area({"type": "Point", "coordinates": [90.26, 23.85]})
    assert not result.is_valid


def test_garbage_input_is_rejected_not_raised():
    assert not check_study_area({"nonsense": True}).is_valid


def test_selects_local_utm_zone_for_longitude_89():
    result = check_study_area(square_geojson(3000, lon=89.0, lat=23.85))
    assert result.is_valid
    assert result.metric_crs == "EPSG:32645"
    assert result.warnings == []


def test_selects_utm_zone_46_for_longitude_90():
    result = check_study_area(square_geojson(3000))
    assert result.is_valid
    assert result.metric_crs == "EPSG:32646"
    assert result.warnings == []
