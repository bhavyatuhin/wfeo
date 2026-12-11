# ruff: noqa: E501, I001
"""Cost-independent intervention screening for population-weighted healthcare access.

All connectors and speed improvements are hypothetical model scenarios. No proposed
alignment is an observed road, surveyed route, engineered design or feasibility claim.
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import networkx as nx
import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import LineString, mapping

from analyze_population_weighted_road_criticality import (
    OUTPUT as CRITICALITY_OUTPUT,
    ROOT,
    STUDIES,
    aggregate_demand,
    build_graph,
    build_road_capacity_graph,
    chosen_path_edges,
    edge_disjoint_route_analysis,
    evaluate_link,
    routes_to_healthcare,
    snap_facilities,
    wquantile,
)

OUTPUT = ROOT / "data/processed/healthcare_intervention_optimisation_v1"
MAX_CONNECTOR_LENGTH_M = 200.0
MAX_CONNECTOR_CANDIDATES = 2
CONNECTOR_BASE_SPEED_KMH = 20.0
CONNECTOR_SPEED_SENSITIVITY_KMH = (10.0, 20.0, 30.0)
ROAD_UPGRADE_FACTORS = (1.25, 1.5)
DISRUPTION_LINKS_TO_TEST = 5


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return result if math.isfinite(result) else default
    except (TypeError, ValueError):
        return default


def access_metrics(demand: dict[str, float], distances: dict[str, float]) -> dict[str, Any]:
    values = [(distances[node], pop) for node, pop in demand.items() if node in distances]
    reachable = sum(pop for _, pop in values)
    total = sum(demand.values())
    weighted = sum(time * pop for time, pop in values)
    times = [time for time, _ in values]
    weights = [pop for _, pop in values]
    return {
        "population_weight_on_graph_nodes": total,
        "population_with_directed_healthcare_route": reachable,
        "population_without_directed_healthcare_route": max(0.0, total - reachable),
        "reachable_share_pct_of_graph_node_population": 100 * reachable / total if total else None,
        "population_weighted_mean_travel_time_min_reachable_only": weighted / reachable if reachable else None,
        "population_weighted_median_travel_time_min": wquantile(times, weights, 0.5),
        "population_weighted_p90_travel_time_min": wquantile(times, weights, 0.9),
        "population_weighted_total_travel_time_person_min_reachable_only": weighted,
    }


def route_distribution_from_csv(
    rows: list[dict[str, str]], demand: dict[str, float], distances: dict[str, float]
) -> tuple[dict[str, Any], dict[str, str]]:
    statuses: dict[str, str] = {}
    weights: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        node = str(row["node_id"])
        status = row["route_redundancy_status"]
        route_count = as_float(row.get("edge_disjoint_paths_capped_at_2"), default=-1.0)
        if status == "single_edge_disjoint_route" and route_count != 1:
            raise ValueError(f"CSV route class/count mismatch for origin {node}: {status}/{route_count}")
        if status == "two_or_more_edge_disjoint_routes":
            if route_count != 2:
                raise ValueError(
                    f"CSV capped route count must be 2 for origin {node}; got {route_count}."
                )
            exact_value = str(row.get("minimum_cut_witness_is_exact", "")).strip().lower()
            if exact_value not in {"true", "false"}:
                raise ValueError(
                    f"CSV exact-min-cut flag is invalid for origin {node}: {exact_value!r}"
                )
            status = (
                "exactly_two_edge_disjoint_routes"
                if exact_value == "true" else "at_least_three_edge_disjoint_routes"
            )
        elif status != "single_edge_disjoint_route" and status != "co_located_with_healthcare_node":
            raise ValueError(f"Unknown baseline route redundancy status for origin {node}: {status}")
        statuses[node] = status
        weights[status] += as_float(row.get("population_weight"))
        counts[status] += 1
    expected_reachable = {node for node in demand if node in distances}
    if set(statuses) != expected_reachable:
        missing = sorted(expected_reachable - set(statuses))[:5]
        extra = sorted(set(statuses) - expected_reachable)[:5]
        raise ValueError(
            "Baseline route CSV must contain exactly the reachable demand nodes; "
            f"missing={missing}, extra={extra}."
        )
    unreachable = sum(pop for node, pop in demand.items() if node not in distances)
    counts["no_directed_route"] = sum(1 for node in demand if node not in distances)
    weights["no_directed_route"] = unreachable
    return {
        "origin_node_counts": dict(counts),
        "population_weight_by_route_class": dict(weights),
        "single_route_population_weight": weights.get("single_edge_disjoint_route", 0.0),
        "two_or_more_route_population_weight": (
            weights.get("exactly_two_edge_disjoint_routes", 0.0)
            + weights.get("at_least_three_edge_disjoint_routes", 0.0)
        ),
        "exactly_two_route_population_weight": weights.get("exactly_two_edge_disjoint_routes", 0.0),
        "three_or_more_route_population_weight": weights.get("at_least_three_edge_disjoint_routes", 0.0),
        "co_located_healthcare_population_weight": weights.get("co_located_with_healthcare_node", 0.0),
        "no_directed_route_population_weight": unreachable,
        "interpretation": "Counts are directed physical-road-edge-disjoint paths to mapped healthcare; route counts are capped at two with residual evidence distinguishing exactly two from at least three. Co-located demand is reported separately.",
    }, statuses


def route_distribution_after(
    graph: nx.MultiDiGraph,
    facility_nodes: dict[str, str],
    demand: dict[str, float],
    distances: dict[str, float],
) -> tuple[dict[str, Any], dict[str, str]]:
    capacity_graph, sink = build_road_capacity_graph(graph, facility_nodes)
    healthcare_nodes = set(facility_nodes.values())
    weights: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    statuses: dict[str, str] = {}
    for node in sorted(demand):
        if node in healthcare_nodes:
            status = "co_located_with_healthcare_node"
        elif node not in distances:
            status = "no_directed_route"
        else:
            flow, _witness, exact = edge_disjoint_route_analysis(
                capacity_graph, node, sink, cutoff=2
            )
            if flow < 1:
                raise ValueError(
                    f"Reachable origin {node} has zero physical-edge route after intervention."
                )
            if flow == 1:
                status = "single_edge_disjoint_route"
            elif exact:
                status = "exactly_two_edge_disjoint_routes"
            else:
                status = "at_least_three_edge_disjoint_routes"
        statuses[node] = status
        weights[status] += demand[node]
        counts[status] += 1
    return {
        "origin_node_counts": dict(counts),
        "population_weight_by_route_class": dict(weights),
        "single_route_population_weight": weights.get("single_edge_disjoint_route", 0.0),
        "two_or_more_route_population_weight": (
            weights.get("exactly_two_edge_disjoint_routes", 0.0)
            + weights.get("at_least_three_edge_disjoint_routes", 0.0)
        ),
        "exactly_two_route_population_weight": weights.get("exactly_two_edge_disjoint_routes", 0.0),
        "three_or_more_route_population_weight": weights.get("at_least_three_edge_disjoint_routes", 0.0),
        "co_located_healthcare_population_weight": weights.get("co_located_with_healthcare_node", 0.0),
        "no_directed_route_population_weight": weights.get("no_directed_route", 0.0),
        "interpretation": "Post-intervention directed physical-road-edge-disjoint routes to mapped healthcare; route counts capped at two with residual evidence distinguishing exactly two from at least three. Co-located demand is reported separately.",
    }, statuses


def candidate_connectors(
    graph: nx.MultiDiGraph,
    demand: dict[str, float],
    base_distances: dict[str, float],
    baseline_status: dict[str, str],
) -> list[dict[str, Any]]:
    """Suggest short chords between existing graph nodes, never merge endpoints."""
    anchors = sorted(
        node for node, status in baseline_status.items()
        if status in {
            "two_or_more_edge_disjoint_routes",
            "exactly_two_edge_disjoint_routes",
            "at_least_three_edge_disjoint_routes",
            "co_located_with_healthcare_node",
        }
    )
    if not anchors:
        return []
    anchor_xy = np.asarray([[graph.nodes[n]["x"], graph.nodes[n]["y"]] for n in anchors])
    tree = cKDTree(anchor_xy)
    candidates = []
    seen_pairs = set()
    for origin, population in demand.items():
        if origin in anchors:
            continue
        status = baseline_status.get(origin, "no_directed_route")
        if status not in {"single_edge_disjoint_route", "no_directed_route"}:
            continue
        point = [graph.nodes[origin]["x"], graph.nodes[origin]["y"]]
        nearby = tree.query_ball_point(point, MAX_CONNECTOR_LENGTH_M)
        eligible = []
        for idx in nearby:
            anchor = anchors[idx]
            if anchor == origin:
                continue
            length = math.dist(point, anchor_xy[idx])
            if length < 15.0 or length > MAX_CONNECTOR_LENGTH_M:
                continue
            if graph.has_edge(origin, anchor) or graph.has_edge(anchor, origin):
                continue
            pair = tuple(sorted((origin, anchor)))
            if pair in seen_pairs:
                continue
            eligible.append((length, anchor))
        if not eligible:
            continue
        length, anchor = min(eligible, key=lambda item: (item[0], item[1]))
        pair = tuple(sorted((origin, anchor)))
        seen_pairs.add(pair)
        candidates.append({
            "origin_node": origin,
            "anchor_node": anchor,
            "origin_population_weight": population,
            "origin_baseline_status": status,
            "anchor_baseline_status": baseline_status[anchor],
            "length_m": length,
            "candidate_id": f"connector:{origin}:{anchor}",
            "geometry_metric": LineString([point, anchor_xy[anchors.index(anchor)]]),
        })
    candidates.sort(key=lambda row: (
        -row["origin_population_weight"], row["length_m"],
        row["origin_node"], row["anchor_node"],
    ))
    return candidates[:MAX_CONNECTOR_CANDIDATES]


def add_connector(
    graph: nx.MultiDiGraph, candidate: dict[str, Any], speed_kmh: float,
    bidirectional: bool = True,
) -> nx.MultiDiGraph:
    result = graph.copy()
    u, v = candidate["origin_node"], candidate["anchor_node"]
    key = candidate["candidate_id"]
    length = float(candidate["length_m"])
    attrs = {
        "segment_key": key, "frontend_edge_key": key, "way_id": key,
        "u": u, "v": v, "length_m": length, "speed_kmh": speed_kmh,
        "speed_source": "hypothetical_connector_assumption",
        "time_min": length / (speed_kmh * 1000 / 60),
        "highway": "proposed_connector", "name": "Hypothetical network connection",
        "direction": "both" if bidirectional else "forward",
    }
    result.add_edge(u, v, key=key, **attrs)
    if bidirectional:
        result.add_edge(v, u, key=key, **attrs)
    return result


def improve_existing_link(
    graph: nx.MultiDiGraph, segment_key: str, factor: float
) -> nx.MultiDiGraph:
    result = graph.copy()
    updated = 0
    for _u, _v, _key, data in result.edges(keys=True, data=True):
        if data.get("segment_key") != segment_key:
            continue
        if data.get("speed_source") != "road_class_assumption":
            raise ValueError("Only road-class-assumed speeds may be uplifted; explicit OSM maxspeed is held fixed.")
        data["speed_kmh"] *= factor
        data["time_min"] = data["length_m"] / (data["speed_kmh"] * 1000 / 60)
        data["speed_source"] = "hypothetical_speed_improvement"
        updated += 1
    if not updated:
        raise ValueError(f"No directed edge found for existing segment {segment_key}.")
    return result


def origin_benefits(
    demand: dict[str, float], base_distances: dict[str, float],
    after_distances: dict[str, float], base_status: dict[str, str],
    after_status: dict[str, str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows = []
    improved_values, improved_weights = [], []
    benefited_population = newly_reachable = route_upgraded = single_to_multi = 0.0
    weighted_time_saved = 0.0
    for node, population in demand.items():
        before = base_distances.get(node)
        after = after_distances.get(node)
        newly = before is None and after is not None
        change = (before - after) if before is not None and after is not None else None
        before_status = base_status.get(node, "no_directed_route")
        after_route_status = after_status.get(node, "no_directed_route")
        before_rank = {
            "no_directed_route": 0,
            "single_edge_disjoint_route": 1,
            "two_or_more_edge_disjoint_routes": 2,
            "exactly_two_edge_disjoint_routes": 2,
            "at_least_three_edge_disjoint_routes": 3,
            "co_located_with_healthcare_node": 4,
        }.get(before_status, 0)
        after_rank = {
            "no_directed_route": 0,
            "single_edge_disjoint_route": 1,
            "two_or_more_edge_disjoint_routes": 2,
            "exactly_two_edge_disjoint_routes": 2,
            "at_least_three_edge_disjoint_routes": 3,
            "co_located_with_healthcare_node": 4,
        }.get(after_route_status, 0)
        route_improved = after_rank > before_rank
        benefited = newly or route_improved or (change is not None and change > 1e-9)
        if benefited:
            benefited_population += population
        if change is not None and change > 1e-9:
            improved_values.append(float(change))
            improved_weights.append(population)
        if newly:
            newly_reachable += population
        if route_improved:
            route_upgraded += population
        if before_status == "single_edge_disjoint_route" and after_rank >= 2:
            single_to_multi += population
        if before is not None and after is not None:
            weighted_time_saved += population * (before - after)
        rows.append({
            "node_id": node, "population_weight": population,
            "baseline_travel_time_min": before, "intervention_travel_time_min": after,
            "travel_time_reduction_min": change,
            "newly_reachable": newly, "benefited": benefited,
            "baseline_route_class": before_status, "intervention_route_class": after_route_status,
            "route_availability_improved": route_improved,
        })
    summary = {
        "population_weight_benefiting_with_new_route_or_faster_access": benefited_population,
        "population_weight_newly_reachable": newly_reachable,
        "population_weight_with_improved_route_availability": route_upgraded,
        "population_weight_upgraded_from_one_to_two_or_more_routes": single_to_multi,
        "population_weighted_time_saved_person_minutes_comparable_reachable_origins": weighted_time_saved,
        "population_weighted_mean_time_reduction_min_among_comparable_improved_origins": (
            sum(v * w for v, w in zip(improved_values, improved_weights, strict=True))
            / sum(improved_weights) if improved_weights else 0.0
        ),
        "population_weighted_p50_time_reduction_min_among_comparable_improved_origins": wquantile(
            improved_values, improved_weights, 0.5
        ),
        "population_weighted_p90_time_reduction_min_among_comparable_improved_origins": wquantile(
            improved_values, improved_weights, 0.9
        ),
        "benefiting_origin_node_count": sum(1 for row in rows if row["benefited"]),
        "comparable_improved_origin_node_count": len(improved_values),
    }
    return rows, summary


def pareto_priority(scenarios: list[dict[str, Any]]) -> None:
    dimensions = (
        "population_weight_newly_reachable",
        "population_weight_upgraded_from_one_to_two_or_more_routes",
        "population_weighted_time_saved_person_minutes_comparable_reachable_origins",
        "reduction_in_top_link_disruption_access_loss_person_minutes",
        "reduction_in_top_link_disruption_newly_unreachable_population",
    )
    remaining = [
        item for item in scenarios
        if any(as_float(item["benefits"].get(key)) > 0 for key in dimensions)
    ]
    no_benefit = [item for item in scenarios if item not in remaining]
    for item in no_benefit:
        item["pareto_priority_tier"] = None
        item["pareto_benefit_dimensions"] = list(dimensions)
        item["benefit_status"] = "no_measurable_benefit_on_screened_metrics"
    front = 1
    while remaining:
        current = []
        for candidate in remaining:
            a = [as_float(candidate["benefits"].get(key)) for key in dimensions]
            dominated = False
            for other in remaining:
                if other is candidate:
                    continue
                b = [as_float(other["benefits"].get(key)) for key in dimensions]
                if all(y >= x for x, y in zip(a, b, strict=True)) and any(
                    y > x for x, y in zip(a, b, strict=True)
                ):
                    dominated = True
                    break
            if not dominated:
                current.append(candidate)
        for item in current:
            item["pareto_priority_tier"] = front
            item["pareto_benefit_dimensions"] = list(dimensions)
            item["benefit_status"] = "measurable_benefit"
        current_ids = {item["scenario_id"] for item in current}
        remaining = [item for item in remaining if item["scenario_id"] not in current_ids]
        front += 1
    scenarios.sort(key=lambda item: (
        item["pareto_priority_tier"] is None,
        item["pareto_priority_tier"] or math.inf,
        -as_float(item["benefits"].get("population_weight_newly_reachable")),
        -as_float(item["benefits"].get("population_weight_upgraded_from_one_to_two_or_more_routes")),
        -as_float(item["benefits"].get("reduction_in_top_link_disruption_access_loss_person_minutes")),
        -as_float(item["benefits"].get("reduction_in_top_link_disruption_newly_unreachable_population")),
        -as_float(item["benefits"].get("population_weighted_time_saved_person_minutes_comparable_reachable_origins")),
        item["scenario_id"],
    ))
    for rank, item in enumerate(scenarios, 1):
        item["cost_independent_priority_rank"] = rank


def feature_collection(features: list[dict[str, Any]], name: str) -> dict[str, Any]:
    return {"type": "FeatureCollection", "name": name, "features": features}


def path_geometry_wgs84(
    graph: nx.MultiDiGraph, roads_wgs84: gpd.GeoDataFrame, nodes: list[str],
    metric_crs: str,
) -> LineString:
    transformer = Transformer.from_crs(metric_crs, "EPSG:4326", always_xy=True)
    coordinates: list[tuple[float, float]] = []
    for u, v in zip(nodes[:-1], nodes[1:], strict=True):
        options = graph.get_edge_data(u, v, default={})
        if not options:
            raise ValueError(f"Missing directed path edge {u}->{v} in intervention graph.")
        edge = min(options.values(), key=lambda item: (item["time_min"], item["segment_key"]))
        if "feature_index" in edge:
            geometry = roads_wgs84.loc[int(edge["feature_index"])].geometry
            part = list(geometry.coords)
            if str(edge["u"]) != u or str(edge["v"]) != v:
                part.reverse()
        else:
            part = [
                transformer.transform(graph.nodes[u]["x"], graph.nodes[u]["y"]),
                transformer.transform(graph.nodes[v]["x"], graph.nodes[v]["y"]),
            ]
        if coordinates and part and coordinates[-1] == tuple(part[0]):
            coordinates.extend(tuple(point) for point in part[1:])
        else:
            coordinates.extend(tuple(point) for point in part)
    if len(coordinates) < 2:
        raise ValueError("Alternative route geometry contains fewer than two coordinates.")
    return LineString(coordinates)


def run_study(study_id: str, cfg: dict[str, str]) -> dict[str, Any]:
    source = {key: ROOT / value for key, value in cfg.items() if key != "crs"}
    roads = gpd.read_file(source["roads"])
    roads_wgs84 = roads.to_crs("EPSG:4326")
    facilities = gpd.read_file(source["facilities"])
    cells = json.loads(source["cells"].read_text(encoding="utf-8"))["cells"]
    criticality = json.loads((CRITICALITY_OUTPUT / f"{study_id}_criticality_summary.json").read_text(encoding="utf-8"))
    baseline_edge_rows = read_csv(CRITICALITY_OUTPUT / f"{study_id}_population_edge_redundancy.csv")
    graph, graph_meta, _ = build_graph(roads, cfg["crs"])
    facility_nodes, _facility_records = snap_facilities(facilities, graph, cfg["crs"])
    demand, excluded = aggregate_demand(cells, graph)
    base_distances, base_paths = routes_to_healthcare(graph)
    baseline_access = access_metrics(demand, base_distances)
    baseline_routes, baseline_status = route_distribution_from_csv(
        baseline_edge_rows, demand, base_distances
    )
    top_links = criticality["critical_links"][:DISRUPTION_LINKS_TO_TEST]
    baseline_disruptions = []
    for link in top_links:
        impact, _ = evaluate_link(
            graph, link["segment_key"], demand, base_distances, base_paths
        )
        baseline_disruptions.append({
            "segment_key": link["segment_key"],
            "baseline_access_loss_person_minutes": impact["access_loss_population_minutes_penalty_60"],
            "baseline_newly_unreachable_population": impact["population_newly_unreachable"],
        })
    baseline_loss = sum(row["baseline_access_loss_person_minutes"] for row in baseline_disruptions)
    baseline_unreachable = sum(row["baseline_newly_unreachable_population"] for row in baseline_disruptions)

    scenarios: list[dict[str, Any]] = []
    origin_exports: list[dict[str, Any]] = []
    disruption_exports: list[dict[str, Any]] = []
    priority_features: list[dict[str, Any]] = []
    alternative_route_features: list[dict[str, Any]] = []
    benefit_origin_features: list[dict[str, Any]] = []
    connector_candidates = candidate_connectors(graph, demand, base_distances, baseline_status)

    def evaluate_scenario(
        scenario_id: str, intervention_type: str, assumptions: dict[str, Any],
        scenario_graph: nx.MultiDiGraph,
        after_route_data: tuple[dict[str, Any], dict[str, str]] | None,
        connector: dict[str, Any] | None = None, existing_link: dict[str, Any] | None = None,
    ) -> None:
        after_distances, after_paths = routes_to_healthcare(scenario_graph)
        after_access = access_metrics(demand, after_distances)
        if after_route_data is None:
            after_routes = baseline_routes
            after_status_map = baseline_status
        else:
            after_routes, after_status_map = after_route_data
        per_origin, benefit = origin_benefits(
            demand, base_distances, after_distances, baseline_status, after_status_map
        )
        for row in per_origin:
            origin_exports.append({"scenario_id": scenario_id, **row})
        for row in per_origin:
            if row["benefited"] or row["route_availability_improved"]:
                node_data = graph.nodes[row["node_id"]]
                benefit_origin_features.append({
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": list(
                        Transformer.from_crs(cfg["crs"], "EPSG:4326", always_xy=True).transform(
                            node_data["x"], node_data["y"]
                        )
                    )},
                    "properties": {"scenario_id": scenario_id, **row},
                })
        scenario_disruptions = []
        for link in top_links:
            impact, _ = evaluate_link(
                scenario_graph, link["segment_key"], demand, after_distances, after_paths
            )
            result = {
                "scenario_id": scenario_id, "segment_key": link["segment_key"],
                "baseline_access_loss_person_minutes": next(
                    item["baseline_access_loss_person_minutes"] for item in baseline_disruptions
                    if item["segment_key"] == link["segment_key"]
                ),
                "intervention_access_loss_person_minutes": impact["access_loss_population_minutes_penalty_60"],
                "reduction_in_access_loss_person_minutes": (
                    next(item["baseline_access_loss_person_minutes"] for item in baseline_disruptions
                         if item["segment_key"] == link["segment_key"])
                    - impact["access_loss_population_minutes_penalty_60"]
                ),
                "baseline_newly_unreachable_population": next(
                    item["baseline_newly_unreachable_population"] for item in baseline_disruptions
                    if item["segment_key"] == link["segment_key"]
                ),
                "intervention_newly_unreachable_population": impact["population_newly_unreachable"],
            }
            result["reduction_in_newly_unreachable_population"] = (
                result["baseline_newly_unreachable_population"]
                - result["intervention_newly_unreachable_population"]
            )
            scenario_disruptions.append(result)
            disruption_exports.append(result)
        loss_after = sum(row["intervention_access_loss_person_minutes"] for row in scenario_disruptions)
        unreachable_after = sum(row["intervention_newly_unreachable_population"] for row in scenario_disruptions)
        benefit["reduction_in_top_link_disruption_access_loss_person_minutes"] = baseline_loss - loss_after
        benefit["reduction_in_top_link_disruption_newly_unreachable_population"] = baseline_unreachable - unreachable_after
        benefit["baseline_population_weighted_mean_travel_time_min"] = baseline_access["population_weighted_mean_travel_time_min_reachable_only"]
        benefit["intervention_population_weighted_mean_travel_time_min"] = after_access["population_weighted_mean_travel_time_min_reachable_only"]
        benefit["change_in_population_weighted_mean_travel_time_min"] = (
            after_access["population_weighted_mean_travel_time_min_reachable_only"]
            - baseline_access["population_weighted_mean_travel_time_min_reachable_only"]
            if after_access["population_weighted_mean_travel_time_min_reachable_only"] is not None
            and baseline_access["population_weighted_mean_travel_time_min_reachable_only"] is not None
            else None
        )
        benefit["change_in_reachable_population_weight"] = (
            after_access["population_with_directed_healthcare_route"]
            - baseline_access["population_with_directed_healthcare_route"]
        )
        benefit["population_weighted_p50_time_reduction_min"] = None
        benefit["population_weighted_p90_time_reduction_min"] = None
        scenario = {
            "scenario_id": scenario_id, "intervention_type": intervention_type,
            "assumptions": assumptions, "baseline_access": baseline_access,
            "intervention_access": after_access, "baseline_route_distribution": baseline_routes,
            "intervention_route_distribution": after_routes, "benefits": benefit,
            "top_link_disruption_stress_test": scenario_disruptions,
            "screened_critical_links_tested": len(top_links),
            "hypothetical": True,
            "feasibility_status": "Not assessed; requires field, land, traffic, drainage and engineering verification.",
        }
        scenarios.append(scenario)
        if connector:
            metric = connector["geometry_metric"]
            transformer = Transformer.from_crs(cfg["crs"], "EPSG:4326", always_xy=True)
            coordinates = [transformer.transform(x, y) for x, y in metric.coords]
            priority_features.append({
                "type": "Feature", "geometry": mapping(LineString(coordinates)),
                "properties": {
                    "scenario_id": scenario_id, "intervention_type": intervention_type,
                    "hypothetical": True, "length_m": connector["length_m"],
                    "origin_node": connector["origin_node"], "anchor_node": connector["anchor_node"],
                    "origin_population_weight": connector["origin_population_weight"],
                    "benefit_population_weight": benefit["population_weight_benefiting_with_new_route_or_faster_access"],
                    "route_upgraded_population_weight": benefit["population_weight_upgraded_from_one_to_two_or_more_routes"],
                    "travel_time_saved_person_minutes": benefit["population_weighted_time_saved_person_minutes_comparable_reachable_origins"],
                    "note": "Straight-line modelled candidate between existing OSM graph nodes; not an observed road alignment or engineered proposal.",
                },
            })
            upgraded_nodes = [
                row for row in per_origin
                if row["baseline_route_class"] == "single_edge_disjoint_route"
                and row["intervention_route_class"] in {
                    "exactly_two_edge_disjoint_routes", "at_least_three_edge_disjoint_routes"
                }
            ]
            # Show up to 20 population-weighted alternative routes, each avoiding
            # the origin's baseline fastest-path physical road segments.
            for origin in sorted(upgraded_nodes, key=lambda row: (-row["population_weight"], row["node_id"]))[:20]:
                node = origin["node_id"]
                old_path = base_paths.get(node)
                if not old_path:
                    continue
                excluded_segments = {
                    edge["segment_key"] for edge in chosen_path_edges(graph, old_path)
                }
                alt_graph = scenario_graph.copy()
                remove = [
                    (u, v, key) for u, v, key, data in alt_graph.edges(keys=True, data=True)
                    if data.get("segment_key") in excluded_segments
                ]
                alt_graph.remove_edges_from(remove)
                alt_dist, alt_paths = routes_to_healthcare(alt_graph)
                if node not in alt_paths:
                    continue
                route_nodes = list(reversed(alt_paths[node]))
                route_geometry = path_geometry_wgs84(
                    alt_graph, roads_wgs84, route_nodes, cfg["crs"]
                )
                alternative_route_features.append({
                    "type": "Feature", "geometry": mapping(route_geometry),
                    "properties": {
                        "scenario_id": scenario_id, "origin_node": node,
                        "population_weight": origin["population_weight"],
                        "route_time_min": alt_dist[node],
                        "route_type": "Modelled alternative route avoiding baseline fastest-path road segments",
                        "not_observed": True,
                    },
                })
        elif existing_link:
            edge_data = next(
                data for _u, _v, _key, data in graph.edges(keys=True, data=True)
                if data.get("segment_key") == existing_link["segment_key"]
            )
            priority_features.append({
                "type": "Feature",
                "geometry": mapping(roads_wgs84.loc[int(edge_data["feature_index"])].geometry),
                "properties": {
                    "scenario_id": scenario_id, "intervention_type": intervention_type,
                    "hypothetical": True, "segment_key": existing_link["segment_key"],
                    "length_m": edge_data["length_m"],
                    "speed_improvement_factor": assumptions["speed_improvement_factor"],
                    "benefit_population_weight": benefit[
                        "population_weight_benefiting_with_new_route_or_faster_access"
                    ],
                    "route_upgraded_population_weight": benefit[
                        "population_weight_upgraded_from_one_to_two_or_more_routes"
                    ],
                    "travel_time_saved_person_minutes": benefit[
                        "population_weighted_time_saved_person_minutes_comparable_reachable_origins"
                    ],
                    "reduction_in_disruption_access_loss_person_minutes": benefit[
                        "reduction_in_top_link_disruption_access_loss_person_minutes"
                    ],
                    "note": "Assumed operating-speed improvement on an existing mapped road link; not a measured speed change.",
                },
            })

    for candidate in connector_candidates:
        scenario_id = candidate["candidate_id"]
        scenario_graph = add_connector(graph, candidate, CONNECTOR_BASE_SPEED_KMH, True)
        post_distances, _ = routes_to_healthcare(scenario_graph)
        post_routes, post_status = route_distribution_after(
            scenario_graph, facility_nodes, demand, post_distances
        )
        evaluate_scenario(
            scenario_id, "hypothetical_bidirectional_connector",
            {
                "origin_node": candidate["origin_node"],
                "anchor_node": candidate["anchor_node"],
                "connector_length_m": candidate["length_m"],
                "assumed_speed_kmh": CONNECTOR_BASE_SPEED_KMH,
                "directionality": "bidirectional model assumption",
                "candidate_endpoints_are_existing_osm_graph_nodes": True,
                "straight_line_alignment_only": True,
                "max_candidate_length_m": MAX_CONNECTOR_LENGTH_M,
                "origin_baseline_route_status": candidate["origin_baseline_status"],
                "anchor_baseline_route_status": candidate["anchor_baseline_status"],
            },
            scenario_graph, (post_routes, post_status), connector=candidate,
        )

    # Existing-link improvements are limited to untagged road-class speed assumptions.
    eligible = [
        row for row in criticality["critical_links"]
        if row.get("speed_source") == "road_class_assumption"
    ][:3]
    for link in eligible:
        factor = ROAD_UPGRADE_FACTORS[0]
        improved = improve_existing_link(graph, link["segment_key"], factor)
        evaluate_scenario(
            f"speed-upgrade:{link['segment_key']}", "hypothetical_existing_link_speed_improvement",
            {
                "segment_key": link["segment_key"], "speed_improvement_factor": factor,
                "applies_only_to_road_class_assumed_speed": True,
                "explicit_osm_maxspeed_held_fixed": True,
                "route_topology_unchanged": True,
            },
            improved, None, existing_link=link,
        )
    pareto_priority(scenarios)

    # Sensitivity: connector free-flow speeds and directionality. Population weights
    # are also perturbed uniformly ±10%; normalized metrics remain invariant while
    # person-weighted absolute benefits scale linearly.
    connector_sensitivity = []
    for candidate in connector_candidates:
        entries = []
        for speed in CONNECTOR_SPEED_SENSITIVITY_KMH:
            scenario_graph = add_connector(graph, candidate, speed, True)
            distances, _ = routes_to_healthcare(scenario_graph)
            metrics = access_metrics(demand, distances)
            entries.append({
                "assumed_connector_speed_kmh": speed,
                "population_weighted_mean_travel_time_min": metrics["population_weighted_mean_travel_time_min_reachable_only"],
                "population_with_directed_healthcare_route": metrics["population_with_directed_healthcare_route"],
            })
        one_way_result = None
        if candidate is connector_candidates[0]:
            one_way_graph = add_connector(graph, candidate, CONNECTOR_BASE_SPEED_KMH, False)
            one_way_distances, _ = routes_to_healthcare(one_way_graph)
            one_way_routes, _ = route_distribution_after(
                one_way_graph, facility_nodes, demand, one_way_distances
            )
            one_way_result = {
                "population_weighted_mean_travel_time_min": access_metrics(demand, one_way_distances)["population_weighted_mean_travel_time_min_reachable_only"],
                "route_distribution": one_way_routes,
            }
        connector_sensitivity.append({
            "candidate_id": candidate["candidate_id"],
            "speed_assumptions": entries,
            "one_way_origin_to_anchor_scenario": one_way_result,
            "candidate_length_thresholds_m": {
                str(threshold): candidate["length_m"] <= threshold
                for threshold in (100, 150, 200)
            },
        })

    # Road upgrade speed-factor sensitivity on each selected eligible link.
    road_sensitivity = []
    for link in eligible:
        results = []
        for factor in (1.1, 1.25, 1.5):
            improved = improve_existing_link(graph, link["segment_key"], factor)
            distances, _ = routes_to_healthcare(improved)
            results.append({
                "speed_improvement_factor": factor,
                "population_weighted_mean_travel_time_min": access_metrics(demand, distances)["population_weighted_mean_travel_time_min_reachable_only"],
            })
        road_sensitivity.append({"segment_key": link["segment_key"], "assumed_speed_improvement": results})

    return {
        "schema_version": 1, "analysis_version": "healthcare-intervention-optimisation-v1",
        "study_id": study_id, "study_area": criticality["study_area"],
        "generated_utc": datetime.now(UTC).isoformat(),
        "baseline_access": baseline_access, "baseline_route_distribution": baseline_routes,
        "baseline_modelled_population_weight_not_on_graph_nodes": excluded,
        "baseline_critical_link_disruption_stress_test": baseline_disruptions,
        "interventions": scenarios,
        "connector_sensitivity": connector_sensitivity,
        "existing_link_speed_sensitivity": road_sensitivity,
        "population_weight_sensitivity": {
            "uniform_weight_multipliers": [0.9, 1.0, 1.1],
            "normalized_weighted_means_and_population_shares_invariant": True,
            "absolute_population_weighted_benefits_scale_linearly": True,
            "note": "Uniform scaling is an arithmetic sensitivity, not a spatial uncertainty model for WorldPop allocation."
        },
        "ranking_method": {
            "method": "Non-compensatory Pareto-front ranking over newly reachable population, population upgraded from one to two-or-more edge-disjoint routes, comparable reachable-origin person-minutes saved, and reduction in top-link disruption loss and newly unreachable population.",
            "additive_weights": None,
            "construction_costs": "Not available; no cost-effectiveness or benefit-cost claim is made.",
            "engineering_feasibility": "Not assessed; all candidate alignments require field, land, traffic, drainage and engineering verification."
        },
        "limitations": [
            "WorldPop values are modelled demand weights, not verified census counts or household locations.",
            "OSM healthcare features are mapped locations, not a complete verified inventory and do not encode facility capacity or clinical suitability.",
            "Free-flow travel times use road-class assumptions and OSM maxspeed tags, not observed journey or emergency-response times.",
            "Proposed connectors are straight-line hypothetical links between existing OSM graph nodes. They are not observed roads, surveyed alignments, land-access permissions or engineering designs.",
            "A geometric candidate may cross buildings, waterways, private land, protected areas or unsuitable terrain; no engineering, land, drainage or cost feasibility is inferred.",
            "A connector does not merge endpoints or repair the underlying OSM topology; it adds a separately identified hypothetical physical link for scenario comparison only.",
            "Road speed improvements apply only to links with assumed road-class speeds; explicit OSM maxspeed values are not uplifted.",
            "Disruption comparisons cover only the five highest-ranked screened baseline links; these are individual hypothetical failures and are non-additive.",
            "Edge-disjoint routes are topological physical-road-segment alternatives, not independent corridors against shared junction, bridge, hazard, congestion or facility failures.",
            "Disconnected graph components or population snaps do not prove real communities are isolated.",
            "Population weights outside the routable graph remain separate and are not assumed safe or reachable."
        ],
        "input_provenance": criticality["provenance"],
        "network": graph_meta,
        "candidate_connector_count": len(connector_candidates),
        "intervention_count": len(scenarios),
        "origin_benefit_rows": origin_exports,
        "disruption_comparison_rows": disruption_exports,
        "priority_geojson": feature_collection(priority_features, f"{study_id}_intervention_priorities"),
        "alternative_route_geojson": feature_collection(alternative_route_features, f"{study_id}_modelled_alternative_routes"),
        "benefit_origin_geojson": feature_collection(benefit_origin_features, f"{study_id}_intervention_benefit_origins"),
    }


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    summaries = {}
    for study_id, cfg in STUDIES.items():
        summary = run_study(study_id, cfg)
        summaries[study_id] = {
            key: value for key, value in summary.items()
            if key not in {"origin_benefit_rows", "disruption_comparison_rows", "priority_geojson", "alternative_route_geojson", "benefit_origin_geojson"}
        }
        (OUTPUT / f"{study_id}_intervention_summary.json").write_text(
            json.dumps(summaries[study_id], indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        with (OUTPUT / f"{study_id}_intervention_scenarios.csv").open("w", encoding="utf-8", newline="") as stream:
            fields = [
                "cost_independent_priority_rank", "pareto_priority_tier", "scenario_id",
                "intervention_type", "benefit_status",
                "population_weight_benefiting_with_new_route_or_faster_access",
                "population_weight_newly_reachable", "population_weight_with_improved_route_availability",
                "population_weight_upgraded_from_one_to_two_or_more_routes",
                "population_weighted_time_saved_person_minutes_comparable_reachable_origins",
                "change_in_population_weighted_mean_travel_time_min",
                "baseline_population_weighted_mean_travel_time_min",
                "reduction_in_top_link_disruption_access_loss_person_minutes",
                "reduction_in_top_link_disruption_newly_unreachable_population",
                "baseline_single_route_population_weight", "intervention_single_route_population_weight",
                "baseline_exactly_two_route_population_weight", "intervention_exactly_two_route_population_weight",
                "baseline_three_or_more_route_population_weight", "intervention_three_or_more_route_population_weight",
                "baseline_no_directed_route_population_weight", "intervention_no_directed_route_population_weight",
                "population_weighted_mean_travel_time_min_reachable_only",
            ]
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for scenario in summary["interventions"]:
                row = {
                    "cost_independent_priority_rank": scenario["cost_independent_priority_rank"],
                    "pareto_priority_tier": scenario["pareto_priority_tier"],
                    "scenario_id": scenario["scenario_id"],
                    "intervention_type": scenario["intervention_type"],
                    "benefit_status": scenario["benefit_status"],
                    **scenario["benefits"],
                    "baseline_population_weighted_mean_travel_time_min": scenario["baseline_access"]["population_weighted_mean_travel_time_min_reachable_only"],
                    "baseline_single_route_population_weight": scenario["baseline_route_distribution"]["single_route_population_weight"],
                    "intervention_single_route_population_weight": scenario["intervention_route_distribution"]["single_route_population_weight"],
                    "baseline_exactly_two_route_population_weight": scenario["baseline_route_distribution"]["exactly_two_route_population_weight"],
                    "intervention_exactly_two_route_population_weight": scenario["intervention_route_distribution"]["exactly_two_route_population_weight"],
                    "baseline_three_or_more_route_population_weight": scenario["baseline_route_distribution"]["three_or_more_route_population_weight"],
                    "intervention_three_or_more_route_population_weight": scenario["intervention_route_distribution"]["three_or_more_route_population_weight"],
                    "baseline_no_directed_route_population_weight": scenario["baseline_route_distribution"]["no_directed_route_population_weight"],
                    "intervention_no_directed_route_population_weight": scenario["intervention_route_distribution"]["no_directed_route_population_weight"],
                    "population_weighted_mean_travel_time_min_reachable_only": scenario["intervention_access"]["population_weighted_mean_travel_time_min_reachable_only"],
                }
                writer.writerow({key: row.get(key) for key in fields})
        with (OUTPUT / f"{study_id}_intervention_origin_benefits.csv").open("w", encoding="utf-8", newline="") as stream:
            fields = ["scenario_id", "node_id", "population_weight", "baseline_travel_time_min", "intervention_travel_time_min", "travel_time_reduction_min", "newly_reachable", "benefited", "baseline_route_class", "intervention_route_class", "route_availability_improved"]
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(summary["origin_benefit_rows"])
        with (OUTPUT / f"{study_id}_intervention_disruption_comparison.csv").open("w", encoding="utf-8", newline="") as stream:
            fields = ["scenario_id", "segment_key", "baseline_access_loss_person_minutes", "intervention_access_loss_person_minutes", "reduction_in_access_loss_person_minutes", "baseline_newly_unreachable_population", "intervention_newly_unreachable_population", "reduction_in_newly_unreachable_population"]
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(summary["disruption_comparison_rows"])
        for suffix, key in (
            ("intervention_priorities.geojson", "priority_geojson"),
            ("modelled_alternative_routes.geojson", "alternative_route_geojson"),
            ("intervention_benefit_origins.geojson", "benefit_origin_geojson"),
        ):
            (OUTPUT / f"{study_id}_{suffix}").write_text(
                json.dumps(summary[key], indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
    cross = {
        "schema_version": 1, "analysis_version": "healthcare-intervention-optimisation-v1",
        "generated_utc": datetime.now(UTC).isoformat(), "studies": summaries,
        "comparison_note": "Savar and Bhayli are separate case studies; cost-independent Pareto tiers are within-study and should not be interpreted as comparable construction value.",
    }
    (OUTPUT / "intervention_optimisation_summary.json").write_text(
        json.dumps(cross, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    report = [
        "# Healthcare-access intervention optimisation v1", "",
        "All interventions are hypothetical model scenarios. Proposed connector lines are straight-line candidates between existing OSM graph nodes, not observed roads or engineering designs. No construction costs or feasibility ratings are invented.", "",
    ]
    for _study_id, summary in summaries.items():
        report += [f"## {summary['study_area']}", ""]
        report.append(
            f"- Baseline reachable population weight: {summary['baseline_access']['population_with_directed_healthcare_route']:,.1f}; weighted mean travel time: {summary['baseline_access']['population_weighted_mean_travel_time_min_reachable_only']:.3f} min."
        )
        report.append(
            f"- Baseline single-route population weight: {summary['baseline_route_distribution']['single_route_population_weight']:,.1f}; 2+ route population weight: {summary['baseline_route_distribution']['two_or_more_route_population_weight']:,.1f}."
        )
        report.append(f"- Candidate connectors: {summary['candidate_connector_count']}; tested interventions: {summary['intervention_count']}.")
        for item in summary["interventions"][:5]:
            tier_label = (
                f"Pareto tier {item['pareto_priority_tier']}"
                if item["pareto_priority_tier"] is not None
                else "no measurable benefit on screened metrics"
            )
            report.append(
                f"- Priority {item['cost_independent_priority_rank']} ({tier_label}): {item['scenario_id']} — newly reachable {item['benefits']['population_weight_newly_reachable']:,.1f}; upgraded one-to-2+ route population {item['benefits']['population_weight_upgraded_from_one_to_two_or_more_routes']:,.1f}; comparable person-minutes saved {item['benefits']['population_weighted_time_saved_person_minutes_comparable_reachable_origins']:,.1f}."
            )
        report.append("")
    report += [
        "## Interpretation and limitations", "",
        "Pareto tiers avoid additive score weights but do not measure affordability, constructability or social acceptability. Uniform ±10% population-weight scaling is an arithmetic check, not a spatial uncertainty model. Speed and connector assumptions are uncalibrated. Each link failure is simulated independently. Modelled route availability is not proof of physical passability, hazard independence or healthcare service capacity.", "",
    ]
    (OUTPUT / "intervention_optimisation_report.md").write_text("\n".join(report), encoding="utf-8")
    print(json.dumps({
        study_id: {
            "candidate_connectors": summary["candidate_connector_count"],
            "interventions": summary["intervention_count"],
            "top_priority": summary["interventions"][0]["scenario_id"] if summary["interventions"] else None,
        }
        for study_id, summary in summaries.items()
    }, indent=2))


if __name__ == "__main__":
    main()
