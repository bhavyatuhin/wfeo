from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from query_bhayli_sentinel1_catalog import (  # noqa: E402
    WINDOWS,
    geometry_groups,
    load_boundary_wkt,
)


def test_bhayli_boundary_is_valid_for_asf_catalogue_query():
    wkt, metadata = load_boundary_wkt()
    assert wkt.startswith("POLYGON((")
    assert metadata["source_geometry_type"] == "Polygon"
    assert metadata["query_vertex_count"] <= 400
    assert len(metadata["source_boundary_sha256"]) == 64
    assert len(metadata["query_geometry_sha256"]) == 64


def test_bhayli_search_windows_do_not_relabel_report_dates_as_events():
    assert WINDOWS["early_monsoon_tp3_tp4_report_context"]["anchor_type"] == (
        "report_publication_window_not_event_date"
    )
    assert WINDOWS["vadodara_31_july_regional_rain_context"]["anchor_type"] == (
        "regional_rainfall_date_not_TP3_TP4_event_date"
    )


def test_scene_geometry_groups_require_matching_acquisition_metadata():
    records = [
        {
            "platform": "Sentinel-1A", "flight_direction": "ASCENDING",
            "path_number": 114, "frame_number": 71, "beam_mode": "IW",
            "polarization": "VV+VH", "start_time_utc": "2019-07-01T00:00:00Z",
        },
        {
            "platform": "Sentinel-1A", "flight_direction": "ASCENDING",
            "path_number": 114, "frame_number": 71, "beam_mode": "IW",
            "polarization": "VV+VH", "start_time_utc": "2019-07-13T00:00:00Z",
        },
        {
            "platform": "Sentinel-1A", "flight_direction": "DESCENDING",
            "path_number": 150, "frame_number": 511, "beam_mode": "IW",
            "polarization": "VV+VH", "start_time_utc": "2019-07-08T00:00:00Z",
        },
    ]
    groups = geometry_groups(records)
    assert len(groups) == 2
    assert sorted(group["scene_count"] for group in groups) == [1, 2]
    assert all("not a classified" in group["interpretation"] for group in groups)
