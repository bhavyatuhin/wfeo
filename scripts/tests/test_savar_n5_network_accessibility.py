from __future__ import annotations

import networkx as nx
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from run_savar_n5_network_accessibility import (
    compare_routes,
    oneway_direction,
    route_result,
    facility_access_point,
    format_date_only,
)


def test_oneway_direction_normalization():
    assert oneway_direction("yes") == "forward"
    assert oneway_direction("-1") == "reverse"
    assert oneway_direction("no") == "both"
    assert oneway_direction(None) == "both"


def test_route_result_detects_target_segment_usage():
    graph = nx.MultiDiGraph()
    graph.add_edge("a", "b", length_m=10.0, segment_id="event")
    graph.add_edge("b", "c", length_m=20.0, segment_id="other")
    result = route_result(graph, "a", "c", "event")
    assert result["status"] == "reachable"
    assert result["distance_m"] == 30.0
    assert result["uses_event_segment"] is True


def test_closure_comparison_distinguishes_longer_and_unreachable():
    baseline = {"status": "reachable", "distance_m": 100.0}
    longer = {"status": "reachable", "distance_m": 150.0}
    delta, pct, effect = compare_routes(baseline, longer)
    assert delta == 50.0
    assert pct == 50.0
    assert effect == "longer"

    unavailable = {"status": "unreachable", "distance_m": None}
    delta, pct, effect = compare_routes(baseline, unavailable)
    assert delta is None and pct is None
    assert effect == "newly_unreachable"

from shapely.geometry import Point, box


def test_polygon_facility_uses_representative_point():
    polygon = box(0, 0, 10, 10)
    point = facility_access_point(polygon)
    assert point.geom_type == "Point"
    assert polygon.contains(point)


def test_point_facility_location_is_preserved():
    point = Point(1, 2)
    assert facility_access_point(point).equals(point)

import pandas as pd


def test_event_date_is_not_rendered_as_midnight_timestamp():
    assert format_date_only(pd.Timestamp("2023-10-06 00:00:00")) == "2023-10-06"
    assert format_date_only("2023-10-06T00:00:00Z") == "2023-10-06"
