from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "analyze_savar_sentinel1_catalog",
    ROOT / "scripts/analyze_savar_sentinel1_catalog.py",
)
assert SPEC is not None and SPEC.loader is not None
ANALYSIS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANALYSIS)


def test_utc_acquisition_time_is_converted_to_bangladesh_local_time():
    local = ANALYSIS.to_local_time("2023-10-04T23:56:10Z")
    assert local == "2023-10-05T05:56:10+06:00"
    assert ANALYSIS.temporal_relation(local) == "pre_event"


def test_reported_event_date_is_compared_in_local_time():
    assert (
        ANALYSIS.temporal_relation("2023-10-06T05:56:10+06:00")
        == "on_reported_event_date"
    )
    assert (
        ANALYSIS.temporal_relation("2023-10-17T05:56:10+06:00")
        == "post_event"
    )


def test_same_orbit_pair_selects_nearest_pre_and_post_scenes():
    common = {
        "platform": "Sentinel-1A",
        "flight_direction": "DESCENDING",
        "path_number": 150,
        "frame_number": 511,
        "beam_mode": "IW",
        "polarization": "VV+VH",
        "covers_reported_n5_landmark": True,
    }
    records = [
        {
            **common,
            "scene_name": "pre-scene",
            "start_time_local": "2023-10-05T05:56:10+06:00",
        },
        {
            **common,
            "scene_name": "post-scene",
            "start_time_local": "2023-10-17T05:56:11+06:00",
        },
    ]

    pairs = ANALYSIS.build_pair_candidates(records)

    assert len(pairs) == 1
    assert pairs[0]["pre_event_scene"] == "pre-scene"
    assert pairs[0]["post_event_scene"] == "post-scene"
    assert pairs[0]["pre_event_days_before_event"] == 1
    assert pairs[0]["post_event_days_after_event"] == 11
    assert pairs[0]["repeat_interval_days"] == 12


def test_pair_builder_rejects_scenes_without_landmark_coverage():
    common = {
        "platform": "Sentinel-1A",
        "flight_direction": "ASCENDING",
        "path_number": 114,
        "frame_number": 71,
        "beam_mode": "IW",
        "polarization": "VV+VH",
        "covers_reported_n5_landmark": False,
    }
    records = [
        {
            **common,
            "scene_name": "pre-scene",
            "start_time_local": "2023-10-02T18:04:47+06:00",
        },
        {
            **common,
            "scene_name": "post-scene",
            "start_time_local": "2023-10-14T18:04:47+06:00",
        },
    ]

    assert ANALYSIS.build_pair_candidates(records) == []
