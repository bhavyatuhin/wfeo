from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
import pytest
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from optimise_healthcare_access_interventions import (  # noqa: E402
    add_connector,
    candidate_connectors,
    improve_existing_link,
    origin_benefits,
    pareto_priority,
    path_geometry_wgs84,
    route_distribution_after,
    route_distribution_from_csv,
)


def add_road(graph, u, v, segment, *, speed_source="road_class_assumption"):
    graph.add_edge(
        u, v, key=segment, segment_key=segment, frontend_edge_key=segment,
        u=u, v=v, length_m=100.0, speed_kmh=20.0,
        time_min=0.3, speed_source=speed_source,
    )


def fixture_graph():
    graph = nx.MultiDiGraph()
    for node, x in {
        "O": (0.0, 0.0), "A": (100.0, 0.0), "B": (0.0, 100.0),
        "M": (100.0, 100.0), "H": (200.0, 0.0), "X": (400.0, 0.0),
    }.items():
        graph.add_node(node, x=x, y=0.0)
    # O has two directed edge-disjoint routes to H.
    add_road(graph, "O", "A", "oa")
    add_road(graph, "A", "H", "ah")
    add_road(graph, "O", "B", "ob")
    add_road(graph, "B", "H", "bh")
    # M has one route through a bottleneck.
    add_road(graph, "M", "H", "mh")
    # H is a healthcare destination; X is disconnected.
    graph.nodes["H"]["healthcare_source"] = True
    return graph


def test_directed_route_classes_include_one_two_three_plus_and_disconnected():
    graph = fixture_graph()
    # Add a third independent route from O.
    graph.add_node("C", x=50.0, y=200.0)
    add_road(graph, "O", "C", "oc")
    add_road(graph, "C", "H", "ch")
    distances, _ = __import__(
        "analyze_population_weighted_road_criticality"
    ).routes_to_healthcare(graph)
    distribution, statuses = route_distribution_after(
        graph, {"facility": "H"},
        {"O": 10.0, "A": 5.0, "M": 20.0, "H": 2.0, "X": 7.0},
        distances,
    )
    assert statuses["O"] == "at_least_three_edge_disjoint_routes"
    assert statuses["A"] == "single_edge_disjoint_route"
    assert statuses["M"] == "single_edge_disjoint_route"
    assert statuses["X"] == "no_directed_route"
    assert statuses["H"] == "co_located_with_healthcare_node"
    weights = distribution["population_weight_by_route_class"]
    assert weights["at_least_three_edge_disjoint_routes"] == pytest.approx(10.0)
    assert weights["single_edge_disjoint_route"] == pytest.approx(25.0)
    assert weights["no_directed_route"] == pytest.approx(7.0)


def test_exactly_two_edge_disjoint_paths_are_not_reported_as_three_plus():
    graph = fixture_graph()
    distances, _ = __import__(
        "analyze_population_weighted_road_criticality"
    ).routes_to_healthcare(graph)
    _, statuses = route_distribution_after(
        graph, {"facility": "H"}, {"O": 10.0}, distances
    )
    assert statuses["O"] == "exactly_two_edge_disjoint_routes"


def test_shared_downstream_bottleneck_prevents_false_redundancy():
    graph = nx.MultiDiGraph()
    for node in ("O", "A", "B", "M", "H"):
        graph.add_node(node, x=0.0, y=0.0)
    add_road(graph, "O", "A", "oa")
    add_road(graph, "A", "M", "am")
    add_road(graph, "O", "B", "ob")
    add_road(graph, "B", "M", "bm")
    add_road(graph, "M", "H", "mh")
    graph.nodes["H"]["healthcare_source"] = True
    distances, _ = __import__(
        "analyze_population_weighted_road_criticality"
    ).routes_to_healthcare(graph)
    _, statuses = route_distribution_after(
        graph, {"facility": "H"}, {"O": 11.0}, distances
    )
    assert statuses["O"] == "single_edge_disjoint_route"


def test_one_way_connector_respects_direction_and_does_not_add_reverse_arc():
    graph = fixture_graph()
    candidate = {
        "origin_node": "X", "anchor_node": "H", "length_m": 100.0,
        "candidate_id": "connector:X:H",
    }
    directed = add_connector(graph, candidate, 20.0, bidirectional=False)
    assert directed.has_edge("X", "H")
    assert not directed.has_edge("H", "X")
    assert not graph.has_edge("X", "H")


