from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
import pandas as pd
from shapely.geometry import LineString, Point, box

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from run_savar_n5_network_accessibility import (
    access_is_routable,
    build_graph,
    compare_routes,
    oneway_direction,
    route_result,
    facility_access_point,
    format_date_only,
    validate_node_coordinate_consistency,
    ROADS_PATH,
    FACILITIES_PATH,
    OUT,
)


def test_oneway_direction_normalization():
    assert oneway_direction("yes") == "forward"
    assert oneway_direction("-1") == "reverse"
    assert oneway_direction("no") == "both"
    assert oneway_direction(None) == "both"
    assert oneway_direction("reversible") == "unknown"
    assert oneway_direction("alternating") == "unknown"
    assert oneway_direction(None, "roundabout") == "forward"
    assert oneway_direction("no", "roundabout") == "both"
    assert oneway_direction(None, None, "motorway") == "forward"
    assert oneway_direction(None, None, "motorway_link") == "forward"
    assert oneway_direction("yes", None, None, "no @ (wet)") == "unknown"
    assert access_is_routable({"access": "private"}) is False
    assert access_is_routable({"access": "private", "motor_vehicle": "yes"}) is True
    assert access_is_routable({"access": "yes", "access:conditional": "no @ (wet)"}) is False
    assert access_is_routable({"motor_vehicle:conditional": "no @ (wet)"}) is False


def test_savar_n5_graph_excludes_unknown_direction_roads():
    roads = gpd.GeoDataFrame(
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
                "u": "b",
                "v": "c",
                "id": 2,
                "oneway": "reversible",
                "highway": "service",
                "geometry": LineString([(10, 0), (20, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    graph, summary = build_graph(roads)
    assert graph.has_edge("a", "b")
    assert not graph.has_edge("b", "c")
    assert "c" not in graph
    assert summary["unknown_direction_features"] == 1
    assert summary["routable_road_features"] == 1
    assert summary["oneway_segment_counts"]["unknown"] == 1
    assert summary["unique_osm_node_ids"] == 3


def test_savar_n5_graph_excludes_private_motor_vehicle_access():
    roads = gpd.GeoDataFrame(
        [
            {
                "u": "a",
                "v": "b",
                "id": 10,
                "oneway": "no",
                "access": "private",
                "highway": "service",
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "b",
                "v": "c",
                "id": 11,
                "oneway": "yes",
                "highway": "residential",
                "geometry": LineString([(10, 0), (20, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    graph, summary = build_graph(roads)
    assert not graph.has_edge("a", "b")
    assert graph.has_edge("b", "c")
    assert summary["access_restricted_features"] == 1
    assert summary["routable_road_features"] == 1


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



def test_polygon_facility_uses_representative_point():
    polygon = box(0, 0, 10, 10)
    point = facility_access_point(polygon)
    assert point.geom_type == "Point"
    assert polygon.contains(point)


def test_point_facility_location_is_preserved():
    point = Point(1, 2)
    assert facility_access_point(point).equals(point)



def test_event_date_is_not_rendered_as_midnight_timestamp():
    assert format_date_only(pd.Timestamp("2023-10-06 00:00:00")) == "2023-10-06"
    assert format_date_only("2023-10-06T00:00:00Z") == "2023-10-06"


def test_runner_uses_buffered_savar_inputs_and_versioned_v4_output():
    assert ROADS_PATH.as_posix().endswith(
        "data/processed/savar/transport_network/savar_roads_buffer_2km.geojson"
    )
    assert FACILITIES_PATH.as_posix().endswith(
        "data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson"
    )
    assert OUT.as_posix().endswith(
        "data/processed/savar/network_resilience/n5_event_accessibility_v4"
    )


def test_runner_refuses_ambiguous_endpoint_topology():
    validate_node_coordinate_consistency(
        {"nodes_spread_over_1m": 0, "maximum_node_coordinate_spread_m": 0.0}
    )
    try:
        validate_node_coordinate_consistency(
            {"nodes_spread_over_1m": 1, "maximum_node_coordinate_spread_m": 48.0}
        )
    except RuntimeError as error:
        assert "Refusing to route" in str(error)
    else:
        raise AssertionError("Expected ambiguous node identity to block routing")
