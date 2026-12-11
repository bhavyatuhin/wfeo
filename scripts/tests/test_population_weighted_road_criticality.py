from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
import pytest
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analyze_population_weighted_road_criticality import (  # noqa: E402
    add_redundancy_aware_criticality_score,
    baseline_metrics,
    build_graph,
    build_road_capacity_graph,
    calculate_edge_disjoint_redundancy,
    demand_with_snap_threshold,
    direction_for,
    edge_disjoint_route_analysis,
    edge_disjoint_route_count,
    evaluate_link,
    make_redundancy_geojson,
    parse_maxspeed_kmh,
    routes_to_healthcare,
)


def road(
    u, v, coords, *, oneway=None, junction=None, maxspeed=None,
    highway="residential", way_id=1, access=None, motor_vehicle=None,
    oneway_conditional=None,
):
    return {
        "id": way_id,
        "u": u,
        "v": v,
        "oneway": oneway,
        "oneway:conditional": oneway_conditional,
        "junction": junction,
        "access": access,
        "motor_vehicle": motor_vehicle,
        "maxspeed": maxspeed,
        "highway": highway,
        "name": "",
        "geometry": LineString(coords),
    }


def test_parse_osm_speed_units_and_reject_conditional_or_symbolic_values():
    assert parse_maxspeed_kmh("30 mph") == pytest.approx(48.28032)
    assert parse_maxspeed_kmh("20 knots") == pytest.approx(37.04)
    assert parse_maxspeed_kmh("50 km/h") == 50
    assert parse_maxspeed_kmh("30 mph; 40 km/h") == pytest.approx(40)
    assert parse_maxspeed_kmh("30 mph @ (wet)") is None
    assert parse_maxspeed_kmh("GB:urban") is None
    assert parse_maxspeed_kmh("signals") is None


def test_direction_parser_respects_roundabouts_reverse_and_unknown_tags():
    assert direction_for(None, "roundabout") == "forward"
    assert direction_for("no", "roundabout") == "both"
    assert direction_for("-1", None) == "reverse"
    assert direction_for("yes", None) == "forward"
    assert direction_for("reversible", None) == "unknown"
    assert direction_for("alternating", None) == "unknown"
    assert direction_for(None, None) == "both"
    assert direction_for(None, None, "motorway") == "forward"
    assert direction_for(None, "circular", "residential") == "forward"
    assert direction_for(None, None, "residential", "yes @ (Mo-Fr)") == "unknown"


def test_graph_respects_oneway_roundabout_reverse_and_skips_unknown_direction():
    roads = gpd.GeoDataFrame(
        [
            road("a", "b", [(0, 0), (10, 0)], oneway="yes", way_id=1),
            road("b", "c", [(10, 0), (20, 0)], junction="roundabout", way_id=2),
            road("c", "d", [(20, 0), (30, 0)], oneway="-1", way_id=3),
            road("d", "e", [(30, 0), (40, 0)], oneway="reversible", way_id=4),
        ],
        crs="EPSG:32646",
    )
    graph, metadata, _ = build_graph(roads, "EPSG:32646")
    assert graph.has_edge("a", "b")
    assert graph["a"]["b"]["1:a:b:0"]["frontend_edge_key"] == "way:1:a:b:0"
    assert not graph.has_edge("b", "a")
    assert graph.has_edge("b", "c")
    assert not graph.has_edge("c", "b")
    assert graph.has_edge("d", "c")
    assert not graph.has_edge("c", "d")
    assert not graph.has_edge("d", "e")
    assert metadata["direction_counts_physical_segments"]["unknown_excluded"] == 1


def test_node_endpoint_disagreement_over_one_metre_fails_closed():
    roads = gpd.GeoDataFrame(
        [
            road("a", "shared", [(0, 0), (10, 0)], way_id=1),
            road("shared", "b", [(12, 0), (20, 0)], way_id=2),
        ],
        crs="EPSG:32646",
    )
    with pytest.raises(ValueError, match="refusing to connect"):
        build_graph(roads, "EPSG:32646")


def test_one_way_graph_does_not_create_reverse_healthcare_access():
    roads = gpd.GeoDataFrame(
        [road("a", "b", [(0, 0), (100, 0)], oneway="yes", maxspeed="36 km/h")],
        crs="EPSG:32646",
    )
    graph, _, _ = build_graph(roads, "EPSG:32646")
    graph.nodes["a"]["healthcare_source"] = True
    distances, _ = routes_to_healthcare(graph)
    assert "a" in distances
    assert "b" not in distances