def test_candidate_screen_does_not_auto_join_nearby_or_already_connected_nodes():
    graph = nx.MultiDiGraph()
    for node, x in {"O": 0.0, "A": 100.0, "B": 50.0}.items():
        graph.add_node(node, x=x, y=0.0)
    add_road(graph, "A", "B", "existing")
    statuses = {
        "A": "two_or_more_edge_disjoint_routes",
        "B": "two_or_more_edge_disjoint_routes",
        "O": "single_edge_disjoint_route",
    }
    candidates = candidate_connectors(
        graph, {"O": 12.0}, {"O": 1.0}, statuses
    )
    assert len(candidates) == 1
    assert candidates[0]["origin_node"] == "O"
    assert candidates[0]["anchor_node"] in {"A", "B"}
    assert candidates[0]["length_m"] >= 15.0
    assert isinstance(candidates[0]["geometry_metric"], LineString)


def test_baseline_csv_route_count_coercion_distinguishes_exact_two_and_three_plus():
    rows = [
        {
            "node_id": "a", "population_weight": "10",
            "route_redundancy_status": "two_or_more_edge_disjoint_routes",
            "edge_disjoint_paths_capped_at_2": "2.0",
            "minimum_cut_witness_is_exact": "True",
        },
        {
            "node_id": "b", "population_weight": "20",
            "route_redundancy_status": "two_or_more_edge_disjoint_routes",
            "edge_disjoint_paths_capped_at_2": "2",
            "minimum_cut_witness_is_exact": "False",
        },
        {
            "node_id": "c", "population_weight": "30",
            "route_redundancy_status": "single_edge_disjoint_route",
            "edge_disjoint_paths_capped_at_2": "1",
            "minimum_cut_witness_is_exact": "True",
        },
        {
            "node_id": "e", "population_weight": "4",
            "route_redundancy_status": "co_located_with_healthcare_node",
            "edge_disjoint_paths_capped_at_2": "",
            "minimum_cut_witness_is_exact": "False",
        },
    ]
    distribution, status = route_distribution_from_csv(
        rows, {"a": 10, "b": 20, "c": 30, "d": 5, "e": 4},
        {"a": 1, "b": 1, "c": 1, "e": 0},
    )
    assert status == {
        "a": "exactly_two_edge_disjoint_routes",
        "b": "at_least_three_edge_disjoint_routes",
        "c": "single_edge_disjoint_route",
        "e": "co_located_with_healthcare_node",
    }
    weights = distribution["population_weight_by_route_class"]
    assert weights["exactly_two_edge_disjoint_routes"] == pytest.approx(10)
    assert weights["at_least_three_edge_disjoint_routes"] == pytest.approx(20)
    assert weights["no_directed_route"] == pytest.approx(5)
    assert weights["co_located_with_healthcare_node"] == pytest.approx(4)


def test_origin_benefits_separate_new_access_from_comparable_time_savings():
    rows, summary = origin_benefits(
        {"new": 10.0, "fast": 20.0, "same": 5.0},
        {"fast": 10.0, "same": 2.0},
        {"new": 5.0, "fast": 8.0, "same": 2.0},
        {"fast": "single_edge_disjoint_route", "same": "single_edge_disjoint_route"},
        {
            "new": "single_edge_disjoint_route",
            "fast": "exactly_two_edge_disjoint_routes",
            "same": "single_edge_disjoint_route",
        },
    )
    assert summary["population_weight_newly_reachable"] == pytest.approx(10.0)
    assert (
        summary["population_weight_upgraded_from_one_to_two_or_more_routes"]
        == pytest.approx(20.0)
    )
    assert (
        summary["population_weighted_time_saved_person_minutes_comparable_reachable_origins"]
        == pytest.approx(40.0)
    )
    assert (
        summary["population_weighted_mean_time_reduction_min_among_comparable_improved_origins"]
        == pytest.approx(2.0)
    )
    assert (
        summary["population_weighted_p50_time_reduction_min_among_comparable_improved_origins"]
        == pytest.approx(2.0)
    )
    assert (
        summary["population_weighted_p90_time_reduction_min_among_comparable_improved_origins"]
        == pytest.approx(2.0)
    )
    assert next(row for row in rows if row["node_id"] == "new")["travel_time_reduction_min"] is None


