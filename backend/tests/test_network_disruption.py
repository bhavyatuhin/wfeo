from __future__ import annotations

import geopandas as gpd
import networkx as nx
import pytest
from shapely.geometry import LineString

from app.api.routes import get_data_dir
from app.network.disruption import (
    build_graph,
    compare_routes,
    oneway_direction,
    route_result,
    run_scenario,
)
from app.network.scenarios import SCENARIOS


def test_oneway_direction():
    assert oneway_direction("yes") == "forward"
    assert oneway_direction("-1") == "reverse"
    assert oneway_direction("no") == "both"
    assert oneway_direction(None) == "both"


def test_build_graph_respects_oneway_and_reverse_only():
    frame = gpd.GeoDataFrame(
        [
            {
                "u": "1",
                "v": "2",
                "id": 100,
                "oneway": "yes",
                "highway": "primary",
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "2",
                "v": "3",
                "id": 101,
                "oneway": "-1",
                "highway": "residential",
                "geometry": LineString([(10, 0), (20, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    graph, _ = build_graph(frame)
    assert graph.has_edge("1", "2") and not graph.has_edge("2", "1")
    assert graph.has_edge("3", "2") and not graph.has_edge("2", "3")


def test_route_result_and_closure_comparison():
    graph = nx.MultiDiGraph()
    graph.add_edge("a", "b", length_m=10.0, segment_key="event")
    graph.add_edge("b", "c", length_m=20.0, segment_key="other")
    base = route_result(graph, "a", "c", {"event"})
    assert base["status"] == "reachable"
    assert base["distance_m"] == 30.0
    assert base["uses_closure_segment"] is True

    closed = graph.copy()
    closed.remove_edge("a", "b", 0)
    disrupted = route_result(closed, "a", "c")
    delta, pct, effect = compare_routes(base, disrupted)
    assert delta is None and pct is None and effect == "newly_unreachable"


def test_scenario_config_has_separate_study_areas():
    assert SCENARIOS["savar_n5_2023"]["study_id"] == "savar"
    assert SCENARIOS["bhayli_ford"]["study_id"] == "bhayli"


def test_real_savar_scenario_reproduces_committed_research_result():
    data_dir = get_data_dir()
    result = run_scenario("savar_n5_2023", data_dir=data_dir)
    assert result["facility_count"] == 95
    assert result["closure"]["directed_edges_removed"] == 1
    summary = result["directions"]["origin_to_facility"]
    assert summary["baseline_reachable"] == 95
    assert summary["closure_reachable"] == 95
    assert summary["facilities_with_longer_routes"] == 30
    assert summary["median_detour_m_affected_routes"] == pytest.approx(322.77, abs=0.1)


def test_real_bhayli_scenario_uses_validated_buffered_network():
    data_dir = get_data_dir()
    result = run_scenario("bhayli_ford", data_dir=data_dir)
    assert result["facility_count"] == 88
    assert result["closure"]["physical_segments_removed"] >= 1
    assert result["graph"]["nodes_spread_over_1m"] == 0
    assert result["graph"]["maximum_node_coordinate_spread_m"] < 1.0
    for direction in ("origin_to_facility", "facility_to_origin"):
        summary = result["directions"][direction]
        assert summary["baseline_reachable"] >= 12
        assert summary["closure_reachable"] >= 12
        assert 0 <= summary["facilities_with_longer_routes"] <= result["facility_count"]
