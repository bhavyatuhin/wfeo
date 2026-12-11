"""Recompute road-network disruption scenarios from committed OSM GeoJSON inputs.

This module measures network distance only. It does not infer flood extent, road passability,
hydraulic capacity, emergency travel time or a real-world road closure.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import networkx as nx
import pandas as pd
from pyproj import Transformer

from app.network.scenarios import SCENARIOS

MAX_NODE_ENDPOINT_SPREAD_M = 1.0


def normalize_id(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    try:
        number = float(value)
        if math.isfinite(number) and number.is_integer():
            return str(int(number))
    except (TypeError, ValueError):
        pass
    return str(value)


def tag_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip().lower()


def access_is_routable(row: Any) -> bool:
    """Apply OSM motor-vehicle access tags from most to least specific."""
    allowed = {"yes", "permissive", "destination", "designated", "official", "permit"}
    conditional_keys = (
        "motorcar:conditional",
        "motor_vehicle:conditional",
        "vehicle:conditional",
        "access:conditional",
    )
    # A static network cannot determine whether a time/condition-specific restriction applies.
    if any(tag_text(row.get(key)) for key in conditional_keys):
        return False
    for key in ("motorcar", "motor_vehicle", "vehicle", "access"):
        value = tag_text(row.get(key))
        if value:
            return value in allowed
    return True


def oneway_direction(
    value: Any,
    junction_value: Any = None,
    highway_value: Any = None,
    conditional_value: Any = None,
) -> str:
    if tag_text(conditional_value):
        return "unknown"
    tag = tag_text(value)
    if tag in {"yes", "true", "1"}:
        return "forward"
    if tag == "-1":
        return "reverse"
    if tag in {"no", "false", "0"}:
        return "both"
    if not tag:
        implicit_oneway = tag_text(junction_value) in {"roundabout", "circular"} or tag_text(
            highway_value
        ) in {"motorway", "motorway_link"}
        return "forward" if implicit_oneway else "both"
    return "unknown"


def facility_access_point(geometry: Any) -> Any:
    if geometry is None or geometry.is_empty:
        return None
    return geometry if geometry.geom_type == "Point" else geometry.representative_point()


def build_graph(
    roads: gpd.GeoDataFrame, *, coordinate_method: str = "median"
) -> tuple[nx.MultiDiGraph, dict[str, Any]]:
    if coordinate_method not in {"mean", "median"}:
        raise ValueError("coordinate_method must be 'mean' or 'median'")
    graph = nx.MultiDiGraph()
    all_endpoint_samples: dict[str, list[tuple[float, float]]] = defaultdict(list)
    routable_endpoint_samples: dict[str, list[tuple[float, float]]] = defaultdict(list)
    skipped = 0
    invalid_geometry_features = 0
    zero_length_features = 0
    duplicate_geometry_features = 0
    seen_geometries: set[tuple[tuple[float, float], ...]] = set()
    oneway_counts = {"forward": 0, "reverse": 0, "both": 0, "unknown": 0}
    unknown_direction_features = 0
    access_restricted_features = 0
    routable_road_features = 0
    road_class_counts: dict[str, int] = defaultdict(int)

    for index, row in roads.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty or geom.geom_type != "LineString":
            skipped += 1
            continue
        if not geom.is_valid:
            invalid_geometry_features += 1
            skipped += 1
            continue
        u = normalize_id(row.get("u"))
        v = normalize_id(row.get("v"))
        coords = list(geom.coords)
        if u is None or v is None or len(coords) < 2:
            skipped += 1
            continue
        start = (float(coords[0][0]), float(coords[0][1]))
        end = (float(coords[-1][0]), float(coords[-1][1]))
        length_m = float(geom.length)
        if not math.isfinite(length_m) or length_m <= 0:
            zero_length_features += 1
            skipped += 1
            continue

        all_endpoint_samples[u].append(start)
        all_endpoint_samples[v].append(end)
        geometry_key = tuple((float(x), float(y)) for x, y in coords)
        canonical_geometry = min(geometry_key, tuple(reversed(geometry_key)))
        if canonical_geometry in seen_geometries:
            duplicate_geometry_features += 1
        else:
            seen_geometries.add(canonical_geometry)

        way_id = normalize_id(row.get("id"))
        if not access_is_routable(row):
            access_restricted_features += 1
            continue
        direction = oneway_direction(
            row.get("oneway"),
            row.get("junction"),
            row.get("highway"),
            row.get("oneway:conditional"),
        )
        oneway_counts[direction] += 1
        if direction == "unknown":
            unknown_direction_features += 1
            continue

        routable_road_features += 1
        routable_endpoint_samples[u].append(start)
        routable_endpoint_samples[v].append(end)
        highway_value = row.get("highway")
        highway = "" if highway_value is None or pd.isna(highway_value) else str(highway_value)
        road_class_counts[highway or "unspecified"] += 1
        segment_key = f"{way_id}:{u}:{v}:{index}"
        edge = {
            "length_m": length_m,
            "way_id": way_id,
            "source_u": u,
            "source_v": v,
            "segment_key": segment_key,
            "highway": highway,
        }
        coordinates = [(float(x), float(y)) for x, y in coords]
        if direction in {"forward", "both"}:
            graph.add_edge(u, v, **edge, geometry_coords=coordinates)
        if direction in {"reverse", "both"}:
            graph.add_edge(v, u, **edge, geometry_coords=list(reversed(coordinates)))

    spreads = []
    outliers = []
    for node_id, all_points in all_endpoint_samples.items():
        spread = max(
            (
                math.hypot(first[0] - second[0], first[1] - second[1])
                for index, first in enumerate(all_points)
                for second in all_points[index + 1 :]
            ),
            default=0.0,
        )
        spreads.append(spread)
        if spread > MAX_NODE_ENDPOINT_SPREAD_M:
            outliers.append(
                {"node_id": node_id, "spread_m": float(spread), "sample_count": len(all_points)}
            )

        routable_points = routable_endpoint_samples.get(node_id, [])
        if not routable_points:
            continue
        xs = [point[0] for point in routable_points]
        ys = [point[1] for point in routable_points]
        if coordinate_method == "mean":
            x = sum(xs) / len(xs)
            y = sum(ys) / len(ys)
        else:
            x = float(pd.Series(xs).median())
            y = float(pd.Series(ys).median())
        graph.add_node(
            node_id,
            x=float(x),
            y=float(y),
            coordinate_spread_m=float(spread),
            coordinate_sample_count=len(all_points),
            routable_coordinate_sample_count=len(routable_points),
        )

    if graph.number_of_nodes() == 0 or graph.number_of_edges() == 0:
        raise ValueError("Road GeoJSON did not produce a routable graph.")
    weak_component_sizes = sorted(
        (len(component) for component in nx.weakly_connected_components(graph)),
        reverse=True,
    )
    strong_component_sizes = sorted(
        (len(component) for component in nx.strongly_connected_components(graph)),
        reverse=True,
    )
    return graph, {
        "road_features": int(len(roads)),
        "routable_road_features": routable_road_features,
        "unknown_direction_features": unknown_direction_features,
        "access_restricted_features": access_restricted_features,
        "unique_osm_node_ids": len(all_endpoint_samples),
        "nodes": graph.number_of_nodes(),
        "directed_edges": graph.number_of_edges(),
        "weakly_connected_components": len(weak_component_sizes),
        "largest_weak_component_nodes": weak_component_sizes[0] if weak_component_sizes else 0,
        "strongly_connected_components": len(strong_component_sizes),
        "largest_strong_component_nodes": (
            strong_component_sizes[0] if strong_component_sizes else 0
        ),
        "isolated_nodes": len(list(nx.isolates(graph))),
        "zero_in_degree_nodes": sum(graph.in_degree(node) == 0 for node in graph),
        "zero_out_degree_nodes": sum(graph.out_degree(node) == 0 for node in graph),
        "oneway_segment_counts": oneway_counts,
        "road_class_counts": dict(sorted(road_class_counts.items())),
        "duplicate_geometry_features": duplicate_geometry_features,
        "invalid_geometry_features": invalid_geometry_features,
        "zero_length_features": zero_length_features,
        "skipped_road_features": skipped,
        "nodes_spread_over_1m": len(outliers),
        "maximum_node_coordinate_spread_m": max(spreads, default=0.0),
        "node_coordinate_outliers": outliers,
    }


def validate_graph_topology(graph_quality: dict[str, Any]) -> None:
    """Do not route through ambiguous reused OSM node identifiers."""
    count = int(graph_quality.get("nodes_spread_over_1m", 0))
    if count:
        maximum = float(graph_quality.get("maximum_node_coordinate_spread_m", 0.0))
        raise ValueError(
            f"Refusing to route: {count} OSM node IDs have endpoint disagreement over "
            f"{MAX_NODE_ENDPOINT_SPREAD_M:.1f} m (maximum {maximum:.3f} m). "
            "Audit the road topology before recomputing routes."
        )


def nearest_node(point: Any, graph: nx.MultiDiGraph) -> tuple[str, float]:
    best_id = None
    best_distance = float("inf")
    x, y = float(point.x), float(point.y)
    for node_id, attrs in graph.nodes(data=True):
        distance = math.hypot(x - attrs["x"], y - attrs["y"])
        if distance < best_distance:
            best_id = node_id
            best_distance = distance
    if best_id is None:
        raise ValueError("Cannot snap to an empty road graph.")
    return str(best_id), float(best_distance)


def route_result(
    graph: nx.MultiDiGraph, source: str, target: str, closure_segment_keys: set[str] | None = None
) -> dict[str, Any]:
    try:
        path = nx.shortest_path(graph, source, target, weight="length_m")
        distance = float(nx.shortest_path_length(graph, source, target, weight="length_m"))
        uses_closed = False
        path_coordinates: list[tuple[float, float]] = []
        maximum_endpoint_adjustment_m = 0.0
        for u, v in zip(path[:-1], path[1:], strict=False):
            options = graph.get_edge_data(u, v, default={})
            if not options:
                continue
            chosen = min(options.values(), key=lambda edge: edge["length_m"])
            if closure_segment_keys and chosen.get("segment_key") in closure_segment_keys:
                uses_closed = True
            segment_coordinates = chosen.get("geometry_coords")
            if not segment_coordinates:
                source_node = graph.nodes[u]
                target_node = graph.nodes[v]
                if all(key in source_node and key in target_node for key in ("x", "y")):
                    segment_coordinates = [
                        (source_node["x"], source_node["y"]),
                        (target_node["x"], target_node["y"]),
                    ]
                else:
                    segment_coordinates = []
            if segment_coordinates and len(segment_coordinates) >= 2:
                segment_coordinates = list(segment_coordinates)
                source_node = graph.nodes[u]
                target_node = graph.nodes[v]
                if all(key in source_node and key in target_node for key in ("x", "y")):
                    snapped_start = (float(source_node["x"]), float(source_node["y"]))
                    snapped_end = (float(target_node["x"]), float(target_node["y"]))
                    maximum_endpoint_adjustment_m = max(
                        maximum_endpoint_adjustment_m,
                        math.dist(segment_coordinates[0], snapped_start),
                        math.dist(segment_coordinates[-1], snapped_end),
                    )
                    if maximum_endpoint_adjustment_m > MAX_NODE_ENDPOINT_SPREAD_M:
                        raise ValueError(
                            "Route geometry endpoint differs from its OSM graph node by "
                            f"more than {MAX_NODE_ENDPOINT_SPREAD_M:.1f} m."
                        )
                    segment_coordinates[0] = snapped_start
                    segment_coordinates[-1] = snapped_end
            if path_coordinates and segment_coordinates:
                junction_gap = math.dist(path_coordinates[-1], segment_coordinates[0])
                if junction_gap > 1e-6:
                    raise ValueError(
                        f"Route geometry is discontinuous at graph node {u}: "
                        f"{junction_gap:.6f} m gap after endpoint snapping."
                    )
                path_coordinates.extend(segment_coordinates[1:])
            else:
                path_coordinates.extend(segment_coordinates)
        return {
            "status": "reachable",
            "distance_m": distance,
            "edge_count": max(0, len(path) - 1),
            "uses_closure_segment": uses_closed,
            "path_coordinates": path_coordinates,
            "geometry_endpoint_adjustment_max_m": maximum_endpoint_adjustment_m,
        }
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return {
            "status": "unreachable",
            "distance_m": None,
            "edge_count": None,
            "uses_closure_segment": None,
            "path_coordinates": [],
            "geometry_endpoint_adjustment_max_m": None,
        }


def compare_routes(
    baseline: dict[str, Any], disrupted: dict[str, Any]
) -> tuple[float | None, float | None, str]:
    if baseline["status"] != "reachable":
        return None, None, "baseline_unreachable"
    if disrupted["status"] != "reachable":
        return None, None, "newly_unreachable"
    delta = float(disrupted["distance_m"] - baseline["distance_m"])
    pct = 100.0 * delta / baseline["distance_m"] if baseline["distance_m"] > 0 else None
    return delta, pct, "longer" if delta > 0.01 else "unchanged_or_shorter"


def _direction_summary(rows: list[dict[str, Any]], direction: str) -> dict[str, Any]:
    base_key = f"{direction}_baseline_status"
    closure_key = f"{direction}_closure_status"
    effect_key = f"{direction}_effect"
    detour_key = f"{direction}_detour_m"
    detours = [float(row[detour_key]) for row in rows if row[detour_key] is not None]
    affected = [float(row[detour_key]) for row in rows if row[effect_key] == "longer"]
    return {
        "baseline_reachable": sum(row[base_key] == "reachable" for row in rows),
        "closure_reachable": sum(row[closure_key] == "reachable" for row in rows),
        "newly_unreachable": sum(
            row[base_key] == "reachable" and row[closure_key] == "unreachable" for row in rows
        ),
        "facilities_with_longer_routes": len(affected),
        "median_detour_m_all_routes": float(pd.Series(detours).median()) if detours else None,
        "median_detour_m_affected_routes": (
            float(pd.Series(affected).median()) if affected else None
        ),
        "maximum_detour_m": max(detours) if detours else None,
    }


def list_scenarios(data_dir: Path) -> dict[str, Any]:
    scenarios = []
    for scenario_id, config in SCENARIOS.items():
        required = [config["roads_path"], config["facilities_path"]]
        if config.get("origin_path"):
            required.append(config["origin_path"])
        missing = [path for path in required if not (data_dir / path).is_file()]
        scenarios.append(
            {
                "scenario_id": scenario_id,
                "name": config["name"],
                "study_id": config["study_id"],
                "description": config["description"],
                "available": not missing,
                "missing_inputs": missing,
                "closure": config["closure"],
                "limitations": config["limitations"],
            }
        )
    return {"scenarios": scenarios}


def run_scenario(scenario_id: str, *, data_dir: Path) -> dict[str, Any]:
    data_dir = Path(data_dir).resolve()
    if scenario_id not in SCENARIOS:
        raise KeyError(scenario_id)
    config = SCENARIOS[scenario_id]
    roads_path = data_dir / config["roads_path"]
    facilities_path = data_dir / config["facilities_path"]
    origin_path = data_dir / config["origin_path"] if config.get("origin_path") else None
    for path in (roads_path, facilities_path, origin_path):
        if path is not None and not path.is_file():
            raise FileNotFoundError(path)

    roads = gpd.read_file(roads_path)
    facilities = gpd.read_file(facilities_path)
    if roads.crs is None or facilities.crs is None:
        raise ValueError("Road and facility GeoJSON files must declare a CRS.")
    metric_crs = config["metric_crs"]
    roads_m = roads.to_crs(metric_crs)
    facilities_m = facilities.to_crs(metric_crs)
    graph, graph_quality = build_graph(
        roads_m, coordinate_method=config.get("node_coordinate_method", "median")
    )
    validate_graph_topology(graph_quality)

    if config.get("origin_node_id"):
        origin_node = str(config["origin_node_id"])
        origin_snap_m = float(config.get("origin_snap_distance_m", 0.0))
        if origin_node not in graph:
            raise ValueError(f"Configured origin node {origin_node} is absent from the road graph.")
    else:
        origin_gdf = gpd.read_file(origin_path)
        if origin_gdf.crs is None or origin_gdf.empty:
            raise ValueError("Origin point file is empty or has no CRS.")
        origin_geom = origin_gdf.to_crs(metric_crs).geometry.iloc[0]
        if origin_geom.geom_type != "Point":
            origin_geom = origin_geom.representative_point()
        origin_node, origin_snap_m = nearest_node(origin_geom, graph)

    closure = config["closure"]
    closure_edges = []
    for u, v, key, data in list(graph.edges(keys=True, data=True)):
        if data.get("way_id") != str(closure["way_id"]):
            continue
        if closure.get("u") and closure.get("v"):
            pair = {str(closure["u"]), str(closure["v"])}
            if {str(data["source_u"]), str(data["source_v"])} != pair:
                continue
        closure_edges.append((u, v, key, data))
    if not closure_edges:
        raise ValueError("Configured closure edge/way was not found in the road graph.")

    closure_segment_keys = {data["segment_key"] for _, _, _, data in closure_edges}
    graph_closed = graph.copy()
    for u, v, key, _ in closure_edges:
        graph_closed.remove_edge(u, v, key)

    facilities_rows = []
    for _, row in facilities_m.iterrows():
        access_point = facility_access_point(row.geometry)
        if access_point is None:
            continue
        facility_node, snap_m = nearest_node(access_point, graph)
        facility_id = normalize_id(row.get("id")) or normalize_id(row.get("osm_id")) or "unknown"
        name = row.get("name")
        category = row.get("facility_category")
        if category is None or pd.isna(category) or not str(category).strip():
            category = row.get("healthcare")
        if category is None or pd.isna(category) or not str(category).strip():
            category = row.get("amenity")
        facilities_rows.append(
            {
                "facility_id": facility_id,
                "facility_name": (
                    str(name)
                    if name is not None and not pd.isna(name) and str(name).strip()
                    else "Unnamed facility"
                ),
                "facility_category": (
                    str(category)
                    if category is not None and not pd.isna(category)
                    else "unspecified"
                ),
                "facility_node": facility_node,
                "facility_snap_distance_m": snap_m,
                "facility_snap_method": (
                    "mapped_point"
                    if row.geometry.geom_type == "Point"
                    else "polygon_representative_point"
                ),
            }
        )

    results = []
    for facility in facilities_rows:
        origin_to_facility_base = route_result(
            graph, origin_node, facility["facility_node"], closure_segment_keys
        )
        origin_to_facility_closed = route_result(
            graph_closed, origin_node, facility["facility_node"]
        )
        facility_to_origin_base = route_result(
            graph, facility["facility_node"], origin_node, closure_segment_keys
        )
        facility_to_origin_closed = route_result(
            graph_closed, facility["facility_node"], origin_node
        )
        for direction, baseline, disrupted in (
            ("origin_to_facility", origin_to_facility_base, origin_to_facility_closed),
            ("facility_to_origin", facility_to_origin_base, facility_to_origin_closed),
        ):
            delta, pct, effect = compare_routes(baseline, disrupted)
            facility[f"{direction}_baseline_status"] = baseline["status"]
            facility[f"{direction}_baseline_distance_m"] = baseline["distance_m"]
            facility[f"{direction}_baseline_uses_closure_segment"] = baseline[
                "uses_closure_segment"
            ]
            facility[f"{direction}_closure_status"] = disrupted["status"]
            facility[f"{direction}_closure_distance_m"] = disrupted["distance_m"]
            facility[f"{direction}_detour_m"] = delta
            facility[f"{direction}_detour_percent"] = pct
            facility[f"{direction}_effect"] = effect
            facility[f"{direction}_baseline_path_coordinates"] = baseline["path_coordinates"]
            facility[f"{direction}_closure_path_coordinates"] = disrupted["path_coordinates"]
        results.append(facility)

    transformer = Transformer.from_crs(metric_crs, "EPSG:4326", always_xy=True)

    def to_lon_lat(coordinates: list[tuple[float, float]]) -> list[list[float]]:
        transformed = []
        for x, y in coordinates:
            lon, lat = transformer.transform(x, y)
            transformed.append([round(float(lon), 7), round(float(lat), 7)])
        return transformed

    route_features: list[dict[str, Any]] = []
    affected = sorted(
        (row for row in results if row["origin_to_facility_effect"] == "longer"),
        key=lambda row: float(row["origin_to_facility_detour_m"] or 0.0),
        reverse=True,
    )
    for facility in affected[:5]:
        for route_type, path_key, distance_key in (
            (
                "baseline",
                "origin_to_facility_baseline_path_coordinates",
                "origin_to_facility_baseline_distance_m",
            ),
            (
                "alternative",
                "origin_to_facility_closure_path_coordinates",
                "origin_to_facility_closure_distance_m",
            ),
        ):
            coordinates = facility[path_key]
            if len(coordinates) < 2:
                continue
            route_features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": to_lon_lat(coordinates)},
                    "properties": {
                        "route_type": route_type,
                        "facility_id": facility["facility_id"],
                        "facility_name": facility["facility_name"],
                        "distance_m": facility[distance_key],
                        "detour_m": facility["origin_to_facility_detour_m"],
                    },
                }
            )

    unique_closed_segments = {
        data["segment_key"]: data["length_m"] for _, _, _, data in closure_edges
    }
    target_length = sum(unique_closed_segments.values())
    for segment_key in unique_closed_segments:
        edge_data = next(
            data for _, _, _, data in closure_edges if data["segment_key"] == segment_key
        )
        coordinates = edge_data.get("geometry_coords", [])
        if len(coordinates) >= 2:
            route_features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": to_lon_lat(coordinates)},
                    "properties": {
                        "route_type": "closed-link",
                        "way_id": edge_data.get("way_id"),
                        "segment_key": segment_key,
                    },
                }
            )
    for row in results:
        for direction in ("origin_to_facility", "facility_to_origin"):
            row.pop(f"{direction}_baseline_path_coordinates", None)
            row.pop(f"{direction}_closure_path_coordinates", None)
            row.pop("facility_node", None)
    closure_oneway = sorted(
        {
            oneway_direction(
                row.get("oneway"),
                row.get("junction"),
                row.get("highway"),
                row.get("oneway:conditional"),
            )
            for _, row in roads_m.iterrows()
            if normalize_id(row.get("id")) == str(closure["way_id"])
        }
    )
    closed_weak_component_sizes = sorted(
        (len(component) for component in nx.weakly_connected_components(graph_closed)),
        reverse=True,
    )
    closed_strong_component_sizes = sorted(
        (len(component) for component in nx.strongly_connected_components(graph_closed)),
        reverse=True,
    )
    facility_snap_distances = [float(row["facility_snap_distance_m"]) for row in results]
    return {
        "scenario_id": scenario_id,
        "scenario_name": config["name"],
        "study_id": config["study_id"],
        "generated_utc": datetime.now(UTC).isoformat(),
        "scenario_assumption": config["description"],
        "origin": {
            "node_id": origin_node,
            "snap_distance_m": origin_snap_m,
            "location_basis": config["origin_basis"],
        },
        "closure": {
            **closure,
            "directed_edges_removed": len(closure_edges),
            "physical_segments_removed": len(closure_segment_keys),
            "total_removed_edge_length_m": target_length,
            "oneway_tags": closure_oneway,
        },
        "graph": {
            **graph_quality,
            "directed_edges_after_closure": graph_closed.number_of_edges(),
            "weakly_connected_components_after_closure": len(closed_weak_component_sizes),
            "largest_weak_component_nodes_after_closure": (
                closed_weak_component_sizes[0] if closed_weak_component_sizes else 0
            ),
            "strongly_connected_components_after_closure": len(closed_strong_component_sizes),
            "largest_strong_component_nodes_after_closure": (
                closed_strong_component_sizes[0] if closed_strong_component_sizes else 0
            ),
            "isolated_nodes_after_closure": len(list(nx.isolates(graph_closed))),
            "zero_in_degree_nodes_after_closure": sum(
                graph_closed.in_degree(node) == 0 for node in graph_closed
            ),
            "zero_out_degree_nodes_after_closure": sum(
                graph_closed.out_degree(node) == 0 for node in graph_closed
            ),
        },
        "facility_count": len(results),
        "facility_snap_summary": {
            "count": len(facility_snap_distances),
            "median_m": float(pd.Series(facility_snap_distances).median())
            if facility_snap_distances
            else None,
            "p90_m": float(pd.Series(facility_snap_distances).quantile(0.9))
            if facility_snap_distances
            else None,
            "maximum_m": max(facility_snap_distances) if facility_snap_distances else None,
            "over_50m": sum(distance > 50 for distance in facility_snap_distances),
            "over_100m": sum(distance > 100 for distance in facility_snap_distances),
            "over_250m": sum(distance > 250 for distance in facility_snap_distances),
        },
        "directions": {
            "origin_to_facility": _direction_summary(results, "origin_to_facility"),
            "facility_to_origin": _direction_summary(results, "facility_to_origin"),
        },
        "routes": results,
        "route_geometries": {"type": "FeatureCollection", "features": route_features},
        "limitations": config["limitations"],
        "input_paths": {
            "roads": str(roads_path.relative_to(data_dir)),
            "facilities": str(facilities_path.relative_to(data_dir)),
            "origin": str(origin_path.relative_to(data_dir)) if origin_path else None,
        },
    }
