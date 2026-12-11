# ruff: noqa: E501
"""Population-weighted road criticality and healthcare-access resilience screening.

All link failures are hypothetical, independent, single-physical-link scenarios.
No flood observations, road closures, traffic conditions or facility capacity are inferred.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import defaultdict, deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import mapping

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/processed/population_weighted_road_criticality_v2"
MAX_CANDIDATES = 120
SENSITIVITY_CANDIDATES = 20
PENALTIES_MIN = (30.0, 60.0, 120.0)
SNAP_THRESHOLDS_M = (50.0, 100.0, 250.0)
MAX_NODE_SPREAD_M = 1.0
DEFAULT_SPEEDS = {
    "motorway": 90.0, "motorway_link": 60.0, "trunk": 70.0,
    "trunk_link": 50.0, "primary": 50.0, "primary_link": 40.0,
    "secondary": 40.0, "secondary_link": 30.0, "tertiary": 35.0,
    "tertiary_link": 25.0, "residential": 25.0, "living_street": 10.0,
    "service": 15.0, "unclassified": 25.0, "track": 15.0, "path": 5.0,
    "footway": 5.0,
}
STUDIES = {
    "savar": {
        "crs": "EPSG:32646",
        "roads": "data/processed/savar/transport_network/savar_roads_buffer_2km.geojson",
        "facilities": "data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson",
        "cells": "data/processed/savar/engineering/population_weighted_access_v1/population_cells.json",
        "metrics": "data/processed/savar/engineering/population_weighted_access_v1/population_access_metrics.json",
        "inventory": "data/processed/savar/transport_network/savar_osm_buffer_2km_inventory.json",
    },
    "bhayli": {
        "crs": "EPSG:32643",
        "roads": "data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson",
        "facilities": "data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities_buffer_2km.geojson",
        "cells": "data/processed/bhayli/engineering/population_weighted_access_v1/population_cells.json",
        "metrics": "data/processed/bhayli/engineering/population_weighted_access_v1/population_access_metrics.json",
        "inventory": "data/processed/bhayli/transport_network/bhayli_osm_buffer_2km_inventory.json",
    },
}


def missing(value: Any) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def norm_id(value: Any) -> str | None:
    if missing(value) or not str(value).strip():
        return None
    text = str(value).strip()
    try:
        number = float(text)
        if math.isfinite(number) and number.is_integer():
            return str(int(number))
    except ValueError:
        pass
    return text


def parse_maxspeed_kmh(value: Any) -> float | None:
    if missing(value):
        return None
    parts = value if isinstance(value, (list, tuple)) else re.split(r"[;|]", str(value))
    valid = []
    for part in parts:
        text = str(part).strip().lower()
        if not text or "@" in text:
            continue
        match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-z/]+)?", text)
        if not match:
            continue
        speed = float(match.group(1))
        unit = match.group(2) or "km/h"
        if unit in {"mph", "mi/h"}:
            speed *= 1.609344
        elif unit in {"knot", "knots", "kt"}:
            speed *= 1.852
        elif unit not in {"km/h", "kph", "kmh"}:
            continue
        if 0 < speed <= 200 and math.isfinite(speed):
            valid.append(speed)
    return min(valid) if valid else None


def tag_text(value: Any) -> str:
    return "" if missing(value) else str(value).strip().lower()


def access_is_routable(row: Any) -> bool:
    # The travel-time proxy represents motor-vehicle access. More-specific OSM tags
    # override broader access tags; unknown/restricted values are not assumed public.
    for key in ("motorcar", "motor_vehicle", "vehicle", "access"):
        value = tag_text(row.get(key))
        if value:
            return value in {"yes", "permissive", "destination", "designated", "official", "permit"}
    return True


def direction_for(
    oneway: Any, junction: Any, highway: Any = None, conditional: Any = None
) -> str:
    if tag_text(conditional):
        return "unknown"
    if missing(oneway) or not str(oneway).strip():
        implicit = tag_text(junction) in {"roundabout", "circular"} or tag_text(highway) in {"motorway", "motorway_link"}
        return "forward" if implicit else "both"
    value = str(oneway).strip().lower()
    if value in {"yes", "true", "1"}:
        return "forward"
    if value == "-1":
        return "reverse"
    if value in {"no", "false", "0"}:
        return "both"
    return "unknown"


def speed_for(row: Any, factor: float) -> tuple[float, str]:
    parsed = parse_maxspeed_kmh(row.get("maxspeed"))
    if parsed is not None:
        return parsed, "osm_maxspeed"
    road_class = tag_text(row.get("highway")) or "unclassified"
    return DEFAULT_SPEEDS.get(road_class, 25.0) * factor, "road_class_assumption"


def build_graph(roads_wgs84: gpd.GeoDataFrame, crs: str, factor: float = 1.0):
    roads = roads_wgs84.to_crs(crs)
    graph = nx.MultiDiGraph()
    samples: dict[str, list[tuple[float, float]]] = defaultdict(list)
    row_by_key: dict[str, int] = {}
    counts = {"forward": 0, "reverse": 0, "both": 0, "unknown_excluded": 0}
    access_restricted_excluded = 0
    speed_counts = {"osm_maxspeed": 0, "road_class_assumption": 0}
    skipped = 0
    for index, row in roads.iterrows():
        if not access_is_routable(row):
            access_restricted_excluded += 1
            continue
        geom = row.geometry
        if geom is None or geom.is_empty or geom.geom_type != "LineString" or not geom.is_valid:
            skipped += 1
            continue
        u, v = norm_id(row.get("u")), norm_id(row.get("v"))
        if not u or not v or u == v or len(geom.coords) < 2:
            skipped += 1
            continue
        coords = [(float(x), float(y)) for x, y in geom.coords]
        length = float(geom.length)
        if not math.isfinite(length) or length <= 0:
            skipped += 1
            continue
        samples[u].append(coords[0])
        samples[v].append(coords[-1])
        direction = direction_for(
            row.get("oneway"), row.get("junction"), row.get("highway"),
            row.get("oneway:conditional"),
        )
        counts[direction if direction != "unknown" else "unknown_excluded"] += 1
        if direction == "unknown":
            continue
        speed, source = speed_for(row, factor)
        speed_counts[source] += 1
        way_id = norm_id(row.get("id")) or str(index)
        key = f"{way_id}:{u}:{v}:{index}"
        osm_type = norm_id(row.get("osm_type")) or "way"
        frontend_edge_key = f"{osm_type}:{way_id}:{u}:{v}:{index}"
        highway = tag_text(row.get("highway")) or "unclassified"
        name_value = row.get("name")
        road_name = "" if missing(name_value) else str(name_value).strip()
        attrs = {
            "segment_key": key, "frontend_edge_key": frontend_edge_key,
            "way_id": way_id, "u": u, "v": v,
            "length_m": length, "speed_kmh": speed,
            "speed_source": source, "time_min": length / (speed * 1000 / 60),
            "highway": highway,
            "name": road_name, "direction": direction,
            "feature_index": int(index),
        }
        row_by_key[key] = int(index)
        if direction in {"forward", "both"}:
            graph.add_edge(u, v, key=key, **attrs)
        if direction in {"reverse", "both"}:
            graph.add_edge(v, u, key=key, **attrs)
    spreads = []
    for node, coords in samples.items():
        spread = max((math.dist(a, b) for i, a in enumerate(coords) for b in coords[i + 1:]), default=0.0)
        spreads.append(spread)
        if spread > MAX_NODE_SPREAD_M:
            raise ValueError(f"OSM node {node} endpoint disagreement {spread:.3f} m; refusing to connect.")
        graph.add_node(node, x=float(np.median([p[0] for p in coords])), y=float(np.median([p[1] for p in coords])))
    if not graph.number_of_edges():
        raise ValueError("No routable directed road edges.")
    meta = {
        "physical_road_features": len(roads_wgs84),
        "routable_physical_segments": len(row_by_key),
        "graph_nodes": graph.number_of_nodes(),
        "directed_arcs": graph.number_of_edges(),
        "weakly_connected_components": nx.number_weakly_connected_components(graph),
        "strongly_connected_components": nx.number_strongly_connected_components(graph),
        "maximum_osm_node_endpoint_spread_m": max(spreads, default=0.0),
        "skipped_invalid_or_zero_length_features": skipped,
        "access_restricted_features_excluded": access_restricted_excluded,
        "access_mode_assumption": "motor_vehicle; more-specific motorcar/motor_vehicle/vehicle tags override access",
        "direction_counts_physical_segments": counts,
        "speed_source_counts_physical_segments": speed_counts,
        "default_speed_assumptions_kmh": DEFAULT_SPEEDS,
        "default_speed_factor": factor,
    }
    return graph, meta, row_by_key


def snap_facilities(facilities: gpd.GeoDataFrame, graph: nx.MultiDiGraph, crs: str):
    metric = facilities.to_crs(crs)
    nodes = list(graph.nodes)
    xy = np.asarray([[graph.nodes[n]["x"], graph.nodes[n]["y"]] for n in nodes])
    tree = cKDTree(xy)
    records = []
    facility_nodes = {}
    for index, row in metric.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        point = geom if geom.geom_type == "Point" else geom.representative_point()
        distance, nearest = tree.query([point.x, point.y], k=1)
        fid = norm_id(row.get("id")) or str(index)
        node = str(nodes[int(nearest)])
        facility_nodes[fid] = node
        records.append({
            "facility_id": fid, "name": str(row.get("name") or "Unnamed facility"),
            "category": str(row.get("healthcare") or row.get("amenity") or "unspecified"),
            "node_id": node, "snap_distance_m": float(distance),
        })
    if not facility_nodes:
        raise ValueError("No healthcare feature could be snapped to the road graph.")
    for node in set(facility_nodes.values()):
        graph.nodes[node]["healthcare_source"] = True
    return facility_nodes, records


def aggregate_demand(cells: list[dict[str, Any]], graph: nx.MultiDiGraph):
    demand: dict[str, float] = defaultdict(float)
    for cell in cells:
        node = str(cell.get("node_id", ""))
        pop = float(cell.get("population", 0.0))
        if node in graph and pop > 0 and math.isfinite(pop):
            demand[node] += pop
    excluded = sum(
        float(c.get("population", 0.0)) for c in cells
        if str(c.get("node_id", "")) not in graph and float(c.get("population", 0.0)) > 0
    )
    return dict(demand), excluded


def demand_with_snap_threshold(
    cells: list[dict[str, Any]], graph: nx.MultiDiGraph, threshold_m: float
) -> dict[str, float]:
    selected: dict[str, float] = defaultdict(float)
    for cell in cells:
        node = str(cell.get("node_id", ""))
        population = float(cell.get("population", 0.0))
        snap = float(cell.get("snap_distance_m", math.inf))
        if node in graph and population > 0 and math.isfinite(population) and snap <= threshold_m:
            selected[node] += population
    return dict(selected)


def routes_to_healthcare(graph: nx.MultiDiGraph, weight: str = "time_min"):
    sources = [node for node, attrs in graph.nodes(data=True) if attrs.get("healthcare_source")]
    if not sources:
        raise ValueError("No healthcare source nodes in graph.")
    return nx.multi_source_dijkstra(graph.reverse(copy=False), sources=sorted(sources), weight=weight)


def chosen_path_edges(graph: nx.MultiDiGraph, reverse_path: list[str]):
    original = list(reversed(reverse_path))
    chosen = []
    for u, v in zip(original[:-1], original[1:], strict=False):
        options = graph.get_edge_data(u, v, default={})
        if options:
            chosen.append(min(options.values(), key=lambda e: (e["time_min"], e["segment_key"])))
    return chosen


def fastest_route_length(graph: nx.MultiDiGraph, reverse_path: list[str]) -> float:
    return sum(edge["length_m"] for edge in chosen_path_edges(graph, reverse_path))


def wquantile(values: list[float], weights: list[float], q: float):
    if not values:
        return None
    order = np.argsort(values)
    v, w = np.asarray(values)[order], np.asarray(weights)[order]
    return float(v[min(np.searchsorted(np.cumsum(w), q * np.sum(w), side="left"), len(v) - 1)])


def baseline_metrics(demand, distances, paths, graph, population_total):
    reachable = [(node, pop) for node, pop in demand.items() if node in distances]
    pop_reach = sum(pop for _, pop in reachable)
    total = sum(demand.values())
    times = [float(distances[n]) for n, _ in reachable]
    weights = [pop for _, pop in reachable]
    lengths = [fastest_route_length(graph, paths[n]) for n, _ in reachable]
    return {
        "population_weight_total_on_routable_nodes": total,
        "population_with_nearest_healthcare_route": pop_reach,
        "population_without_directed_route_in_graph": max(0.0, total - pop_reach),
        "reachable_population_share_pct": 100 * pop_reach / total if total else None,
        "population_weighted_mean_travel_time_min_reachable_only": sum(t*w for t, w in zip(times, weights, strict=True))/pop_reach if pop_reach else None,
        "population_weighted_median_travel_time_min": wquantile(times, weights, 0.5),
        "population_weighted_p90_travel_time_min": wquantile(times, weights, 0.9),
        "population_within_5_min": sum(p for n, p in demand.items() if distances.get(n, math.inf) <= 5),
        "population_within_10_min": sum(p for n, p in demand.items() if distances.get(n, math.inf) <= 10),
        "population_within_15_min": sum(p for n, p in demand.items() if distances.get(n, math.inf) <= 15),
        "population_within_30_min": sum(p for n, p in demand.items() if distances.get(n, math.inf) <= 30),
        "population_within_60_min": sum(p for n, p in demand.items() if distances.get(n, math.inf) <= 60),
        "population_weighted_mean_fastest_route_distance_m_reachable_only": sum(d*w for d, w in zip(lengths, weights, strict=True))/pop_reach if pop_reach else None,
        "boundary_population_reference": population_total,
    }


def evaluate_link(graph, key, demand, baseline_distances, baseline_paths, penalty=60.0):
    scenario = graph.copy()
    remove = [(u, v, k) for u, v, k, d in scenario.edges(keys=True, data=True) if d.get("segment_key") == key]
    if not remove:
        raise KeyError(f"Physical segment not found: {key}")
    scenario.remove_edges_from(remove)
    distances, paths = routes_to_healthcare(scenario)
    total = sum(demand.values())
    new_unreachable = over1 = over5 = over10 = 0.0
    added_pm = 0.0
    weighted_time = 0.0
    weighted_added_distance = 0.0
    distance_over_100m = 0.0
    comparable_distance_population = 0.0
    reachable_pop = within5 = within10 = within15 = within30 = within60 = 0.0
    node_results = {}
    for node, pop in demand.items():
        base, after = baseline_distances.get(node), distances.get(node)
        added_distance = 0.0
        if after is not None:
            reachable_pop += pop
            weighted_time += pop * after
            if base is not None and node in baseline_paths:
                before_length = fastest_route_length(graph, baseline_paths[node])
                after_length = fastest_route_length(scenario, paths[node])
                added_distance = max(0.0, after_length - before_length)
                weighted_added_distance += pop * added_distance
                comparable_distance_population += pop
                if added_distance > 100:
                    distance_over_100m += pop
            if after <= 5:
                within5 += pop
            if after <= 10:
                within10 += pop
            if after <= 15:
                within15 += pop
            if after <= 30:
                within30 += pop
            if after <= 60:
                within60 += pop
        if base is None:
            delta = 0.0
        elif after is None:
            delta = math.inf
            new_unreachable += pop
            added_pm += pop * penalty
        else:
            delta = max(0.0, after - base)
            added_pm += pop * delta
            if delta > 1:
                over1 += pop
            if delta > 5:
                over5 += pop
            if delta > 10:
                over10 += pop
        node_results[node] = {
            "newly_unreachable": bool(base is not None and after is None),
            "added_time_min": delta,
            "added_fastest_route_distance_m": added_distance,
        }
    still_comparable = [n for n in demand if n in baseline_distances and n in distances]
    comparable_pop = sum(demand[n] for n in still_comparable)
    mean_added = (
        sum(demand[n] * max(0.0, distances[n] - baseline_distances[n]) for n in still_comparable) / comparable_pop
        if comparable_pop else None
    )
    result = {
        "population_newly_unreachable": new_unreachable,
        "population_with_added_time_over_1_min": over1,
        "population_with_added_time_over_5_min": over5,
        "population_with_added_time_over_10_min": over10,
        "population_weighted_mean_added_time_min_reachable_comparable": mean_added,
        "population_weighted_mean_added_fastest_route_distance_m_reachable_comparable": (
            weighted_added_distance / comparable_distance_population
            if comparable_distance_population else None
        ),
        "population_with_fastest_route_distance_increase_over_100m": distance_over_100m,
        "population_weighted_added_fastest_route_distance_m": weighted_added_distance,
        "population_weighted_mean_travel_time_min_reachable_only": weighted_time/reachable_pop if reachable_pop else None,
        "population_within_5_min": within5,
        "population_within_10_min": within10,
        "population_within_15_min": within15,
        "population_within_30_min": within30,
        "population_within_60_min": within60,
        "access_loss_population_minutes_penalty_60": added_pm,
        "population_coverage_share_pct": 100*reachable_pop/total if total else None,
        "directed_arcs_removed": len(remove),
    }
    return result, node_results


def make_redundancy_geojson(
    graph: nx.MultiDiGraph,
    rows: list[dict[str, Any]],
    metric_crs: str,
    limit: int = 200,
) -> dict[str, Any]:
    transformer = Transformer.from_crs(metric_crs, "EPSG:4326", always_xy=True)
    for row in rows:
        node = graph.nodes[row["node_id"]]
        longitude, latitude = transformer.transform(node["x"], node["y"])
        row["longitude"] = longitude
        row["latitude"] = latitude
    vulnerable = [
        row for row in rows
        if row["tested_failure_tolerance_share_pct"] < 100.0
    ]
    vulnerable.sort(
        key=lambda row: (
            row["tested_failure_tolerance_share_pct"],
            -row["population_weight"],
            row["node_id"],
        )
    )
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [row["longitude"], row["latitude"]]},
            "properties": row,
        }
        for row in vulnerable[:limit]
    ]
    return {
        "type": "FeatureCollection",
        "name": "population_nodes_with_low_tested_failure_tolerance",
        "features": features,
    }


def build_road_capacity_graph(
    graph: nx.MultiDiGraph, facility_nodes: dict[str, str]
) -> tuple[nx.DiGraph, str]:
    """Build a directed physical-segment capacity graph for edge-disjoint routes.

    Each distinct physical segment contributes one unit to a directed cut. A
    bidirectional segment is represented by reciprocal arcs with the same
    segment identity; any s-t cut crosses it in only one direction. Parallel
    OSM segments remain separate capacity units. Capacities are topological
    unit capacities, not measured vehicle or road throughput.
    """
    segments_by_direction: dict[tuple[str, str], set[str]] = defaultdict(set)
    for u, v, _key, data in graph.edges(keys=True, data=True):
        segment_key = str(data.get("segment_key", "")).strip()
        if not segment_key:
            raise ValueError("Every routable physical road edge must have a segment_key.")
        segments_by_direction[(str(u), str(v))].add(segment_key)

    capacity_graph = nx.DiGraph()
    for (u, v), segment_keys in segments_by_direction.items():
        # A cut counts only arcs leaving its source side. For a bidirectional
        # physical segment, the reverse arc is the same road identity, not a
        # second independent road; exactly one orientation crosses any cut.
        capacity_graph.add_edge(
            u, v,
            capacity=len(segment_keys),
            segment_keys=tuple(sorted(segment_keys)),
            edge_type="physical_road_segments",
        )
    sink = "__raccess_healthcare_super_sink__"
    if sink in capacity_graph:
        raise ValueError("Reserved healthcare super-sink ID collides with a road node.")
    sink_capacity = sum(len(keys) for keys in segments_by_direction.values()) + 1
    for node in set(facility_nodes.values()):
        # Destination arcs are deliberately non-binding for the capped-at-two
        # road-connectivity question; this is not a facility service capacity.
        capacity_graph.add_edge(
            str(node), sink, capacity=sink_capacity, edge_type="healthcare_destination"
        )
    return capacity_graph, sink


def edge_disjoint_route_analysis(
    capacity_graph: nx.DiGraph, origin: str, sink: str, cutoff: int = 2
) -> tuple[int, tuple[str, ...] | None, bool]:
    """Return capped directed edge connectivity and one exact minimum-cut witness.

    Edmonds-Karp is used as the augmenting-path max-flow algorithm. When the
    capped flow is one or two, the residual reachable set determines whether
    the cap was reached exactly. An exact cut is returned as a witness only;
    other minimum cuts may exist and are not enumerated.
    """
    if cutoff < 1:
        raise ValueError("The edge-disjoint route cutoff must be at least one.")
    if origin not in capacity_graph or sink not in capacity_graph:
        return 0, None, True
    residual = nx.algorithms.flow.edmonds_karp(
        capacity_graph,
        origin,
        sink,
        capacity="capacity",
        cutoff=cutoff,
    )
    flow_value = min(cutoff, int(round(residual.graph.get("flow_value", 0.0))))
    reachable = {origin}
    queue = deque([origin])
    while queue:
        node = queue.popleft()
        for neighbour, data in residual[node].items():
            residual_capacity = float(data.get("capacity", 0.0)) - float(data.get("flow", 0.0))
            if residual_capacity > 1e-12 and neighbour not in reachable:
                reachable.add(neighbour)
                queue.append(neighbour)

    exact_max_flow = sink not in reachable
    if flow_value == 0 or not exact_max_flow:
        return flow_value, None, exact_max_flow

    cut_segment_keys = []
    cut_capacity = 0
    for u, v, data in capacity_graph.edges(data=True):
        if u in reachable and v not in reachable:
            cut_capacity += int(data["capacity"])
            if data.get("edge_type") == "physical_road_segments":
                keys = tuple(data.get("segment_keys", ()))
                if len(keys) != int(data["capacity"]):
                    raise ValueError("Physical road cut capacity does not match its segment identities.")
                cut_segment_keys.extend(keys)
            elif data.get("edge_type") == "healthcare_destination":
                raise ValueError("Healthcare super-sink arc unexpectedly limits road-route connectivity.")
    if cut_capacity != flow_value or len(cut_segment_keys) != flow_value:
        raise ValueError("Minimum cut does not resolve to the expected physical road segment set.")
    return flow_value, tuple(sorted(cut_segment_keys)), True

def edge_disjoint_route_count(
    capacity_graph: nx.DiGraph, origin: str, sink: str, cutoff: int = 2
) -> int:
    """Count directed physical-edge-disjoint routes, capped at cutoff."""
    return edge_disjoint_route_analysis(capacity_graph, origin, sink, cutoff)[0]


def calculate_edge_disjoint_redundancy(
    graph: nx.MultiDiGraph,
    facility_nodes: dict[str, str],
    demand: dict[str, float],
    baseline_distances: dict[str, float],
    baseline_paths: dict[str, list[str]],
    metric_crs: str,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """Calculate capped edge connectivity for every reachable demand node."""
    capacity_graph, sink = build_road_capacity_graph(graph, facility_nodes)
    healthcare_nodes = set(facility_nodes.values())
    reachable_nodes = sorted(
        (node for node in demand if node in baseline_distances),
        key=lambda node: (-demand[node], node),
    )
    transformer = Transformer.from_crs(metric_crs, "EPSG:4326", always_xy=True)
    rows = []
    for node in reachable_nodes:
        cut_witness_keys = None
        cut_witness_exact = False
        if node in healthcare_nodes:
            path_count = None
            status = "co_located_with_healthcare_node"
        else:
            path_count, cut_witness_keys, cut_witness_exact = edge_disjoint_route_analysis(
                capacity_graph, node, sink, cutoff=2
            )
            if path_count < 1:
                raise ValueError(
                    f"Baseline-reachable demand node {node} has no edge-disjoint route to healthcare."
                )
            status = (
                "two_or_more_edge_disjoint_routes"
                if path_count >= 2
                else "single_edge_disjoint_route"
            )
        node_data = graph.nodes[node]
        longitude, latitude = transformer.transform(node_data["x"], node_data["y"])
        rows.append({
            "node_id": node,
            "population_weight": demand[node],
            "nearest_healthcare_travel_time_min": baseline_distances[node],
            "edge_disjoint_paths_capped_at_2": path_count,
            "has_two_edge_disjoint_routes": path_count >= 2 if path_count is not None else None,
            "route_redundancy_status": status,
            "minimum_cut_witness_segment_keys": list(cut_witness_keys) if cut_witness_keys else None,
            "minimum_cut_witness_segment_keys_json": (
                json.dumps(list(cut_witness_keys)) if cut_witness_keys else ""
            ),
            "minimum_cut_witness_size": len(cut_witness_keys) if cut_witness_keys else None,
            "minimum_cut_witness_is_exact": cut_witness_exact,
            "longitude": longitude,
            "latitude": latitude,
        })

    single_route_rows = [
        row for row in rows if row["route_redundancy_status"] == "single_edge_disjoint_route"
    ]
    geojson = {
        "type": "FeatureCollection",
        "name": "population_origins_with_only_one_edge_disjoint_healthcare_route",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [row["longitude"], row["latitude"]],
                },
                "properties": row,
            }
            for row in single_route_rows
        ],
    }

    # This is a deterministic shortest-path exposure proxy, not proof that every
    # listed link is a cut: equal-cost alternatives and multiple min-cuts can exist.
    path_loads: dict[str, dict[str, float]] = defaultdict(
        lambda: {"population_weight": 0.0, "origin_node_count": 0.0}
    )
    for row in single_route_rows:
        node = row["node_id"]
        path = baseline_paths.get(node)
        if not path:
            raise ValueError(f"Single-route origin {node} has no stored baseline healthcare path.")
        for edge in chosen_path_edges(graph, path):
            item = path_loads[edge["segment_key"]]
            item["population_weight"] += row["population_weight"]
            item["origin_node_count"] += 1
    single_route_path_load_rows = [
        {
            "segment_key": key,
            "single_route_origin_baseline_path_load_population": values["population_weight"],
            "single_route_origin_nodes_on_baseline_path": int(values["origin_node_count"]),
            "interpretation": (
                "Modelled population weight at origins with only one edge-disjoint healthcare "
                "route whose deterministic baseline fastest path uses this segment. This is a "
                "path-exposure proxy, not an assertion that the segment is a unique cut."
            ),
        }
        for key, values in path_loads.items()
    ]
    single_route_path_load_rows.sort(
        key=lambda row: (
            -row["single_route_origin_baseline_path_load_population"], row["segment_key"]
        )
    )

    tested_population = sum(row["population_weight"] for row in rows)
    single_route_population = sum(row["population_weight"] for row in single_route_rows)
    two_route_population = sum(
        row["population_weight"]
        for row in rows
        if row["route_redundancy_status"] == "two_or_more_edge_disjoint_routes"
    )
    colocated_population = sum(
        row["population_weight"]
        for row in rows
        if row["route_redundancy_status"] == "co_located_with_healthcare_node"
    )
    baseline_unreachable_nodes = [node for node in demand if node not in baseline_distances]
    baseline_unreachable_population = sum(demand[node] for node in baseline_unreachable_nodes)
    summary = {
        "method": (
            "Edmonds-Karp directed maximum flow with one unit per distinct physical OSM road "
            "segment and a super-sink connected to each unique mapped healthcare node. Reciprocal "
            "arcs retain one physical segment identity; any directed cut counts that segment once. "
            "Super-sink arcs are non-binding. Flow is capped at two, so the output distinguishes "
            "one, exactly two when the residual graph proves the cap is exact, and at least three "
            "when the cap is reached before exhaustion."
        ),
        "population_origins_tested": len(rows),
        "population_origin_node_coverage": "All baseline-reachable demand graph nodes; WorldPop cells assigned to the same road node are aggregated.",
        "baseline_unreachable_population_origin_nodes_excluded": len(baseline_unreachable_nodes),
        "baseline_unreachable_population_weight_excluded": baseline_unreachable_population,
        "single_edge_disjoint_route_origins": len(single_route_rows),
        "two_or_more_edge_disjoint_route_origins": sum(
            row["route_redundancy_status"] == "two_or_more_edge_disjoint_routes"
            for row in rows
        ),
        "exactly_two_edge_disjoint_route_origins": sum(
            row["edge_disjoint_paths_capped_at_2"] == 2 and row["minimum_cut_witness_is_exact"]
            for row in rows
        ),
        "at_least_three_edge_disjoint_route_origins": sum(
            row["edge_disjoint_paths_capped_at_2"] == 2 and not row["minimum_cut_witness_is_exact"]
            for row in rows
        ),
        "co_located_with_healthcare_origins": sum(
            row["route_redundancy_status"] == "co_located_with_healthcare_node"
            for row in rows
        ),
        "population_weight_tested": tested_population,
        "population_weight_with_only_one_edge_disjoint_route": single_route_population,
        "population_weight_single_route_share_pct_of_tested": (
            100 * single_route_population / tested_population if tested_population else None
        ),
        "population_weight_with_two_or_more_edge_disjoint_routes": two_route_population,
        "population_weight_co_located_with_healthcare_node": colocated_population,
        "origins_with_exact_one_or_two_edge_minimum_cut_witness": sum(
            row["minimum_cut_witness_is_exact"] and row["minimum_cut_witness_size"] in {1, 2}
            for row in rows
        ),
        "single_route_origin_path_load_segment_count": len(single_route_path_load_rows),
        "interpretation": (
            "All baseline-reachable population-origin graph nodes are tested. A one-route result "
            "has one or more minimum cuts of size one; the stored minimum-cut witness is one exact "
            "example, not an exhaustive list of every critical segment. Two-route results may have "
            "an exact two-segment minimum-cut witness or at least three routes (count capped at two). "
            "This is topological road-edge redundancy, not vertex-disjoint routing, road throughput, "
            "passability, facility capacity, or independence from shared junctions, bridges, hazards "
            "or other common-mode failures."
        ),
    }
    return summary, rows, geojson, single_route_path_load_rows

def add_redundancy_aware_criticality_score(
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Add a non-compensatory max-percentile score without arbitrary weights."""
    if not rows:
        return {
            "method": "No candidate road links were available for scoring.",
            "components": [],
            "weights": "None.",
        }
    score_components = {
        "access_loss_population_minutes_penalty_60": [
            row["access_loss_population_minutes_penalty_60"] for row in rows
        ],
        "population_newly_unreachable": [
            row["population_newly_unreachable"] for row in rows
        ],
        "single_route_origin_baseline_path_load_population": [
            row["single_route_origin_baseline_path_load_population"] for row in rows
        ],
        "population_weighted_baseline_travel_time_min_on_link_path": [
            row["population_weighted_baseline_travel_time_min_on_link_path"] for row in rows
        ],
        "baseline_path_load_population": [
            row["baseline_path_load_population"] for row in rows
        ],
    }
    for row in rows:
        row["access_loss_only_rank"] = row["criticality_rank"]
    for component, values in score_components.items():
        percentiles = pd.Series(values).rank(method="average", pct=True).to_numpy() * 100
        for row, percentile in zip(rows, percentiles, strict=True):
            row[f"criticality_percentile_{component}"] = float(percentile)
    for row in rows:
        row["criticality_score_0_100"] = max(
            row[f"criticality_percentile_{component}"] for component in score_components
        )
    component_orders = {
        "access_loss_only": sorted(
            rows,
            key=lambda row: (
                -row["access_loss_population_minutes_penalty_60"], row["segment_key"]
            ),
        ),
        "single_route_origin_path_load_only": sorted(
            rows,
            key=lambda row: (
                -row["single_route_origin_baseline_path_load_population"],
                row["segment_key"],
            ),
        ),
        "newly_unreachable_only": sorted(
            rows,
            key=lambda row: (-row["population_newly_unreachable"], row["segment_key"]),
        ),
        "baseline_accessibility_only": sorted(
            rows,
            key=lambda row: (
                -row["population_weighted_baseline_travel_time_min_on_link_path"],
                row["segment_key"],
            ),
        ),
        "baseline_path_load_only": sorted(
            rows,
            key=lambda row: (-row["baseline_path_load_population"], row["segment_key"]),
        ),
    }
    rows.sort(
        key=lambda row: (
            -row["criticality_score_0_100"],
            -row["population_newly_unreachable"],
            -row["single_route_origin_baseline_path_load_population"],
            -row["access_loss_population_minutes_penalty_60"],
            -row["population_weighted_baseline_travel_time_min_on_link_path"],
            -row["baseline_path_load_population"],
            row["segment_key"],
        )
    )
    for rank, row in enumerate(rows, 1):
        row["criticality_rank"] = rank
    score_top10 = {row["segment_key"] for row in rows[:10]}
    return {
        "method": (
            "Non-compensatory max-component percentile score: maximum empirical percentile "
            "rank across access-loss person-minutes, newly unreachable population, population "
            "of one-route origins whose deterministic baseline fastest path uses the segment, "
            "population-weighted baseline nearest-healthcare travel time for demand assigned "
            "to the link, and deterministic baseline path load."
        ),
        "scale": "0-100 empirical percentile; larger means more critical on at least one component.",
        "weights": (
            "None. The maximum component percentile avoids arbitrary additive weights and "
            "prevents a low component from compensating for a high one."
        ),
        "components": list(score_components),
        "top_10_overlap_with_access_loss_only": len(
            score_top10 & {row["segment_key"] for row in component_orders["access_loss_only"][:10]}
        ),
        "top_10_overlap_with_single_route_origin_path_load_only": len(
            score_top10
            & {
                row["segment_key"]
                for row in component_orders["single_route_origin_path_load_only"][:10]
            }
        ),
        "top_10_overlap_with_newly_unreachable_only": len(
            score_top10
            & {row["segment_key"] for row in component_orders["newly_unreachable_only"][:10]}
        ),
        "top_10_overlap_with_baseline_accessibility_only": len(
            score_top10
            & {row["segment_key"] for row in component_orders["baseline_accessibility_only"][:10]}
        ),
        "top_10_overlap_with_baseline_path_load_only": len(
            score_top10
            & {row["segment_key"] for row in component_orders["baseline_path_load_only"][:10]}
        ),
        "component_percentiles_are_within_this_study_only": True,
    }


