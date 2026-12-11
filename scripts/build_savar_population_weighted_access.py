from __future__ import annotations

import hashlib
import json
import math
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from shapely.geometry import box

from facility_taxonomy import SERVICE_GROUPS, classify_osm_healthcare_tags

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "data/manifests/savar_population_access_config_v2.json"
ANALYSIS_CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
BOUNDARY_PATH = ROOT / "data/boundaries/savar_study_area.geojson"
ROADS_PATH = ROOT / "data/processed/savar/transport_network/savar_roads_buffer_2km.geojson"
FACILITIES_PATH = (
    ROOT / "data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson"
)
NETWORK_INVENTORY_PATH = (
    ROOT / "data/processed/savar/transport_network/savar_osm_buffer_2km_inventory.json"
)
POPULATION_PATH = ROOT / "data/raw/population/worldpop/savar_2025_100m.tif"
OUTPUT_DIR = (
    ROOT / "data/processed/savar/engineering/population_weighted_access_v2"
)
MANIFEST_PATH = ROOT / "data/manifests/worldpop_savar_2025_100m_population_access_v2.json"
PREVIOUS_MANIFEST_PATH = ROOT / "data/processed/savar/engineering/population_weighted_access_v1/worldpop_manifest.json"
WORLDPOP_RASTER_ENDPOINT = "https://api.worldpop.org/v3/raster"
WORLDPOP_YEAR = int(ANALYSIS_CONFIG["population_year"])
WORLDPOP_RESOLUTION = str(ANALYSIS_CONFIG["population_resolution"])
NETWORK_BUFFER_M = int(ANALYSIS_CONFIG["network_buffer_m"])
ANALYSIS_REVISION = int(ANALYSIS_CONFIG["analysis_revision"])
METRIC_CRS = "EPSG:32646"
CLOSURE_WAY_ID = str(ANALYSIS_CONFIG["closure_way_id"])
CLOSURE_FROM_NODE_ID = str(ANALYSIS_CONFIG["closure_from_node_id"])
CLOSURE_TO_NODE_ID = str(ANALYSIS_CONFIG["closure_to_node_id"])
CLOSURE_NODE_PAIR = {CLOSURE_FROM_NODE_ID, CLOSURE_TO_NODE_ID}
EXPECTED_CLOSURE_LENGTH_M = float(
    ANALYSIS_CONFIG["expected_closure_segment_length_m"]
)
CLOSURE_LENGTH_TOLERANCE_M = float(
    ANALYSIS_CONFIG["closure_segment_length_tolerance_m"]
)
SUPER_SOURCE = "__worldpop_healthcare_super_source__"


def load_network_helpers() -> tuple[Any, Any]:
    import sys

    backend_path = str(ROOT / "backend")
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)
    from app.network.disruption import build_graph, facility_access_point

    return build_graph, facility_access_point


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_population_raster(boundary: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "geojson": boundary,
        "year": WORLDPOP_YEAR,
        "resolution": WORLDPOP_RESOLUTION,
        "layer": "population",
    }
    request = urllib.request.Request(
        WORLDPOP_RASTER_ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "R-ACCESS-WFEO-Research/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        content_type = response.headers.get("Content-Type", "")
        if "image/tiff" not in content_type.lower() and "application/octet-stream" not in content_type.lower():
            body = response.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"WorldPop API did not return a GeoTIFF: {content_type}: {body[:2000]}")
        total_population = response.headers.get("X-Total-Population")
        area_km2 = response.headers.get("X-Area-Km2")
        if total_population is None or area_km2 is None:
            raise RuntimeError("WorldPop raster response omitted exact population/area headers.")
        POPULATION_PATH.parent.mkdir(parents=True, exist_ok=True)
        POPULATION_PATH.write_bytes(response.read())
    return {
        "endpoint": WORLDPOP_RASTER_ENDPOINT,
        "request": payload,
        "data_year": WORLDPOP_YEAR,
        "resolution": WORLDPOP_RESOLUTION,
        "total_population_api": float(total_population),
        "area_km2_api": float(area_km2),
        "content_type": content_type,
    }


def weighted_quantile(values: list[float], weights: list[float], quantile: float) -> float | None:
    if not values or not weights or len(values) != len(weights):
        return None
    if not 0 <= quantile <= 1:
        raise ValueError("quantile must be between 0 and 1")
    order = np.argsort(np.asarray(values, dtype=float))
    sorted_values = np.asarray(values, dtype=float)[order]
    sorted_weights = np.asarray(weights, dtype=float)[order]
    cumulative = np.cumsum(sorted_weights)
    if cumulative[-1] <= 0:
        return None
    index = int(np.searchsorted(cumulative, quantile * cumulative[-1], side="left"))
    return float(sorted_values[min(index, len(sorted_values) - 1)])


