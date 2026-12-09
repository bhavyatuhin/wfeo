from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "rainfall_observation_pipeline.py"
SPEC = importlib.util.spec_from_file_location("rainfall_observation_pipeline", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def row(index: int, **overrides: str) -> dict[str, str]:
    value = {
        "rainfall_observation_id": f"rain-{index}",
        "event_id": "event-2023-10",
        "study_area_id": "savar",
        "station_or_cell_id": "BMD-01",
        "observed_at": "2023-10-06T12:00:00+06:00",
        "period_start": "2023-10-06T11:00:00+06:00",
        "period_end": "2023-10-06T12:00:00+06:00",
        "latitude": "23.85",
        "longitude": "90.26",
        "rainfall_mm": "12",
        "measurement_type": "point_gauge",
        "spatial_support_type": "station_point",
        "spatial_resolution_km": "0",
        "source_product": "BMD hourly rainfall",
        "source_version": "provider-export-v1",
        "evidence_class": "agency_gauge_record",
        "quality_status": "good",
        "source_id": "bmd-source-01",
        "source_url": "https://dataportal.bmd.gov.bd/",
    }
    value.update(overrides)
    return value


def valid_records(*rows: dict[str, str]) -> list[dict]:
    result = MODULE.validate_rows(list(rows))
    assert result["valid"], result["errors"]
    return result["records"]


def test_builds_intensity_from_explicit_accumulation_interval():
    records = valid_records(row(1))
    result = MODULE.build_event_series(records)
    series = result["series"][0]
    assert result["forcing_candidate_count"] == 1
    assert series["forcing_eligible"] is True
    assert series["intervals"][0]["mean_intensity_mm_per_hour"] == 12


def test_preserves_gaps_instead_of_zero_filling():
    second = row(
        2,
        observed_at="2023-10-06T14:00:00+06:00",
        period_start="2023-10-06T13:00:00+06:00",
        period_end="2023-10-06T14:00:00+06:00",
    )
    series = MODULE.build_event_series(valid_records(row(1), second))["series"][0]
    assert series["gap_count"] == 1
    assert series["maximum_gap_hours"] == 1
    assert series["forcing_eligible"] is False
    assert any("temporal gaps" in blocker for blocker in series["blockers"])
    assert len(series["intervals"]) == 2


def test_overlapping_intervals_block_forcing():
    overlapping = row(
        2,
        observed_at="2023-10-06T12:30:00+06:00",
        period_start="2023-10-06T11:30:00+06:00",
        period_end="2023-10-06T12:30:00+06:00",
    )
    series = MODULE.build_event_series(valid_records(row(1), overlapping))["series"][0]
    assert series["forcing_eligible"] is False
    assert "overlapping accumulation intervals" in series["overlap_errors"][0]


def test_suspect_and_missing_values_never_become_forcing():
    suspect = row(2, quality_status="suspect")
    missing = row(3, quality_status="missing", rainfall_mm="")
    records = valid_records(row(1), suspect, missing)
    series = MODULE.build_event_series(records)["series"][0]
    assert series["forcing_eligible"] is False
    assert series["intervals"][1]["usable_for_forcing"] is False
    assert series["intervals"][2]["rainfall_mm"] is None
    assert series["intervals"][2]["mean_intensity_mm_per_hour"] is None


def test_gridded_estimates_remain_context_only():
    grid = row(
        1,
        station_or_cell_id="IMERG-cell-1",
        measurement_type="satellite_grid_cell",
        spatial_support_type="grid_cell",
        spatial_resolution_km="10",
        evidence_class="satellite_estimate",
        source_product="GPM IMERG",
    )
    series = MODULE.build_event_series(valid_records(grid))["series"][0]
    assert series["series_role"] == "context_only"
    assert series["forcing_eligible"] is False


def test_study_areas_and_sources_are_never_merged():
    bhayli = row(
        2, study_area_id="bhayli", station_or_cell_id="VMC-01",
        latitude="22.29", longitude="73.12", source_id="vmc-source",
    )
    series = MODULE.build_event_series(valid_records(row(1), bhayli))["series"]
    assert len(series) == 2
    assert {item["study_area_id"] for item in series} == {"savar", "bhayli"}


def test_observed_at_must_fall_inside_accumulation_interval():
    result = MODULE.validate_rows([row(1, observed_at="2023-10-06T13:00:00+06:00")])
    assert result["valid"] is False
    assert any("observed_at must fall within" in error for error in result["errors"])
