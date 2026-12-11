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
    graph, quality = build_graph(frame)
    assert graph.has_edge("1", "2") and not graph.has_edge("2", "1")
    assert graph.has_edge("3", "2") and not graph.has_edge("2", "3")
    assert quality["weakly_connected_components"] == 1
    assert quality["isolated_nodes"] == 0
    assert quality["oneway_segment_counts"] == {"forward": 1, "reverse": 1, "both": 0}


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
    assert SCENARIOS["savar_n5_2023"]["roads_path"] == (
        "processed/savar/transport_network/savar_roads_buffer_2km.geojson"
    )
    assert SCENARIOS["savar_n5_2023"]["facilities_path"] == (
        "processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson"
    )


def test_real_savar_scenario_uses_corrected_buffered_network():
    data_dir = get_data_dir()
    result = run_scenario("savar_n5_2023", data_dir=data_dir)
    assert result["facility_count"] == 98
    assert result["closure"]["directed_edges_removed"] == 1
    assert result["graph"]["road_features"] == 13_993
    assert result["graph"]["nodes"] == 13_137
    assert result["graph"]["directed_edges"] == 27_492
    assert result["graph"]["nodes_spread_over_1m"] == 0
    assert result["graph"]["weakly_connected_components"] >= 1
    assert result["graph"]["isolated_nodes"] == 0
    assert result["input_paths"]["roads"] == (
        "processed/savar/transport_network/savar_roads_buffer_2km.geojson"
    )
    assert result["input_paths"]["facilities"] == (
        "processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson"
    )
    summary = result["directions"]["origin_to_facility"]
    assert 0 < summary["baseline_reachable"] <= 98
    assert 0 <= summary["closure_reachable"] <= summary["baseline_reachable"]
    assert 0 <= summary["facilities_with_longer_routes"] <= 98


def test_real_bhayli_scenario_uses_validated_buffered_network():
    data_dir = get_data_dir()
    result = run_scenario("bhayli_ford", data_dir=data_dir)
    assert result["facility_count"] >= 12
    assert result["closure"]["physical_segments_removed"] >= 1
    assert result["graph"]["nodes_spread_over_1m"] == 0
    assert result["graph"]["maximum_node_coordinate_spread_m"] < 1.0
    for direction in ("origin_to_facility", "facility_to_origin"):
        summary = result["directions"][direction]
        assert summary["baseline_reachable"] >= 12
        assert summary["closure_reachable"] >= 12
        assert 0 <= summary["facilities_with_longer_routes"] <= result["facility_count"]


def test_build_graph_reports_disconnected_components_and_duplicate_geometry():
    frame = gpd.GeoDataFrame(
        [
            {
                "u": "a",
                "v": "b",
                "id": 1,
                "oneway": "yes",
                "highway": "residential",
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "a",
                "v": "b",
                "id": 2,
                "oneway": "yes",
                "highway": "service",
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "x",
                "v": "y",
                "id": 3,
                "oneway": "yes",
                "highway": "track",
                "geometry": LineString([(100, 0), (110, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    _, quality = build_graph(frame)
    assert quality["weakly_connected_components"] == 2
    assert quality["largest_weak_component_nodes"] == 2
    assert quality["duplicate_geometry_features"] == 1
    assert quality["oneway_segment_counts"]["forward"] == 3