def test_pareto_priority_does_not_apply_additive_weights():
    scenarios = [
        {"scenario_id": "access", "benefits": {
            "population_weight_newly_reachable": 10,
            "population_weight_upgraded_from_one_to_two_or_more_routes": 0,
            "population_weighted_time_saved_person_minutes_comparable_reachable_origins": 50,
            "reduction_in_top_link_disruption_access_loss_person_minutes": 0,
            "reduction_in_top_link_disruption_newly_unreachable_population": 0,
        }},
        {"scenario_id": "redundancy", "benefits": {
            "population_weight_newly_reachable": 0,
            "population_weight_upgraded_from_one_to_two_or_more_routes": 100,
            "population_weighted_time_saved_person_minutes_comparable_reachable_origins": 0,
            "reduction_in_top_link_disruption_access_loss_person_minutes": 25,
            "reduction_in_top_link_disruption_newly_unreachable_population": 5,
        }},
        {"scenario_id": "dominated", "benefits": {
            "population_weight_newly_reachable": 0,
            "population_weight_upgraded_from_one_to_two_or_more_routes": 50,
            "population_weighted_time_saved_person_minutes_comparable_reachable_origins": 0,
            "reduction_in_top_link_disruption_access_loss_person_minutes": 10,
            "reduction_in_top_link_disruption_newly_unreachable_population": 1,
        }},
    ]
    pareto_priority(scenarios)
    tiers = {row["scenario_id"]: row["pareto_priority_tier"] for row in scenarios}
    assert tiers["access"] == 1
    assert tiers["redundancy"] == 1
    assert tiers["dominated"] == 2


def test_speed_improvement_changes_only_assumption_based_link_and_holds_osm_limit_fixed():
    graph = nx.MultiDiGraph()
    graph.add_node("a", x=0.0, y=0.0)
    graph.add_node("b", x=100.0, y=0.0)
    add_road(graph, "a", "b", "default")
    improved = improve_existing_link(graph, "default", 1.5)
    assert improved["a"]["b"]["default"]["speed_kmh"] == pytest.approx(30.0)
    assert improved["a"]["b"]["default"]["time_min"] == pytest.approx(0.2)
    add_road(graph, "a", "b", "explicit", speed_source="osm_maxspeed")
    with pytest.raises(ValueError, match="explicit OSM maxspeed"):
        improve_existing_link(graph, "explicit", 1.5)


def test_candidate_screen_does_not_arbitrarily_prioritise_unreachable_status_over_population():
    graph = nx.MultiDiGraph()
    for node, x in {"isolated": 0.0, "single": 40.0, "anchor": 100.0}.items():
        graph.add_node(node, x=x, y=0.0)
    statuses = {
        "single": "single_edge_disjoint_route",
        "anchor": "at_least_three_edge_disjoint_routes",
    }
    candidates = candidate_connectors(
        graph,
        {"single": 500.0, "isolated": 5.0},
        {"single": 1.0},
        statuses,
    )
    assert candidates[0]["origin_node"] == "single"
    assert candidates[0]["origin_population_weight"] == pytest.approx(500.0)
    assert candidates[1]["origin_node"] == "isolated"
    assert candidates[1]["origin_baseline_status"] == "no_directed_route"


def test_zero_benefit_scenario_is_not_promoted_to_a_pareto_tier():
    benefits = {
        "population_weight_newly_reachable": 0,
        "population_weight_upgraded_from_one_to_two_or_more_routes": 0,
        "population_weighted_time_saved_person_minutes_comparable_reachable_origins": 0,
        "reduction_in_top_link_disruption_access_loss_person_minutes": 0,
        "reduction_in_top_link_disruption_newly_unreachable_population": 0,
    }
    scenarios = [
        {"scenario_id": "no-benefit", "benefits": benefits.copy()},
        {"scenario_id": "benefit", "benefits": {
            **benefits, "population_weight_newly_reachable": 1
        }},
    ]
    pareto_priority(scenarios)
    by_id = {row["scenario_id"]: row for row in scenarios}
    assert by_id["benefit"]["pareto_priority_tier"] == 1
    assert by_id["no-benefit"]["pareto_priority_tier"] is None
    assert by_id["no-benefit"]["benefit_status"] == "no_measurable_benefit_on_screened_metrics"
    assert scenarios[-1]["scenario_id"] == "no-benefit"


def test_pareto_ranking_preserves_disruption_harm_tradeoffs():
    common = {
        "population_weight_newly_reachable": 0,
        "population_weight_upgraded_from_one_to_two_or_more_routes": 0,
        "population_weighted_time_saved_person_minutes_comparable_reachable_origins": 0,
        "reduction_in_top_link_disruption_newly_unreachable_population": 0,
    }
    scenarios = [
        {"scenario_id": "fast-access", "benefits": {
            **common,
            "population_weight_newly_reachable": 10,
            "reduction_in_top_link_disruption_access_loss_person_minutes": -100,
        }},
        {"scenario_id": "resilience", "benefits": {
            **common,
            "population_weight_newly_reachable": 5,
            "reduction_in_top_link_disruption_access_loss_person_minutes": 0,
        }},
    ]
    pareto_priority(scenarios)
    assert all(row["pareto_priority_tier"] == 1 for row in scenarios)


