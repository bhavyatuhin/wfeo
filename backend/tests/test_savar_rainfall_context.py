from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "acquire_savar_rainfall_context",
    ROOT / "scripts/acquire_savar_rainfall_context.py",
)
assert SPEC is not None and SPEC.loader is not None
RAINFALL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RAINFALL)


def test_savar_rainfall_sample_points_are_inside_boundary():
    locations, metadata = RAINFALL.sample_locations()
    assert len(locations) == 5
    assert {item["sample_id"] for item in locations} == {
        "centre", "north", "south", "east", "west"
    }
    assert metadata["boundary_geometry_type"] == "Polygon"


def test_daily_totals_group_hourly_rainfall_by_local_calendar_date():
    hourly = {
        "time": [
            "2023-10-05T23:00",
            "2023-10-06T00:00",
            "2023-10-06T01:00",
        ],
        "precipitation": [1.0, 2.0, 3.0],
        "rain": [1.0, 2.0, 3.0],
    }
    result = RAINFALL.daily_totals(hourly)

    assert result[0]["date_local"] == "2023-10-05"
    assert result[0]["rain_mm"] == 1.0
    assert result[0]["rain_valid_hours"] == 1
    assert result[1]["date_local"] == "2023-10-06"
    assert result[1]["rain_mm"] == 5.0
    assert result[1]["rain_valid_hours"] == 2


def test_daily_totals_preserve_missing_hours_in_valid_hour_counts():
    hourly = {
        "time": ["2023-10-06T00:00", "2023-10-06T01:00"],
        "precipitation": [None, 2.0],
        "rain": [None, 1.5],
    }
    result = RAINFALL.daily_totals(hourly)[0]

    assert result["hours_returned"] == 2
    assert result["precipitation_valid_hours"] == 1
    assert result["rain_valid_hours"] == 1
    assert result["rain_mm"] == 1.5
