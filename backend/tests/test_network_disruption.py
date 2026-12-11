from __future__ import annotations

import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString

from app.api.routes import get_data_dir
from app.network.disruption import (
    access_is_routable,
    build_graph,
    compare_routes,
    oneway_direction,
    route_result,
    run_scenario,
    validate_graph_topology,
)
from app.network.scenarios import SCENARIOS


def test_oneway_direction():
    assert oneway_direction("yes") == "forward"
    assert oneway_direction("-1") == "reverse"
    assert oneway_direction("no") == "both"
    assert oneway_direction(None) == "both"
    assert oneway_direction("reversible") == "unknown"
    assert oneway_direction("alternating") == "unknown"
    assert oneway_direction("unexpected") == "unknown"
    assert oneway_direction(None, "roundabout") == "forward"
    assert oneway_direction("no", "roundabout") == "both"
    assert oneway_direction(None, None, "motorway") == "forward"
    assert oneway_direction(None, None, "motorway_link") == "forward"
    assert oneway_direction("no", None, "motorway") == "both"
    assert oneway_direction("yes", None, None, "no @ (wet)") == "unknown"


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
    assert route_result(graph, "2", "1")["status"] == "unreachable"
    assert quality["weakly_connected_components"] == 1
    assert quality["isolated_nodes"] == 0
    assert quality["oneway_segment_counts"] == {"forward": 1, "reverse": 1, "both": 0, "unknown": 0}
    assert quality["strongly_connected_components"] == 3
    assert quality["largest_strong_component_nodes"] == 1


def test_build_graph_excludes_unknown_direction_but_audits_all_endpoint_ids():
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
    graph, quality = build_graph(frame)
    assert graph.has_edge("a", "b")
    assert not graph.has_edge("b", "c")
    assert "c" not in graph
    assert quality["road_features"] == 2
    assert quality["routable_road_features"] == 1
    assert quality["unknown_direction_features"] == 1
    assert quality["unique_osm_node_ids"] == 3
    assert quality["nodes"] == 2
    assert quality["directed_edges"] == 1
    assert quality["oneway_segment_counts"] == {
        "forward": 1,
        "reverse": 0,
        "both": 0,
        "unknown": 1,
    }
    assert quality["road_class_counts"] == {"residential": 1}


def test_build_graph_treats_untagged_roundabout_as_one_way():
    frame = gpd.GeoDataFrame(
        [
            {
                "u": "a",
                "v": "b",
                "id": 3,
                "oneway": None,
                "junction": "roundabout",
                "highway": "residential",
                "geometry": LineString([(0, 0), (10, 0)]),
            }
        ],
        crs="EPSG:32646",
    )
    graph, quality = build_graph(frame)
    assert graph.has_edge("a", "b")
    assert not graph.has_edge("b", "a")
    assert quality["oneway_segment_counts"]["forward"] == 1