def test_route_count_csv_mismatch_fails_closed():
    rows = [{
        "node_id": "bad", "population_weight": "10",
        "route_redundancy_status": "two_or_more_edge_disjoint_routes",
        "edge_disjoint_paths_capped_at_2": "1.0",
        "minimum_cut_witness_is_exact": "False",
    }]
    with pytest.raises(ValueError, match="capped route count must be 2"):
        route_distribution_from_csv(rows, {"bad": 10.0}, {"bad": 1.0})


def test_unknown_exact_min_cut_csv_flag_fails_closed():
    rows = [{
        "node_id": "ambiguous", "population_weight": "10",
        "route_redundancy_status": "two_or_more_edge_disjoint_routes",
        "edge_disjoint_paths_capped_at_2": "2",
        "minimum_cut_witness_is_exact": "maybe",
    }]
    with pytest.raises(ValueError, match="exact-min-cut flag is invalid"):
        route_distribution_from_csv(rows, {"ambiguous": 10.0}, {"ambiguous": 1.0})


def test_unknown_route_redundancy_class_fails_closed():
    rows = [{
        "node_id": "ambiguous", "population_weight": "10",
        "route_redundancy_status": "unknown",
        "edge_disjoint_paths_capped_at_2": "1",
        "minimum_cut_witness_is_exact": "True",
    }]
    with pytest.raises(ValueError, match="Unknown baseline route redundancy status"):
        route_distribution_from_csv(rows, {"ambiguous": 10.0}, {"ambiguous": 1.0})


def test_baseline_route_csv_must_cover_exactly_all_reachable_demand_nodes():
    rows = [{
        "node_id": "a", "population_weight": "10",
        "route_redundancy_status": "single_edge_disjoint_route",
        "edge_disjoint_paths_capped_at_2": "1",
        "minimum_cut_witness_is_exact": "True",
    }]
    with pytest.raises(ValueError, match="exactly the reachable demand nodes"):
        route_distribution_from_csv(
            rows, {"a": 10.0, "b": 20.0}, {"a": 1.0, "b": 2.0}
        )


def test_alternative_route_geojson_uses_source_road_geometry_and_correct_direction():
    graph = nx.MultiDiGraph()
    graph.add_node("a", x=10.0, y=20.0)
    graph.add_node("b", x=50.0, y=20.0)
    graph.add_edge(
        "a", "b", key="road", segment_key="road",
        u="a", v="b", feature_index=0, time_min=1.0,
    )
    graph.add_edge(
        "b", "a", key="road-reverse", segment_key="road",
        u="a", v="b", feature_index=0, time_min=1.0,
    )
    roads = gpd.GeoDataFrame(
        {"source": ["osm-way"]},
        geometry=[LineString([(10.0, 20.0), (25.0, 22.0), (50.0, 20.0)])],
        crs="EPSG:4326",
    )
    forward = path_geometry_wgs84(graph, roads, ["a", "b"], "EPSG:4326")
    reverse = path_geometry_wgs84(graph, roads, ["b", "a"], "EPSG:4326")
    assert list(forward.coords) == [
        (10.0, 20.0), (25.0, 22.0), (50.0, 20.0)
    ]
    assert list(reverse.coords) == [
        (50.0, 20.0), (25.0, 22.0), (10.0, 20.0)
    ]


def test_proposed_connector_route_geometry_uses_traversal_direction():
    graph = nx.MultiDiGraph()
    graph.add_node("origin", x=10.0, y=20.0)
    graph.add_node("anchor", x=11.0, y=21.0)
    graph.add_edge(
        "origin", "anchor", key="connector", segment_key="connector",
        u="origin", v="anchor", time_min=1.0,
    )
    graph.add_edge(
        "anchor", "origin", key="connector-reverse", segment_key="connector",
        u="origin", v="anchor", time_min=1.0,
    )
    roads = gpd.GeoDataFrame({"unused": []}, geometry=[], crs="EPSG:4326")
    geometry = path_geometry_wgs84(
        graph, roads, ["anchor", "origin"], "EPSG:4326"
    )
    assert list(geometry.coords) == [(11.0, 21.0), (10.0, 20.0)]