def closure_edge_audit(graph: nx.MultiDiGraph) -> dict[str, Any]:
    matches = [
        (u, v, data)
        for u, v, data in graph.edges(data=True)
        if str(data.get("way_id")) == CLOSURE_WAY_ID
        and {str(u), str(v)} == CLOSURE_NODE_PAIR
    ]
    if not matches:
        raise ValueError(
            "Configured N5 closure edge was not found by exact way and endpoint IDs."
        )
    lengths = {round(float(data["length_m"]), 3) for _, _, data in matches}
    if len(lengths) != 1:
        raise ValueError(f"Conflicting lengths found for the N5 closure edge: {lengths}")
    length_m = lengths.pop()
    if abs(length_m - EXPECTED_CLOSURE_LENGTH_M) > CLOSURE_LENGTH_TOLERANCE_M:
        raise ValueError(
            f"Configured N5 edge length {length_m:.3f} m differs from expected "
            f"{EXPECTED_CLOSURE_LENGTH_M:.3f} m by more than "
            f"{CLOSURE_LENGTH_TOLERANCE_M:.3f} m."
        )
    return {
        "way_id": CLOSURE_WAY_ID,
        "from_node_id": CLOSURE_FROM_NODE_ID,
        "to_node_id": CLOSURE_TO_NODE_ID,
        "directed_edge_count": len(matches),
        "physical_segment_count": 1,
        "segment_length_m": length_m,
    }


def build_simple_digraph(graph: nx.MultiDiGraph, closed: bool) -> tuple[nx.DiGraph, int]:
    directed = nx.DiGraph()
    removed = 0
    for u, v, data in graph.edges(data=True):
        if (
            closed
            and str(data.get("way_id")) == CLOSURE_WAY_ID
            and {str(u), str(v)} == CLOSURE_NODE_PAIR
        ):
            removed += 1
            continue
        length = float(data["length_m"])
        if not directed.has_edge(u, v) or length < directed[u][v]["length_m"]:
            directed.add_edge(u, v, length_m=length)
    for node, attrs in graph.nodes(data=True):
        directed.add_node(node, **attrs)
    return directed, removed