def run_study(study_id: str, cfg: dict[str, str]):
    files = {k: ROOT / v for k, v in cfg.items() if k != "crs"}
    roads = gpd.read_file(files["roads"])
    facilities = gpd.read_file(files["facilities"])
    cell_data = json.loads(files["cells"].read_text(encoding="utf-8"))
    old_metrics = json.loads(files["metrics"].read_text(encoding="utf-8"))
    inventory = json.loads(files["inventory"].read_text(encoding="utf-8"))
    if cell_data.get("study_area_id") != study_id:
        raise ValueError(f"Population cell study ID mismatch: {study_id}")
    graph, graph_meta, row_by_key = build_graph(roads, cfg["crs"])
    facility_nodes, facility_records = snap_facilities(facilities, graph, cfg["crs"])
    demand, excluded_pop = aggregate_demand(cell_data["cells"], graph)
    if not demand:
        raise ValueError("No population demand matched graph nodes.")
    base_dist, base_paths = routes_to_healthcare(graph)
    base = baseline_metrics(demand, base_dist, base_paths, graph, float(cell_data["population_total"]))
    loads: dict[str, float] = defaultdict(float)
    baseline_time_loads: dict[str, float] = defaultdict(float)
    load_nodes: dict[str, set[str]] = defaultdict(set)
    for node, pop in demand.items():
        if node in base_paths:
            for edge in chosen_path_edges(graph, base_paths[node]):
                key = edge["segment_key"]
                loads[key] += pop
                baseline_time_loads[key] += pop * base_dist[node]
                load_nodes[key].add(node)
    candidate_keys = sorted(loads, key=lambda k: (-loads[k], k))[:MAX_CANDIDATES]
    rows = []
    vulnerability = {
        node: {"tested": 0, "unreachable": 0, "detour": 0}
        for node in demand
        if node in base_dist
    }
    for key in candidate_keys:
        edge = next(data for _, _, _, data in graph.edges(keys=True, data=True) if data["segment_key"] == key)
        impact, node_impacts = evaluate_link(graph, key, demand, base_dist, base_paths)
        for node, item in node_impacts.items():
            if node not in vulnerability:
                continue
            vulnerability[node]["tested"] += 1
            vulnerability[node]["unreachable"] += int(item["newly_unreachable"])
            vulnerability[node]["detour"] += int(not item["newly_unreachable"] and item["added_time_min"] > 5)
        row = {
            "segment_key": key, "frontend_edge_key": edge["frontend_edge_key"],
            "osm_way_id": edge["way_id"], "u": edge["u"], "v": edge["v"],
            "name": edge["name"], "highway": edge["highway"], "direction": edge["direction"],
            "length_m": edge["length_m"], "assumed_speed_kmh": edge["speed_kmh"],
            "speed_source": edge["speed_source"],
            "baseline_path_load_population": loads[key],
            "baseline_path_load_demand_nodes": len(load_nodes[key]),
            "population_weighted_baseline_travel_time_min_on_link_path": (
                baseline_time_loads[key] / loads[key] if loads[key] else None
            ),
            **impact,
        }
        row["access_loss_population_minutes_penalty_30"] = impact["access_loss_population_minutes_penalty_60"] - 30*impact["population_newly_unreachable"]
        row["access_loss_population_minutes_penalty_120"] = impact["access_loss_population_minutes_penalty_60"] + 60*impact["population_newly_unreachable"]
        rows.append(row)
    rows.sort(key=lambda r: (
        -r["access_loss_population_minutes_penalty_60"],
        -r["population_newly_unreachable"],
        -r["population_with_added_time_over_5_min"],
        -r["baseline_path_load_population"],
        r["segment_key"],
    ))
    for rank, row in enumerate(rows, 1):
        row["criticality_rank"] = rank
        row["rank_penalty_30"] = 1 + sum(x["access_loss_population_minutes_penalty_30"] > row["access_loss_population_minutes_penalty_30"] for x in rows)
        row["rank_penalty_120"] = 1 + sum(x["access_loss_population_minutes_penalty_120"] > row["access_loss_population_minutes_penalty_120"] for x in rows)
        row["recommendation"] = (
            "Assess an independent alternative access connection and protect the detour."
            if row["population_newly_unreachable"] > 0 else
            "Prioritise condition checks and maintain a verified detour."
            if row["population_with_added_time_over_5_min"] > 0 else
            "Monitor this high-demand route link and verify local access assumptions."
        )
    redundancy = []
    for node, v in vulnerability.items():
        if not v["tested"]:
            continue
        n = v["tested"]
        redundancy.append({
            "node_id": node, "population_weight": demand[node],
            "tested_candidate_disruptions": n,
            "candidate_failures_causing_unreachable": v["unreachable"],
            "candidate_failures_causing_over_5min_detour": v["detour"],
            "tested_failure_tolerance_share_pct": 100*(n-v["unreachable"]-v["detour"])/n,
            "interpretation": "Share of tested high-demand link failures that did not disconnect demand or add over five minutes; not a complete edge-disjoint-path count.",
        })
    redundancy.sort(key=lambda r: (-r["population_weight"], r["node_id"]))
    redundancy_geojson = make_redundancy_geojson(graph, redundancy, cfg["crs"])
    (
        edge_redundancy_summary,
        edge_redundancy_rows,
        edge_redundancy_geojson,
        single_route_path_load_rows,
    ) = calculate_edge_disjoint_redundancy(
        graph, facility_nodes, demand, base_dist, base_paths, cfg["crs"]
    )
    single_route_path_load_by_key = {
        row["segment_key"]: row for row in single_route_path_load_rows
    }
    for row in rows:
        path_load = single_route_path_load_by_key.get(row["segment_key"], {})
        row["single_route_origin_baseline_path_load_population"] = path_load.get(
            "single_route_origin_baseline_path_load_population", 0.0
        )
        row["single_route_origin_nodes_on_baseline_path"] = path_load.get(
            "single_route_origin_nodes_on_baseline_path", 0
        )
    criticality_score_summary = add_redundancy_aware_criticality_score(rows)
    penalty_top10 = {
        str(int(p)): [r["segment_key"] for r in sorted(rows, key=lambda x: (-x[f"access_loss_population_minutes_penalty_{int(p)}"], x["segment_key"]))[:10]]
        for p in PENALTIES_MIN
    }
    snap_sensitivity = []
    for threshold in SNAP_THRESHOLDS_M:
        subset = demand_with_snap_threshold(cell_data["cells"], graph, threshold)
        total = sum(subset.values())
        reachable = sum(p for n, p in subset.items() if n in base_dist)
        snap_sensitivity.append({
            "maximum_population_cell_snap_m": threshold,
            "included_population": total, "reachable_population": reachable,
            "reachable_share_pct": 100*reachable/total if total else None,
            "weighted_mean_travel_time_min_reachable_only": sum(p*base_dist[n] for n,p in subset.items() if n in base_dist)/reachable if reachable else None,
        })
    # Re-test the base top 20 links with road-class defaults 20% slower/faster; tagged limits stay fixed.
    speed_sensitivity = []
    for factor in (0.8, 1.2):
        alt_graph, _, _ = build_graph(roads, cfg["crs"], factor)
        for node in set(facility_nodes.values()):
            if node in alt_graph:
                alt_graph.nodes[node]["healthcare_source"] = True
        alt_demand, _ = aggregate_demand(cell_data["cells"], alt_graph)
        alt_base, alt_paths = routes_to_healthcare(alt_graph)
        alt_rows = []
        for key in [r["segment_key"] for r in rows[:SENSITIVITY_CANDIDATES]]:
            if not any(d.get("segment_key") == key for _,_,_,d in alt_graph.edges(keys=True, data=True)):
                continue
            impact, _ = evaluate_link(alt_graph, key, alt_demand, alt_base, alt_paths)
            alt_rows.append({"segment_key": key, "score": impact["access_loss_population_minutes_penalty_60"]})
        alt_rows.sort(key=lambda r: (-r["score"], r["segment_key"]))
        speed_sensitivity.append({"default_speed_factor": factor, "evaluated_candidates": len(alt_rows), "top_10_segment_keys": [r["segment_key"] for r in alt_rows[:10]]})
    base_top10 = {r["segment_key"] for r in rows[:10]}
    for item in speed_sensitivity:
        item["top_10_overlap_with_base"] = len(base_top10 & set(item["top_10_segment_keys"]))
    cell_rows = []
    for c in cell_data["cells"]:
        node = str(c.get("node_id", ""))
        t = base_dist.get(node)
        path = base_paths.get(node)
        cell_rows.append({
            "row": c.get("row"), "col": c.get("col"),
            "longitude": c.get("longitude"), "latitude": c.get("latitude"),
            "population_weight": c.get("population"), "road_node_id": node,
            "road_snap_distance_m": c.get("snap_distance_m"),
            "nearest_healthcare_travel_time_min": t,
            "fastest_route_distance_m": fastest_route_length(graph, path) if path else None,
            "reachable": t is not None,
            "access_band": (
                "unreachable" if t is None else
                "0-5 min" if t <= 5 else
                "5-10 min" if t <= 10 else
                "10-15 min" if t <= 15 else
                "15-30 min" if t <= 30 else
                "30-60 min" if t <= 60 else "over 60 min"
            ),
        })
    road_by_index = {int(i): row for i, row in roads.iterrows()}
    features = []
    for row in rows[:100]:
        source = road_by_index[row_by_key[row["segment_key"]]]
        props = {k: v for k, v in row.items() if isinstance(v, (str, int, float, bool)) or v is None}
        features.append({"type": "Feature", "geometry": mapping(source.geometry), "properties": props})
    provenance = {
        "source_files": {
            k: {"path": str(p.relative_to(ROOT)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size}
            for k, p in files.items()
        },
        "osm_extract": {k: inventory.get(k) for k in ("source", "source_file", "source_file_sha256", "processed_utc")},
        "population_source": cell_data.get("population_source"),
        "population_year": cell_data.get("population_year"),
        "population_boundary_total": cell_data.get("population_total"),
        "population_allocation_method": cell_data.get("method"),
    }
    summary = {
        "schema_version": 2, "analysis_version": "population-weighted-road-criticality-v2",
        "study_id": study_id, "study_area": old_metrics.get("study_area"),
        "generated_utc": datetime.now(UTC).isoformat(),
        "scenario_type": "hypothetical_single_physical_road_link_disruption",
        "network": graph_meta, "provenance": provenance,
        "demand": {
            "population_cells": len(cell_data["cells"]),
            "population_weight_on_routable_nodes": sum(demand.values()),
            "population_weight_not_on_graph_nodes": excluded_pop,
            "population_source": cell_data.get("population_source"),
            "population_year": cell_data.get("population_year"),
        },
        "healthcare": {
            "mapped_osm_healthcare_features": len(facility_records),
            "unique_snapped_healthcare_nodes": len(set(facility_nodes.values())),
            "facility_snap_median_m": float(pd.Series([r["snap_distance_m"] for r in facility_records]).median()),
            "facility_snap_p90_m": float(pd.Series([r["snap_distance_m"] for r in facility_records]).quantile(.9)),
            "facility_snap_over_100m": sum(r["snap_distance_m"] > 100 for r in facility_records),
            "facility_records": facility_records,
            "limitations": ["OSM healthcare features are not a verified census and do not encode capacity, opening status or clinical capability.", "Facility snaps are nearest-node proxies, not surveyed entrances."],
        },
        "baseline_access": base,
        "existing_distance_analysis": {
            "population_weighted_mean_nearest_healthcare_network_distance_m": old_metrics.get("population_weighted_mean_nearest_healthcare_distance_baseline_m"),
            "note": "Existing metric is shortest network distance; this analysis estimates travel time using explicit speed assumptions. They are not interchangeable.",
        },
        "single_link_disruption_method": {
            "candidate_screen": f"Top {MAX_CANDIDATES} physical links by population assigned to one deterministic baseline shortest-time path to nearest mapped healthcare feature.",
            "evaluated_candidate_count": len(rows),
            "ranking": "Population-weighted added person-minutes with a 60-minute penalty per newly unreachable person; then newly unreachable population, population with over five-minute added time, then baseline route load.",
            "unreachable_penalty_sensitivity_min": list(PENALTIES_MIN),
            "independent_scenarios_non_additive": True,
            "path_load_note": "Deterministic single-path load is a lower-bound proxy where equal-cost alternatives exist.",
        },
        "redundancy": {
            "method": "For each demand road-node origin, count tested high-demand candidate-link failures that cause disconnection or more than five minutes of added travel time. This is not a full edge-disjoint-path count.",
            "population_nodes_with_tested_failures": len(redundancy),
            "population_weighted_failure_tolerance_share_pct": sum(r["population_weight"]*r["tested_failure_tolerance_share_pct"] for r in redundancy)/sum(r["population_weight"] for r in redundancy) if redundancy else None,
        },
        "edge_disjoint_redundancy": edge_redundancy_summary,
        "redundancy_aware_criticality_score": criticality_score_summary,
        "sensitivity": {
            "unreachable_penalty_top_10_segment_keys": penalty_top10,
            "road_class_default_speed_factors": speed_sensitivity,
            "population_snap_thresholds": snap_sensitivity,
            "interpretation": "Only road-class default speeds vary by +/-20%; explicit OSM maxspeed values remain fixed. Snap tests exclude population cells above the stated nearest-node offset.",
        },
        "critical_links": rows,
        "intervention_priorities": rows[:30],
        "limitations": [
            "Road-class speeds are assumptions, not observed traffic or emergency-vehicle speeds; numeric OSM maxspeed tags may be incomplete or stale.",
            "Healthcare locations are OSM-mapped; capacity, service quality, opening hours, referral patterns and patient choice are not modelled.",
            "WorldPop 100 m cells are modelled population estimates, not household locations or census counts.",
            "Population and facility snaps are nearest graph nodes, not surveyed entrances.",
            "Only top demand-loaded baseline shortest-time path links are individually simulated; this is a screened subset, not exhaustive failure enumeration.",
            "The graph is a motor-vehicle access proxy; explicit restricted/unknown access tags are excluded, but OSM access tagging may be incomplete.",
            "A route in the graph does not prove physical passability or emergency response feasibility.",
            "Disconnected components and demand outside the routable graph do not prove real communities are isolated.",
            "No flood observations, observed closures, or hydraulic conditions are inferred.",
            "The network includes a 2 km context buffer; population weights are clipped to the study boundary.",
        ],
    }
    return (
        summary,
        rows,
        redundancy,
        edge_redundancy_rows,
        edge_redundancy_geojson,
        single_route_path_load_rows,
        cell_rows,
        {"type": "FeatureCollection", "name": f"{study_id}_critical_links", "features": features},
        redundancy_geojson,
    )


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    summaries = {}
    for study_id, cfg in STUDIES.items():
        (
            summary,
            rows,
            redundancy,
            edge_redundancy_rows,
            edge_redundancy_geojson,
            single_route_path_load_rows,
            cells,
            geojson,
            redundancy_geojson,
        ) = run_study(study_id, cfg)
        summaries[study_id] = summary
        (OUTPUT / f"{study_id}_criticality_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        (OUTPUT / f"{study_id}_critical_links.geojson").write_text(json.dumps(geojson, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        (OUTPUT / f"{study_id}_population_redundancy.geojson").write_text(json.dumps(redundancy_geojson, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        pd.DataFrame(rows).to_csv(OUTPUT / f"{study_id}_road_link_criticality.csv", index=False)
        pd.DataFrame(redundancy).to_csv(OUTPUT / f"{study_id}_population_redundancy.csv", index=False)
        pd.DataFrame(edge_redundancy_rows).to_csv(
            OUTPUT / f"{study_id}_population_edge_redundancy.csv", index=False
        )
        pd.DataFrame(single_route_path_load_rows).to_csv(
            OUTPUT / f"{study_id}_population_single_route_path_load_by_link.csv", index=False
        )
        (OUTPUT / f"{study_id}_population_edge_redundancy.geojson").write_text(
            json.dumps(edge_redundancy_geojson, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        pd.DataFrame(cells).to_csv(OUTPUT / f"{study_id}_population_access_baseline.csv", index=False)
    cross = {
        "schema_version": 2, "analysis_version": "population-weighted-road-criticality-v2",
        "generated_utc": datetime.now(UTC).isoformat(), "studies": summaries,
        "comparison_note": "Savar and Bhayli are separate case studies; compare rates and methods, not raw population totals.",
    }
    (OUTPUT / "criticality_summary.json").write_text(json.dumps(cross, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    lines = ["# Population-weighted road criticality and healthcare-access resilience v2", "", "Modelled network screening. Each road-link disruption is hypothetical and evaluated independently. Rankings measure consequence and topological dependence, not failure probability or hazard risk. Edge-disjoint route counts are capped at two and represent physical road-segment connectivity, not traffic capacity.", ""]
    for _sid, s in summaries.items():
        b = s["baseline_access"]
        lines += [
            f"## {s['study_area']}", "",
            f"- Routable modelled population weight: {s['demand']['population_weight_on_routable_nodes']:,.1f}.",
            f"- Mapped OSM healthcare features: {s['healthcare']['mapped_osm_healthcare_features']}.",
            f"- Weighted mean nearest-healthcare travel time among reachable demand: {b['population_weighted_mean_travel_time_min_reachable_only']:.2f} min.",
            f"- Directed-route population share: {b['reachable_population_share_pct']:.2f}%.",
            f"- Individually tested high-demand links: {len(s['critical_links'])}.",
            f"- All baseline-reachable demand graph nodes tested for directed edge redundancy: {s['edge_disjoint_redundancy']['population_origins_tested']}.",
            f"- One edge-disjoint healthcare route: {s['edge_disjoint_redundancy']['single_edge_disjoint_route_origins']} origins; {s['edge_disjoint_redundancy']['population_weight_single_route_share_pct_of_tested']:.2f}% of tested population weight.",
            f"- Distinct links on deterministic fastest paths of one-route origins: {s['edge_disjoint_redundancy']['single_route_origin_path_load_segment_count']}.",
            f"- Top redundancy-aware link: {s['critical_links'][0]['segment_key']}; score {s['critical_links'][0]['criticality_score_0_100']:.1f}/100; access loss {s['critical_links'][0]['access_loss_population_minutes_penalty_60']:,.1f} person-minutes; one-route origin path-load population {s['critical_links'][0]['single_route_origin_baseline_path_load_population']:,.1f}.", "",
        ]
    lines += ["## Limitations", "", "Road-class speeds are assumptions; healthcare features are OSM-mapped, not verified service inventories; population weights are WorldPop estimates; snaps are nearest-node proxies; candidate failures are independent and non-additive; no observed flood or closure is inferred.", ""]
    (OUTPUT / "criticality_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({sid: {"baseline": s["baseline_access"], "top_link": s["critical_links"][0]} for sid,s in summaries.items()}, indent=2))


if __name__ == "__main__":
    main()