def test_weighted_baseline_access_uses_population_weights_and_directed_paths():
    graph = nx.MultiDiGraph()
    graph.add_edge("a", "f", key="a-f", segment_key="a-f", time_min=5.0, length_m=100.0)
    graph.add_edge("b", "f", key="b-f", segment_key="b-f", time_min=15.0, length_m=300.0)
    graph.add_node("f", healthcare_source=True)
    demand = {"a": 100.0, "b": 300.0}
    distances, paths = routes_to_healthcare(graph)
    result = baseline_metrics(demand, distances, paths, graph, 400.0)
    assert result["population_weighted_mean_travel_time_min_reachable_only"] == pytest.approx(12.5)
    assert result["population_within_5_min"] == pytest.approx(100.0)
    assert result["population_within_10_min"] == pytest.approx(100.0)
    assert result["population_within_15_min"] == pytest.approx(400.0)
    assert result["reachable_population_share_pct"] == pytest.approx(100.0)


def test_single_link_removal_keeps_parallel_alternative_and_scores_detour():
    graph = nx.MultiDiGraph()
    graph.add_edge("a", "f", key="primary", segment_key="primary", time_min=5.0, length_m=100.0)
    graph.add_edge(
        "a", "f", key="alternative", segment_key="alternative",
        time_min=8.0, length_m=160.0,
    )
    graph.add_node("f", healthcare_source=True)
    demand = {"a": 250.0}
    baseline, baseline_paths = routes_to_healthcare(graph)
    impact, nodes = evaluate_link(graph, "primary", demand, baseline, baseline_paths)
    assert impact["population_newly_unreachable"] == 0
    assert impact["population_weighted_mean_travel_time_min_reachable_only"] == pytest.approx(8.0)
    assert impact["population_with_added_time_over_1_min"] == pytest.approx(250.0)
    assert impact["population_within_5_min"] == pytest.approx(0.0)
    assert impact["population_within_10_min"] == pytest.approx(250.0)
    assert impact[
        "population_weighted_mean_added_fastest_route_distance_m_reachable_comparable"
    ] == pytest.approx(60.0)
    assert nodes["a"]["newly_unreachable"] is False


def test_motor_vehicle_access_tags_override_general_access_restrictions():
    roads = gpd.GeoDataFrame(
        [
            road("a", "b", [(0, 0), (10, 0)], access="private", way_id=1),
            road("b", "c", [(10, 0), (20, 0)], access="no", motor_vehicle="yes", way_id=2),
            road("c", "d", [(20, 0), (30, 0)], access="yes", motor_vehicle="no", way_id=3),
        ],
        crs="EPSG:32646",
    )
    graph, metadata, _ = build_graph(roads, "EPSG:32646")
    assert not graph.has_edge("a", "b")
    assert graph.has_edge("b", "c")
    assert not graph.has_edge("c", "d")
    assert metadata["access_restricted_features_excluded"] == 2


def test_population_snap_sensitivity_filters_cells_not_whole_nodes():
    graph = nx.MultiDiGraph()
    graph.add_node("n")
    cells = [
        {"node_id": "n", "population": 40.0, "snap_distance_m": 25.0},
        {"node_id": "n", "population": 60.0, "snap_distance_m": 150.0},
    ]
    assert demand_with_snap_threshold(cells, graph, 50.0) == {"n": 40.0}
    assert demand_with_snap_threshold(cells, graph, 200.0) == {"n": 100.0}


def test_missing_osm_name_and_road_class_do_not_become_nan_strings():
    feature = road("a", "b", [(0, 0), (100, 0)], way_id=9)
    feature["name"] = float("nan")
    feature["highway"] = float("nan")
    roads = gpd.GeoDataFrame([feature], crs="EPSG:32646")
    graph, _, _ = build_graph(roads, "EPSG:32646")
    edge = next(iter(graph["a"]["b"].values()))
    assert edge["name"] == ""
    assert edge["highway"] == "unclassified"
    assert edge["speed_kmh"] == 25.0


def test_redundancy_geojson_contains_only_origins_with_reduced_tolerance():
    graph = nx.MultiDiGraph()
    graph.add_node("n1", x=500000.0, y=2600000.0)
    graph.add_node("n2", x=500100.0, y=2600100.0)
    rows = [
        {
            "node_id": "n1",
            "population_weight": 120.0,
            "tested_failure_tolerance_share_pct": 25.0,
        },
        {
            "node_id": "n2",
            "population_weight": 240.0,
            "tested_failure_tolerance_share_pct": 100.0,
        },
    ]
    result = make_redundancy_geojson(graph, rows, "EPSG:32646")
    assert len(result["features"]) == 1
    feature = result["features"][0]
    assert feature["geometry"]["type"] == "Point"
    assert feature["properties"]["node_id"] == "n1"
    assert feature["properties"]["tested_failure_tolerance_share_pct"] == 25.0
    assert len(feature["geometry"]["coordinates"]) == 2