def clean_tag(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    return str(value).strip()


def healthcare_feature_category(row: Any) -> str:
    return classify_osm_healthcare_tags(
        amenity=clean_tag(row.get("amenity")),
        healthcare=clean_tag(row.get("healthcare")),
        emergency=clean_tag(row.get("emergency")),
    )


def facility_snap_status(distance_m: float | None) -> str:
    if distance_m is None:
        return "no_access_point"
    if distance_m <= 50:
        return "within_50m"
    if distance_m <= 100:
        return "50_to_100m"
    if distance_m <= 250:
        return "100_to_250m"
    return "over_250m"


def facility_seeds(
    facilities: gpd.GeoDataFrame,
    graph: nx.MultiDiGraph,
    facility_access_point: Any,
    *,
    require_seed: bool = True,
) -> tuple[list[tuple[str, float]], list[dict[str, Any]]]:
    seeds: dict[str, float] = {}
    diagnostics = []
    for index, row in facilities.iterrows():
        geometry = row.geometry
        point = facility_access_point(geometry)
        geometry_type = geometry.geom_type if geometry is not None else None
        access_method = (
            "point"
            if geometry_type == "Point"
            else "representative_point"
            if geometry_type in {"Polygon", "MultiPolygon"}
            else "unavailable"
        )
        diagnostic = {
            "facility_row": str(index),
            "osm_type": clean_tag(row.get("osm_type")),
            "osm_id": clean_tag(row.get("id")),
            "name": clean_tag(row.get("name")),
            "amenity": clean_tag(row.get("amenity")),
            "healthcare": clean_tag(row.get("healthcare")),
            "emergency": clean_tag(row.get("emergency")),
            "facility_category": healthcare_feature_category(row),
            "source_geometry_type": geometry_type,
            "access_point_method": access_method,
            "nearest_network_node_id": None,
            "snap_distance_m": None,
            "snap_status": "no_access_point",
        }
        if point is None:
            diagnostics.append(diagnostic)
            continue

        best_node: str | None = None
        best_distance = float("inf")
        x, y = float(point.x), float(point.y)
        for node_id, attrs in graph.nodes(data=True):
            distance = math.hypot(x - attrs["x"], y - attrs["y"])
            if distance < best_distance:
                best_node = str(node_id)
                best_distance = distance
        if best_node is not None:
            seeds[best_node] = min(seeds.get(best_node, float("inf")), best_distance)
            diagnostic["nearest_network_node_id"] = best_node
            diagnostic["snap_distance_m"] = round(best_distance, 3)
            diagnostic["snap_status"] = facility_snap_status(best_distance)
        diagnostics.append(diagnostic)

    if not seeds and require_seed:
        raise ValueError("No healthcare-related OSM features could be snapped to the road graph.")
    return sorted(seeds.items()), diagnostics


def multi_source_distances(
    directed: nx.DiGraph, seeds: list[tuple[str, float]], *, reverse: bool
) -> dict[str, float]:
    graph = directed.reverse(copy=True) if reverse else directed.copy()
    graph.add_node(SUPER_SOURCE)
    for node_id, access_distance in seeds:
        graph.add_edge(SUPER_SOURCE, node_id, length_m=float(access_distance))
    return nx.single_source_dijkstra_path_length(
        graph, SUPER_SOURCE, weight="length_m"
    )


def population_cells(
    raster_path: Path, boundary_geometry: Any, metric_crs: str
) -> tuple[list[dict[str, float]], dict[str, Any]]:
    cells: list[dict[str, float]] = []
    with rasterio.open(raster_path) as dataset:
        if dataset.crs is None or dataset.crs.to_epsg() != 4326:
            raise ValueError(f"Expected WorldPop raster in EPSG:4326; got {dataset.crs}")
        values = dataset.read(1).astype(float)
        nodata = dataset.nodata
        transformer = Transformer.from_crs(dataset.crs, metric_crs, always_xy=True)
        height, width = values.shape
        for row in range(height):
            for col in range(width):
                population = float(values[row, col])
                if not math.isfinite(population) or population < 0:
                    continue
                if nodata is not None and population == nodata:
                    continue
                left, top = dataset.transform * (col, row)
                right, bottom = dataset.transform * (col + 1, row + 1)
                cell_polygon = box(
                    min(left, right), min(bottom, top), max(left, right), max(bottom, top)
                )
                if not cell_polygon.intersects(boundary_geometry):
                    continue
                intersection_area = cell_polygon.intersection(boundary_geometry).area
                if intersection_area <= 0 or cell_polygon.area <= 0:
                    continue
                fraction = float(intersection_area / cell_polygon.area)
                x, y = dataset.transform * (col + 0.5, row + 0.5)
                metric_x, metric_y = transformer.transform(x, y)
                cells.append({
                    "row": float(row),
                    "col": float(col),
                    "x_m": float(metric_x),
                    "y_m": float(metric_y),
                    "population": population * fraction,
                    "area_fraction": fraction,
                })
        raster_metadata = {
            "crs": dataset.crs.to_string(),
            "resolution_degrees": [float(dataset.res[0]), float(dataset.res[1])],
            "width": width,
            "height": height,
            "nodata": nodata,
            "raster_population_sum_before_boundary_fraction": float(
                np.nansum(np.where(np.isfinite(values) & (values >= 0), values, np.nan))
            ),
        }
    return cells, raster_metadata


def weighted_access_metrics(
    cells: list[dict[str, float]],
    graph: nx.MultiDiGraph,
    base_distances: dict[str, float],
    closed_distances: dict[str, float],
    facility_seeds: list[tuple[str, float]],
) -> dict[str, Any]:
    node_ids = list(graph.nodes)
    component_by_node: dict[str, int] = {}
    for component_index, component in enumerate(nx.weakly_connected_components(graph)):
        for component_node in component:
            component_by_node[str(component_node)] = component_index
    facility_component_ids = {
        component_by_node[node_id] for node_id, _ in facility_seeds
        if node_id in component_by_node
    }
    component_nodes: dict[int, list[str]] = {}
    for component_node, component_id in component_by_node.items():
        component_nodes.setdefault(component_id, []).append(component_node)
    facility_node_ids = [node_id for node_id, _ in facility_seeds]
    facility_node_xy = np.asarray(
        [[graph.nodes[node]["x"], graph.nodes[node]["y"]] for node in facility_node_ids],
        dtype=float,
    )
    component_way_ids: dict[int, set[str]] = {}
    for source, _target, edge_data in graph.edges(data=True):
        component_id = component_by_node[str(source)]
        component_way_ids.setdefault(component_id, set()).add(
            str(edge_data.get("way_id", "unknown"))
        )
    component_population: dict[int, float] = {}
    component_cell_counts: dict[int, int] = {}
    component_snap_weighted_sum: dict[int, float] = {}
    component_snap_max: dict[int, float] = {}
    node_xy = np.asarray(
        [[graph.nodes[node]["x"], graph.nodes[node]["y"]] for node in node_ids],
        dtype=float,
    )
    weights: list[float] = []
    base_routes: list[float] = []
    closed_routes: list[float] = []
    detours: list[float] = []
    baseline_weights: list[float] = []
    baseline_values: list[float] = []
    closure_weights: list[float] = []
    closure_values: list[float] = []
    newly_unreachable_population = 0.0
    baseline_unreachable_population = 0.0
    closure_unreachable_population = 0.0
    population_without_facility_in_weak_component = 0.0
    population_with_facility_component_but_no_directed_path = 0.0
    population_with_longer_route = 0.0
    population_detour_gt_100m = 0.0
    population_detour_gt_500m = 0.0
    population_detour_gt_1000m = 0.0
    snapped_population = 0.0
    maximum_snap_distance = 0.0
    snap_distances: list[float] = []
    snap_weights: list[float] = []
    population_snap_gt_50m = 0.0
    population_snap_gt_100m = 0.0
    population_snap_gt_250m = 0.0
    population_cell_count = 0

    for cell in cells:
        population = float(cell["population"])
        if population <= 0:
            continue
        point = np.asarray([cell["x_m"], cell["y_m"]], dtype=float)
        squared = np.sum((node_xy - point) ** 2, axis=1)
        node_index = int(np.argmin(squared))
        node_id = str(node_ids[node_index])
        snap_distance = float(math.sqrt(squared[node_index]))
        cell["node_id"] = node_id
        cell["snap_distance_m"] = snap_distance
        component_id = component_by_node[node_id]
        component_population[component_id] = (
            component_population.get(component_id, 0.0) + population
        )
        component_cell_counts[component_id] = component_cell_counts.get(component_id, 0) + 1
        component_snap_weighted_sum[component_id] = (
            component_snap_weighted_sum.get(component_id, 0.0) + population * snap_distance
        )
        component_snap_max[component_id] = max(
            component_snap_max.get(component_id, 0.0), snap_distance
        )
        maximum_snap_distance = max(maximum_snap_distance, snap_distance)
        snap_distances.append(snap_distance)
        snap_weights.append(population)
        if snap_distance > 50:
            population_snap_gt_50m += population
        if snap_distance > 100:
            population_snap_gt_100m += population
        if snap_distance > 250:
            population_snap_gt_250m += population
        population_cell_count += 1
        snapped_population += population

        baseline_network = base_distances.get(node_id)
        closure_network = closed_distances.get(node_id)
        if baseline_network is None:
            baseline_unreachable_population += population
            component_id = component_by_node.get(node_id)
            if component_id not in facility_component_ids:
                population_without_facility_in_weak_component += population
            else:
                population_with_facility_component_but_no_directed_path += population
        else:
            baseline_distance = float(snap_distance + baseline_network)
            baseline_weights.append(population)
            baseline_values.append(baseline_distance)
        if closure_network is None:
            closure_unreachable_population += population
            if baseline_network is not None:
                newly_unreachable_population += population
            continue
        closure_distance = float(snap_distance + closure_network)
        closure_weights.append(population)
        closure_values.append(closure_distance)
        if baseline_network is None:
            continue

        detour = closure_distance - baseline_distance
        weights.append(population)
        base_routes.append(baseline_distance)
        closed_routes.append(closure_distance)
        detours.append(detour)
        if detour > 0.01:
            population_with_longer_route += population
        if detour > 100:
            population_detour_gt_100m += population
        if detour > 500:
            population_detour_gt_500m += population
        if detour > 1000:
            population_detour_gt_1000m += population

    def weighted_mean(values: list[float], route_weights: list[float]) -> float | None:
        total_weight = float(sum(route_weights))
        if total_weight <= 0:
            return None
        return float(np.average(np.asarray(values), weights=np.asarray(route_weights)))

    component_edge_counts: dict[int, int] = {}
    for source, _target in graph.edges():
        component_id = component_by_node[str(source)]
        component_edge_counts[component_id] = component_edge_counts.get(component_id, 0) + 1

    component_diagnostics = []
    for component_id, component_pop in component_population.items():
        component_node_ids = component_nodes[component_id]
        has_healthcare = component_id in facility_component_ids
        if has_healthcare:
            nearest_healthcare_component_m = 0.0
        else:
            component_xy = np.asarray(
                [
                    [graph.nodes[node]["x"], graph.nodes[node]["y"]]
                    for node in component_node_ids
                ],
                dtype=float,
            )
            distance_matrix = np.sqrt(
                np.sum(
                    (component_xy[:, None, :] - facility_node_xy[None, :, :]) ** 2,
                    axis=2,
                )
            )
            nearest_component_index, nearest_facility_index = np.unravel_index(
                int(np.argmin(distance_matrix)), distance_matrix.shape
            )
            nearest_healthcare_component_m = float(
                distance_matrix[nearest_component_index, nearest_facility_index]
            )
            nearest_component_node_id = component_node_ids[nearest_component_index]
            nearest_facility_node_id = facility_node_ids[nearest_facility_index]
        if has_healthcare:
            nearest_component_node_id = None
            nearest_facility_node_id = None
        component_diagnostics.append({
            "component_id": component_id,
            "population_weight": float(component_pop),
            "population_cell_count": component_cell_counts[component_id],
            "road_graph_node_count": len(component_node_ids),
            "road_graph_directed_edge_count": component_edge_counts.get(component_id, 0),
            "road_graph_node_ids": (
                sorted(component_node_ids) if not has_healthcare else []
            ),
            "road_graph_node_coordinates_m": (
                [
                    {
                        "node_id": node,
                        "x_m": float(graph.nodes[node]["x"]),
                        "y_m": float(graph.nodes[node]["y"]),
                    }
                    for node in sorted(component_node_ids)
                ]
                if not has_healthcare
                else []
            ),
            "road_graph_osm_way_ids": (
                sorted(component_way_ids.get(component_id, set()))
                if not has_healthcare
                else []
            ),
            "contains_mapped_healthcare_node": has_healthcare,
            "nearest_component_node_id_to_healthcare_component": nearest_component_node_id,
            "nearest_healthcare_component_node_id": nearest_facility_node_id,
            "nearest_healthcare_component_straight_line_distance_m": (
                nearest_healthcare_component_m
            ),
            "population_weighted_mean_cell_to_road_snap_m": (
                component_snap_weighted_sum[component_id] / component_pop
            ),
            "maximum_cell_to_road_snap_m": component_snap_max[component_id],
        })
    component_diagnostics.sort(
        key=lambda row: row["population_weight"], reverse=True
    )

    accessible_weight = float(sum(weights))
    return {
        "population_cell_count": population_cell_count,
        "population_within_boundary_raster_fraction_sum": float(snapped_population),
        "population_with_baseline_route": float(
            snapped_population - baseline_unreachable_population
        ),
        "population_with_closure_route": float(
            snapped_population - closure_unreachable_population
        ),
        "population_newly_unreachable_under_hypothetical_closure": float(
            newly_unreachable_population
        ),
        "population_with_longer_nearest_healthcare_route": float(
            population_with_longer_route
        ),
        "population_with_detour_over_100m": float(population_detour_gt_100m),
        "population_with_detour_over_500m": float(population_detour_gt_500m),
        "population_with_detour_over_1000m": float(population_detour_gt_1000m),
        "baseline_unreachable_population": float(baseline_unreachable_population),
        "closure_unreachable_population": float(closure_unreachable_population),
        "population_without_facility_in_weak_component": float(
            population_without_facility_in_weak_component
        ),
        "population_with_facility_component_but_no_directed_path": float(
            population_with_facility_component_but_no_directed_path
        ),
        "weakly_connected_component_count": len(set(component_by_node.values())),
        "weakly_connected_components_containing_healthcare": len(facility_component_ids),
        "population_component_diagnostics": component_diagnostics,
        "population_weighted_mean_nearest_healthcare_distance_baseline_m": weighted_mean(
            baseline_values, baseline_weights
        ),
        "population_weighted_mean_nearest_healthcare_distance_closure_m": weighted_mean(
            closure_values, closure_weights
        ),
        "population_weighted_mean_nearest_healthcare_distance_baseline_both_reachable_m": weighted_mean(
            base_routes, weights
        ),
        "population_weighted_mean_nearest_healthcare_distance_closure_both_reachable_m": weighted_mean(
            closed_routes, weights
        ),
        "population_weighted_mean_detour_m": weighted_mean(detours, weights),
        "population_weighted_median_detour_m": weighted_quantile(detours, weights, 0.5),
        "population_weighted_p90_detour_m": weighted_quantile(detours, weights, 0.9),
        "population_with_route_comparison": accessible_weight,
        "population_with_nearest_road_snap_over_50m": float(population_snap_gt_50m),
        "population_with_nearest_road_snap_over_100m": float(population_snap_gt_100m),
        "population_with_nearest_road_snap_over_250m": float(population_snap_gt_250m),
        "population_weighted_median_nearest_road_snap_m": weighted_quantile(
            snap_distances, snap_weights, 0.5
        ),
        "population_weighted_p90_nearest_road_snap_m": weighted_quantile(
            snap_distances, snap_weights, 0.9
        ),
        "maximum_population_cell_snap_distance_m": float(maximum_snap_distance),
        "limitations": [
            "WorldPop is a modelled population estimate, not a census count or household register.",
            "Population cells are areal-weighted at the project boundary; within-cell residential location is unknown.",
            "Routes are network distances, not travel times; no traffic, vehicle restrictions or facility capacity is modelled.",
            "Headline healthcare metrics include all mapped healthcare features, including pharmacies and diagnostic/ancillary services; use service_type_access_metrics for service-specific interpretation. OSM tags and representative points do not verify public entrances, operating status, capacity or service availability.",
            "The road graph extends 2 km beyond the project boundary; journeys beyond that buffer may be omitted.",
            "Population cells without a directed route may reflect incomplete OSM roads, disconnected graph components or one-way topology, not real-world inaccessibility.",
            "The Bangladesh OSM PBF is a current snapshot, not a reconstruction of the October 2023 road/facility network.",
            "OSM element edit timestamps are not construction dates or proof of historical facility operation.",
            "The N5 segment closure is a hypothetical stress test on the current mapped graph, not an observed flood closure or a reconstruction of the 2023 event.",
            "A route becoming longer does not prove that a resident loses access to healthcare.",
        ],
    }


def main() -> None:
    if not all(
        path.is_file()
        for path in (
            CONFIG_PATH,
            BOUNDARY_PATH,
            ROADS_PATH,
            FACILITIES_PATH,
            NETWORK_INVENTORY_PATH,
        )
    ):
        raise FileNotFoundError(
            "Required Savar boundary, buffered OSM network, healthcare layer or network inventory is missing."
        )
    network_inventory = json.loads(NETWORK_INVENTORY_PATH.read_text(encoding="utf-8"))
    if network_inventory["road_node_coordinate_audit"]["maximum_pairwise_spread_m"] > 5.0:
        raise ValueError("Buffered OSM network has endpoint-coordinate discrepancies greater than 5 m.")
    if network_inventory["network_buffer_m"] != NETWORK_BUFFER_M:
        raise ValueError("Expected the validated 2 km buffered Savar road network.")
    boundary_data = json.loads(BOUNDARY_PATH.read_text(encoding="utf-8"))
    if len(boundary_data.get("features", [])) != 1:
        raise ValueError("Expected exactly one project-defined Savar study-area polygon.")
    boundary_feature = boundary_data["features"][0]
    boundary_geometry = boundary_feature["geometry"]
    if POPULATION_PATH.is_file() and PREVIOUS_MANIFEST_PATH.is_file():
        previous_manifest = json.loads(PREVIOUS_MANIFEST_PATH.read_text(encoding="utf-8"))
        previous_raster_hash = previous_manifest.get("population_raster_sha256")
        if previous_raster_hash and sha256_file(POPULATION_PATH) == previous_raster_hash:
            api_metadata = previous_manifest["api"]
        else:
            api_metadata = fetch_population_raster(boundary_geometry)
    else:
        api_metadata = fetch_population_raster(boundary_geometry)

    boundary = gpd.read_file(BOUNDARY_PATH)
    roads = gpd.read_file(ROADS_PATH)
    facilities = gpd.read_file(FACILITIES_PATH)
    if roads.crs is None or facilities.crs is None:
        raise ValueError("Road and healthcare layers must declare their CRS.")
    roads_m = roads.to_crs(METRIC_CRS)
    facilities_m = facilities.to_crs(METRIC_CRS)
    build_graph, facility_access_point = load_network_helpers()
    graph, graph_quality = build_graph(roads_m, coordinate_method="mean")
    closure_audit = closure_edge_audit(graph)
    baseline_graph, _ = build_simple_digraph(graph, closed=False)
    closure_graph, removed_edges = build_simple_digraph(graph, closed=True)
    if removed_edges != closure_audit["directed_edge_count"]:
        raise ValueError(
            "Applied N5 closure edge count differs from the exact endpoint audit."
        )

    seeds, facility_snap_diagnostics = facility_seeds(
        facilities_m, graph, facility_access_point
    )
    baseline_distances = multi_source_distances(baseline_graph, seeds, reverse=True)
    closure_distances = multi_source_distances(closure_graph, seeds, reverse=True)

    cells, raster_metadata = population_cells(
        POPULATION_PATH, boundary.geometry.iloc[0], METRIC_CRS
    )
    raster_population = float(sum(cell["population"] for cell in cells))
    api_population = float(api_metadata["total_population_api"])
    if raster_population <= 0 or api_population <= 0:
        raise ValueError("WorldPop returned no positive population for the study boundary.")
    scale_factor = api_population / raster_population
    for cell in cells:
        cell["population"] *= scale_factor

    metrics = weighted_access_metrics(
        cells, graph, baseline_distances, closure_distances, seeds
    )
    facilities_m = facilities_m.copy()
    facilities_m["facility_category"] = facilities_m.apply(
        healthcare_feature_category, axis=1
    )
    service_type_access_metrics = {}
    for group_name, categories in SERVICE_GROUPS.items():
        group_facilities = facilities_m[
            facilities_m["facility_category"].isin(categories)
        ].copy()
        if group_facilities.empty:
            continue
        group_seeds, group_snap_diagnostics = facility_seeds(
            group_facilities, graph, facility_access_point, require_seed=False
        )
        if not group_seeds:
            service_type_access_metrics[group_name] = {
                "status": "no_snappable_features",
                "feature_count": int(len(group_facilities)),
                "unique_network_seed_node_count": 0,
                "snap_status_counts": dict(
                    Counter(item["snap_status"] for item in group_snap_diagnostics)
                ),
            }
            continue
        group_baseline_distances = multi_source_distances(
            baseline_graph, group_seeds, reverse=True
        )
        group_closure_distances = multi_source_distances(
            closure_graph, group_seeds, reverse=True
        )
        group_result = weighted_access_metrics(
            cells,
            graph,
            group_baseline_distances,
            group_closure_distances,
            group_seeds,
        )
        service_type_access_metrics[group_name] = {
            "feature_count": int(len(group_facilities)),
            "unique_network_seed_node_count": len(group_seeds),
            "snap_status_counts": dict(
                Counter(item["snap_status"] for item in group_snap_diagnostics)
            ),
            "population_with_baseline_route": group_result[
                "population_with_baseline_route"
            ],
            "population_with_closure_route": group_result[
                "population_with_closure_route"
            ],
            "baseline_unreachable_population": group_result[
                "baseline_unreachable_population"
            ],
            "closure_unreachable_population": group_result[
                "closure_unreachable_population"
            ],
            "population_newly_unreachable_under_hypothetical_closure": group_result[
                "population_newly_unreachable_under_hypothetical_closure"
            ],
            "population_with_longer_nearest_service_route": group_result[
                "population_with_longer_nearest_healthcare_route"
            ],
            "population_weighted_mean_nearest_service_distance_baseline_m": group_result[
                "population_weighted_mean_nearest_healthcare_distance_baseline_m"
            ],
            "population_weighted_mean_nearest_service_distance_closure_m": group_result[
                "population_weighted_mean_nearest_healthcare_distance_closure_m"
            ],
            "population_weighted_mean_detour_m": group_result[
                "population_weighted_mean_detour_m"
            ],
            "population_weighted_p90_detour_m": group_result[
                "population_weighted_p90_detour_m"
            ],
        }
    metrics.update({
        "study_area": "Savar, Dhaka, Bangladesh",
        "study_area_id": "savar",
        "population_year": WORLDPOP_YEAR,
        "population_source": "WorldPop Global2 R2025A constrained population, 100 m",
        "population_estimate_exact_boundary": api_population,
        "population_raster_sum_before_scaling": raster_population,
        "population_raster_to_api_scale_factor": scale_factor,
        "study_area_km2_api": api_metadata["area_km2_api"],
        "healthcare_related_osm_feature_count": int(len(facilities_m)),
        "service_type_access_metrics": service_type_access_metrics,
        "healthcare_feature_type_counts": dict(
            Counter(item["facility_category"] for item in facility_snap_diagnostics)
        ),
        "healthcare_feature_snap_status_counts": dict(
            Counter(item["snap_status"] for item in facility_snap_diagnostics)
        ),
        "healthcare_features_with_access_point": sum(
            item["snap_distance_m"] is not None for item in facility_snap_diagnostics
        ),
        "healthcare_features_within_250m_of_road_network": sum(
            item["snap_distance_m"] is not None and item["snap_distance_m"] <= 250
            for item in facility_snap_diagnostics
        ),
        "unique_healthcare_network_seed_node_count": int(len(seeds)),
        "road_graph": graph_quality,
        "analysis_revision": ANALYSIS_REVISION,
        "analysis_config": str(CONFIG_PATH.relative_to(ROOT)),
        "road_network_buffer_m": network_inventory["network_buffer_m"],
        "road_network_segment_count": network_inventory["road_segment_count"],
        "road_network_unique_osm_ways": network_inventory["unique_osm_way_count"],
        "mapped_waterway_feature_count": network_inventory["waterway_feature_count"],
        "mapped_waterbody_feature_count": network_inventory["waterbody_feature_count"],
        "road_network_node_coordinate_max_spread_m": network_inventory[
            "road_node_coordinate_audit"
        ]["maximum_pairwise_spread_m"],
        "healthcare_facility_buffer_m": network_inventory["network_buffer_m"],
        "directed_edges_removed_for_hypothetical_n5_segment_closure": removed_edges,
        "closure_physical_segment_count": closure_audit["physical_segment_count"],
        "closure_segment_length_m": closure_audit["segment_length_m"],
        "closure_way_id": CLOSURE_WAY_ID,
        "closure_from_node_id": CLOSURE_FROM_NODE_ID,
        "closure_to_node_id": CLOSURE_TO_NODE_ID,
        "coordinate_reference_system_for_network": METRIC_CRS,
        "population_raster": str(POPULATION_PATH.relative_to(ROOT)),
        "network_inventory": str(NETWORK_INVENTORY_PATH.relative_to(ROOT)),
        "network_inventory_sha256": sha256_file(NETWORK_INVENTORY_PATH),
        "population_raster_metadata": raster_metadata,
        "generated_utc": datetime.now(UTC).isoformat(),
        "method": (
            "For each non-zero WorldPop 100 m cell intersecting the project boundary, "
            "allocate population by the cell's areal intersection fraction, proportionally "
            "normalize the raster weights to WorldPop's exact boundary total, snap the cell "
            "centre to the nearest directed OSM road node, and compare shortest network "
            "distance to the nearest mapped healthcare-related OSM feature before/after the "
            "hypothetical removal of only the 111.083 m N5 segment between OSM nodes "
            "5619406354 and 2987573545 on way 384957857."
        ),
        "interpretation": (
            "Population-weighted network-distance stress test only. It is not travel time, "
            "healthcare capacity, flood exposure, observed closure impact or a validated "
            "estimate of residents who lose access."
        ),
    })

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    snap_diagnostics_path = OUTPUT_DIR / "healthcare_feature_snap_diagnostics.csv"
    pd.DataFrame(facility_snap_diagnostics).to_csv(
        snap_diagnostics_path, index=False
    )
    metrics["healthcare_feature_snap_diagnostics_file"] = str(
        snap_diagnostics_path.relative_to(ROOT)
    )
    cell_transformer = Transformer.from_crs(METRIC_CRS, "EPSG:4326", always_xy=True)
    population_cell_payload = {
        "schema_version": 1,
        "study_area_id": "savar",
        "population_year": WORLDPOP_YEAR,
        "population_total": api_population,
        "population_source": "WorldPop Global2 R2025A constrained population, 100 m",
        "method": "Boundary-area-weighted WorldPop cell population, proportionally normalized to the WorldPop API boundary total; each cell centre is assigned to its nearest directed road-network node using the same metric CRS and graph as the published reference metrics.",
        "cells": [
            {
                "row": int(cell["row"]),
                "col": int(cell["col"]),
                "longitude": float(cell_transformer.transform(cell["x_m"], cell["y_m"])[0]),
                "latitude": float(cell_transformer.transform(cell["x_m"], cell["y_m"])[1]),
                "population": float(cell["population"]),
                "area_fraction": float(cell["area_fraction"]),
                "node_id": str(cell["node_id"]),
                "snap_distance_m": float(cell["snap_distance_m"]),
            }
            for cell in cells
            if float(cell["population"]) > 0
        ],
    }
    (OUTPUT_DIR / "population_cells.json").write_text(
        json.dumps(population_cell_payload, separators=(",", ":")), encoding="utf-8"
    )
    (OUTPUT_DIR / "population_access_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    manifest = {
        "dataset_id": "worldpop_savar_2025_100m",
        "provider": "WorldPop, University of Southampton",
        "product": "WorldPop Global2 R2025A constrained population",
        "year": WORLDPOP_YEAR,
        "resolution": WORLDPOP_RESOLUTION,
        "crs": "EPSG:4326",
        "units": "estimated people per grid cell",
        "license": "CC BY 4.0",
        "doi": "10.5258/SOTON/WP00839",
        "api": api_metadata,
        "study_boundary": str(BOUNDARY_PATH.relative_to(ROOT)),
        "study_boundary_sha256": sha256_file(BOUNDARY_PATH),
        "analysis_config": str(CONFIG_PATH.relative_to(ROOT)),
        "analysis_config_sha256": sha256_file(CONFIG_PATH),
        "analysis_revision": ANALYSIS_REVISION,
        "closure_scenario": {
            "type": "hypothetical_single_segment_removal",
            "way_id": CLOSURE_WAY_ID,
            "from_node_id": CLOSURE_FROM_NODE_ID,
            "to_node_id": CLOSURE_TO_NODE_ID,
            "physical_segment_count": closure_audit["physical_segment_count"],
            "directed_edge_count": closure_audit["directed_edge_count"],
            "segment_length_m": closure_audit["segment_length_m"],
            "observed_flood_closure": False,
        },
        "network_inventory": str(NETWORK_INVENTORY_PATH.relative_to(ROOT)),
        "network_inventory_sha256": sha256_file(NETWORK_INVENTORY_PATH),
        "roads": str(ROADS_PATH.relative_to(ROOT)),
        "roads_sha256": sha256_file(ROADS_PATH),
        "healthcare_facilities": str(FACILITIES_PATH.relative_to(ROOT)),
        "healthcare_facilities_sha256": sha256_file(FACILITIES_PATH),
        "healthcare_feature_snap_diagnostics": str(
            snap_diagnostics_path.relative_to(ROOT)
        ),
        "healthcare_feature_snap_diagnostics_sha256": sha256_file(
            snap_diagnostics_path
        ),
        "waterways": "data/processed/savar/transport_network/savar_waterways_buffer_2km.geojson",
        "waterways_sha256": sha256_file(
            ROOT / "data/processed/savar/transport_network/savar_waterways_buffer_2km.geojson"
        ),
        "waterbodies": "data/processed/savar/transport_network/savar_waterbodies_buffer_2km.geojson",
        "waterbodies_sha256": sha256_file(
            ROOT / "data/processed/savar/transport_network/savar_waterbodies_buffer_2km.geojson"
        ),
        "osm_pbf_sha256": network_inventory["source_file_sha256"],
        "population_raster": str(POPULATION_PATH.relative_to(ROOT)),
        "population_raster_sha256": sha256_file(POPULATION_PATH),
        "population_raster_bytes": POPULATION_PATH.stat().st_size,
        "generated_utc": datetime.now(UTC).isoformat(),
        "attribution": (
            "WorldPop Global2 R2025A, University of Southampton, "
            "DOI: 10.5258/SOTON/WP00839, CC BY 4.0."
        ),
        "limitations": [
            "Modelled estimates, not census enumeration.",
            "Constrained product allocates population to mapped settlement areas.",
            "2025 is the latest modelled year selected for the current network analysis; it is not 2026 observed population.",
            "Project study boundary is a candidate 14 km2 circle, not an official administrative boundary.",
            "The road and healthcare network is a current OSM snapshot; historical road existence, facility opening dates and service availability are not established.",
        ],
    }
    manifest_text = json.dumps(manifest, indent=2)
    (OUTPUT_DIR / "worldpop_manifest.json").write_text(
        manifest_text, encoding="utf-8"
    )
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(manifest_text, encoding="utf-8")
    print(json.dumps({
        "study_area": metrics["study_area"],
        "worldpop_population": api_population,
        "population_cells": metrics["population_cell_count"],
        "weighted_mean_nearest_healthcare_distance_baseline_m": metrics[
            "population_weighted_mean_nearest_healthcare_distance_baseline_m"
        ],
        "weighted_mean_nearest_healthcare_distance_closure_m": metrics[
            "population_weighted_mean_nearest_healthcare_distance_closure_m"
        ],
        "population_newly_unreachable": metrics[
            "population_newly_unreachable_under_hypothetical_closure"
        ],
        "population_with_longer_route": metrics[
            "population_with_longer_nearest_healthcare_route"
        ],
        "output_dir": str(OUTPUT_DIR.relative_to(ROOT)),
    }, indent=2))


if __name__ == "__main__":
    main()