def test_unknown_direction_endpoint_still_participates_in_node_identity_audit():
    frame = gpd.GeoDataFrame(
        [
            {
                "u": "shared",
                "v": "a",
                "id": 1,
                "oneway": "yes",
                "highway": "residential",
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "shared",
                "v": "b",
                "id": 2,
                "oneway": "reversible",
                "highway": "service",
                "geometry": LineString([(20, 0), (30, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    _, quality = build_graph(frame)
    assert quality["unknown_direction_features"] == 1
    assert quality["nodes_spread_over_1m"] == 1
    assert quality["maximum_node_coordinate_spread_m"] == 20.0
    try:
        validate_graph_topology(quality)
    except ValueError as error:
        assert "Refusing to route" in str(error)
    else:
        raise AssertionError("Unknown-direction geometry must not hide a shared-ID mismatch")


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
    assert result["graph"]["nodes"] == 13_075
    assert result["graph"]["directed_edges"] == 27_358
    assert result["graph"]["nodes_spread_over_1m"] == 0
    assert result["graph"]["weakly_connected_components"] >= 1
    assert result["graph"]["isolated_nodes"] == 0
    assert (
        result["graph"]["strongly_connected_components"]
        >= result["graph"]["weakly_connected_components"]
    )
    assert result["facility_snap_summary"]["count"] == 98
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
    assert result["graph"]["maximum_node_coordinate_spread_m"] <= 1.0
    assert result["facility_snap_summary"]["count"] == result["facility_count"]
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


def test_build_graph_uses_pairwise_endpoint_spread_and_blocks_routing():
    frame = gpd.GeoDataFrame(
        [
            {
                "u": "shared",
                "v": "a",
                "id": 10,
                "oneway": "yes",
                "highway": "residential",
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "shared",
                "v": "b",
                "id": 11,
                "oneway": "yes",
                "highway": "service",
                "geometry": LineString([(2, 0), (12, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    _, quality = build_graph(frame)
    assert quality["nodes_spread_over_1m"] == 1
    assert quality["maximum_node_coordinate_spread_m"] == 2.0
    try:
        validate_graph_topology(quality)
    except ValueError as error:
        assert "Refusing to route" in str(error)
    else:
        raise AssertionError("Expected ambiguous OSM node identity to block routing")


def test_route_geometry_snaps_small_endpoint_offsets_and_stays_continuous():
    graph = nx.MultiDiGraph()
    graph.add_node("a", x=0.0, y=0.0)
    graph.add_node("b", x=10.0, y=0.0)
    graph.add_node("c", x=20.0, y=0.0)
    graph.add_edge(
        "a",
        "b",
        length_m=10.0,
        segment_key="one",
        geometry_coords=[(0.0, 0.0), (10.0, 0.0)],
    )
    graph.add_edge(
        "b",
        "c",
        length_m=10.0,
        segment_key="two",
        geometry_coords=[(10.5, 0.0), (20.0, 0.0)],
    )
    result = route_result(graph, "a", "c")
    assert result["status"] == "reachable"
    assert result["path_coordinates"] == [(0.0, 0.0), (10.0, 0.0), (20.0, 0.0)]
    assert result["geometry_endpoint_adjustment_max_m"] == 0.5


def test_route_geometry_rejects_large_endpoint_mismatch():
    graph = nx.MultiDiGraph()
    graph.add_node("a", x=0.0, y=0.0)
    graph.add_node("b", x=10.0, y=0.0)
    graph.add_edge(
        "a",
        "b",
        length_m=10.0,
        segment_key="one",
        geometry_coords=[(0.0, 0.0), (12.0, 0.0)],
    )
    try:
        route_result(graph, "a", "b")
    except ValueError as error:
        assert "more than 1.0 m" in str(error)
    else:
        raise AssertionError("Expected a large route geometry mismatch to fail")


def test_route_selects_alternative_path_after_closure():
    graph = nx.MultiDiGraph()
    graph.add_edge("a", "b", length_m=10.0, segment_key="closed")
    graph.add_edge("b", "c", length_m=10.0, segment_key="second")
    graph.add_edge("a", "d", length_m=15.0, segment_key="alt-one")
    graph.add_edge("d", "c", length_m=15.0, segment_key="alt-two")
    baseline = route_result(graph, "a", "c")
    assert baseline["distance_m"] == 20.0
    closed = graph.copy()
    closed.remove_edge("a", "b", 0)
    disrupted = route_result(closed, "a", "c")
    assert disrupted["status"] == "reachable"
    assert disrupted["distance_m"] == 30.0


def test_motor_vehicle_access_tags_use_most_specific_value():
    assert access_is_routable({"access": "private"}) is False
    assert access_is_routable({"access": "private", "motor_vehicle": "yes"}) is True
    assert access_is_routable({"access": "yes", "motorcar": "no"}) is False
    assert access_is_routable({"access": "permissive"}) is True
    assert (
        access_is_routable({"access": "yes", "access:conditional": "no @ (Mo-Fr 08:00-18:00)"})
        is False
    )
    assert access_is_routable({"motor_vehicle:conditional": "no @ (wet)"}) is False
    assert access_is_routable({"motorcar:conditional": "yes @ (destination)"}) is False
    assert access_is_routable({}) is True


def test_build_graph_excludes_conditional_access_roads_but_audits_endpoints():
    frame = gpd.GeoDataFrame(
        [
            {
                "u": "a",
                "v": "b",
                "id": 20,
                "oneway": "no",
                "access": "yes",
                "access:conditional": "no @ (Mo-Fr 08:00-18:00)",
                "highway": "service",
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "b",
                "v": "c",
                "id": 21,
                "oneway": "yes",
                "highway": "residential",
                "geometry": LineString([(10, 0), (20, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    graph, quality = build_graph(frame)
    assert not graph.has_edge("a", "b")
    assert graph.has_edge("b", "c")
    assert "a" not in graph
    assert quality["access_restricted_features"] == 1
    assert quality["routable_road_features"] == 1
    assert quality["unique_osm_node_ids"] == 3


def test_build_graph_excludes_restricted_access_but_keeps_endpoint_identity_audit():
    frame = gpd.GeoDataFrame(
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
    graph, quality = build_graph(frame)
    assert not graph.has_edge("a", "b")
    assert graph.has_edge("b", "c")
    assert "a" not in graph
    assert quality["access_restricted_features"] == 1
    assert quality["routable_road_features"] == 1
    assert quality["unique_osm_node_ids"] == 3