def test_two_edge_disjoint_routes_to_any_healthcare_node():
    graph = nx.MultiDiGraph()
    graph.add_edge("origin", "a", key="oa", segment_key="oa")
    graph.add_edge("a", "clinic", key="ac", segment_key="ac")
    graph.add_edge("origin", "b", key="ob", segment_key="ob")
    graph.add_edge("b", "clinic", key="bc", segment_key="bc")
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic-id": "clinic"})
    assert edge_disjoint_route_count(capacity_graph, "origin", sink) == 2


def test_parallel_physical_segments_count_as_independent_routes():
    graph = nx.MultiDiGraph()
    graph.add_edge("origin", "clinic", key="segment-1", segment_key="segment-1")
    graph.add_edge("origin", "clinic", key="segment-2", segment_key="segment-2")
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic-id": "clinic"})
    assert capacity_graph["origin"]["clinic"]["capacity"] == 2
    assert edge_disjoint_route_count(capacity_graph, "origin", sink) == 2


def test_edge_disjoint_healthcare_routes_respect_one_way_direction():
    graph = nx.MultiDiGraph()
    graph.add_edge("clinic", "origin", key="one-way", segment_key="one-way")
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic-id": "clinic"})
    assert edge_disjoint_route_count(capacity_graph, "origin", sink) == 0


def test_single_directed_route_is_not_misreported_as_redundant():
    graph = nx.MultiDiGraph()
    graph.add_edge("origin", "mid", key="om", segment_key="om")
    graph.add_edge("mid", "clinic", key="mc", segment_key="mc")
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic-id": "clinic"})
    assert edge_disjoint_route_count(capacity_graph, "origin", sink) == 1


def test_edmonds_karp_reports_zero_for_disconnected_origin():
    graph = nx.MultiDiGraph()
    graph.add_edge("origin", "dead-end", key="od", segment_key="od")
    graph.add_edge("remote", "clinic", key="rc", segment_key="rc")
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic": "clinic"})
    assert edge_disjoint_route_count(capacity_graph, "origin", sink) == 0


def test_edmonds_karp_finds_the_shared_single_link_bottleneck():
    graph = nx.MultiDiGraph()
    graph.add_edge("origin", "north", key="on", segment_key="on")
    graph.add_edge("origin", "south", key="os", segment_key="os")
    graph.add_edge("north", "merge", key="nm", segment_key="nm")
    graph.add_edge("south", "merge", key="sm", segment_key="sm")
    graph.add_edge("merge", "clinic", key="bottleneck", segment_key="bottleneck")
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic": "clinic"})
    count, cut_keys, exact = edge_disjoint_route_analysis(capacity_graph, "origin", sink)
    assert count == 1
    assert cut_keys == ("bottleneck",)
    assert exact is True


def test_edmonds_karp_routes_to_two_distinct_healthcare_destinations():
    graph = nx.MultiDiGraph()
    graph.add_edge("origin", "north", key="on", segment_key="on")
    graph.add_edge("north", "clinic-a", key="na", segment_key="na")
    graph.add_edge("origin", "south", key="os", segment_key="os")
    graph.add_edge("south", "clinic-b", key="sb", segment_key="sb")
    capacity_graph, sink = build_road_capacity_graph(
        graph, {"clinic-a": "clinic-a", "clinic-b": "clinic-b"}
    )
    assert edge_disjoint_route_count(capacity_graph, "origin", sink) == 2


def test_bidirectional_physical_road_is_one_cut_capacity_not_two():
    graph = nx.MultiDiGraph()
    graph.add_edge("origin", "clinic", key="road", segment_key="physical-road")
    graph.add_edge("clinic", "origin", key="road", segment_key="physical-road")
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic": "clinic"})
    assert capacity_graph["origin"]["clinic"]["capacity"] == 1
    assert capacity_graph["clinic"]["origin"]["capacity"] == 1
    count, cut_keys, exact = edge_disjoint_route_analysis(capacity_graph, "origin", sink)
    assert count == 1
    assert cut_keys == ("physical-road",)
    assert exact is True


def test_all_reachable_population_origins_are_counted_and_single_route_path_load_is_weighted():
    graph = nx.MultiDiGraph()
    for index, node in enumerate(("o1", "o2", "a", "b", "c", "d", "merge", "clinic")):
        graph.add_node(node, x=500000.0 + index * 10, y=2600000.0)
    for source, target, key in (
        ("o1", "a", "o1-a"),
        ("o1", "b", "o1-b"),
        ("o2", "c", "o2-c"),
        ("o2", "d", "o2-d"),
        ("a", "merge", "a-merge"),
        ("b", "merge", "b-merge"),
        ("c", "merge", "c-merge"),
        ("d", "merge", "d-merge"),
        ("merge", "clinic", "cut-link"),
    ):
        graph.add_edge(source, target, key=key, segment_key=key, time_min=1.0, length_m=10.0)
    demand = {"o1": 10.0, "o2": 20.0, "clinic": 5.0}
    distances = {"o1": 2.0, "o2": 3.0, "clinic": 0.0}
    paths = {
        "o1": ["clinic", "merge", "a", "o1"],
        "o2": ["clinic", "merge", "c", "o2"],
        "clinic": ["clinic"],
    }
    summary, rows, geojson, path_loads = calculate_edge_disjoint_redundancy(
        graph, {"facility": "clinic"}, demand, distances, paths, "EPSG:32646"
    )
    assert summary["population_origins_tested"] == 3
    assert summary["population_weight_tested"] == pytest.approx(35.0)
    assert summary["single_edge_disjoint_route_origins"] == 2
    assert summary["population_weight_with_only_one_edge_disjoint_route"] == pytest.approx(30.0)
    assert summary["baseline_unreachable_population_origin_nodes_excluded"] == 0
    assert len(geojson["features"]) == 2
    assert summary["origins_with_exact_one_or_two_edge_minimum_cut_witness"] == 2
    assert all(
        row["minimum_cut_witness_segment_keys"] == ["cut-link"]
        for row in rows if row["node_id"] != "clinic"
    )
    cut_path_load = next(row for row in path_loads if row["segment_key"] == "cut-link")
    assert cut_path_load["single_route_origin_baseline_path_load_population"] == pytest.approx(30.0)
    assert {row["minimum_cut_witness_size"] for row in rows if row["node_id"] != "clinic"} == {1}


def test_redundancy_aware_criticality_score_has_no_arbitrary_component_weights():
    rows = [
        {
            "segment_key": "access",
            "criticality_rank": 1,
            "access_loss_population_minutes_penalty_60": 100.0,
            "population_newly_unreachable": 0.0,
            "single_route_origin_baseline_path_load_population": 0.0,
            "population_weighted_baseline_travel_time_min_on_link_path": 5.0,
            "baseline_path_load_population": 5.0,
        },
        {
            "segment_key": "single-cut",
            "criticality_rank": 2,
            "access_loss_population_minutes_penalty_60": 20.0,
            "population_newly_unreachable": 0.0,
            "single_route_origin_baseline_path_load_population": 90.0,
            "population_weighted_baseline_travel_time_min_on_link_path": 10.0,
            "baseline_path_load_population": 1.0,
        },
    ]
    summary = add_redundancy_aware_criticality_score(rows)
    assert summary["weights"].startswith("None.")
    assert summary["top_10_overlap_with_access_loss_only"] == 2
    assert rows[0]["segment_key"] == "single-cut"
    assert rows[0]["criticality_score_0_100"] == pytest.approx(100.0)
    assert rows[1]["criticality_score_0_100"] == pytest.approx(100.0)


def test_exact_two_edge_minimum_cut_witness_is_reported():
    graph = nx.MultiDiGraph()
    for u, v, key in (
        ("origin", "a", "oa"),
        ("origin", "b", "ob"),
        ("a", "clinic", "ac"),
        ("b", "clinic", "bc"),
    ):
        graph.add_edge(u, v, key=key, segment_key=key)
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic": "clinic"})
    count, cut_keys, exact = edge_disjoint_route_analysis(capacity_graph, "origin", sink)
    assert count == 2
    assert exact is True
    assert cut_keys is not None
    assert len(cut_keys) == 2
    assert set(cut_keys).issubset({"oa", "ob", "ac", "bc"})


def test_two_route_cutoff_does_not_claim_exact_count_when_three_routes_exist():
    graph = nx.MultiDiGraph()
    for branch in ("a", "b", "c"):
        graph.add_edge("origin", branch, key=f"o-{branch}", segment_key=f"o-{branch}")
        graph.add_edge(branch, "clinic", key=f"{branch}-c", segment_key=f"{branch}-c")
    capacity_graph, sink = build_road_capacity_graph(graph, {"clinic": "clinic"})
    count, cut_keys, exact = edge_disjoint_route_analysis(capacity_graph, "origin", sink)
    assert count == 2
    assert cut_keys is None
    assert exact is False
