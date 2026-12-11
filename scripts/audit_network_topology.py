# ruff: noqa: E501  # Markdown report rows and long path constants are intentional.
"""Comparable, reproducible topology audit for the Savar and Bhayli road graphs.

The audit reports graph quality, facility snapping, committed population-cell snapping
context, and near-miss endpoints across disconnected components. Near-miss pairs are
review candidates only; the script never creates or connects road edges.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import networkx as nx
import pandas as pd
from pyproj import Transformer
from shapely.geometry import Point
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.network.disruption import (  # noqa: E402
    build_graph,
    facility_access_point,
    nearest_node,
    normalize_id,
)

OUTPUT_DIR = ROOT / "data/processed/network_topology_audit_v2"
NEAR_MISS_THRESHOLD_M = 15.0
NEAR_MISS_SAMPLE_LIMIT = 100

STUDIES = {
    "savar": {
        "roads": "data/processed/savar/transport_network/savar_roads_buffer_2km.geojson",
        "facilities": "data/processed/savar/essential_facilities/savar_healthcare_facilities_buffer_2km.geojson",
        "inventory": "data/processed/savar/transport_network/savar_osm_buffer_2km_inventory.json",
        "population_metrics": "data/processed/savar/engineering/population_weighted_access_v2/population_access_metrics.json",
    },
    "bhayli": {
        "roads": "data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson",
        "facilities": "data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities_buffer_2km.geojson",
        "inventory": "data/processed/bhayli/transport_network/bhayli_osm_buffer_2km_inventory.json",
        "population_metrics": "data/processed/bhayli/engineering/population_weighted_access_v2/population_access_metrics.json",
    },
}
LEGACY_SAVAR_ROADS = "data/processed/transport_network/savar_roads_enriched.geojson"


def sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_value(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def population_context(metrics: dict[str, Any]) -> dict[str, Any]:
    component_rows = metrics.get("population_component_diagnostics", [])
    disconnected = [
        {
            "component_id": row.get("component_id"),
            "population_weight": row.get("population_weight"),
            "population_cell_count": row.get("population_cell_count"),
            "road_graph_node_count": row.get("road_graph_node_count"),
            "road_graph_directed_edge_count": row.get("road_graph_directed_edge_count"),
            "nearest_healthcare_component_straight_line_distance_m": row.get(
                "nearest_healthcare_component_straight_line_distance_m"
            ),
            "population_weighted_mean_cell_to_road_snap_m": row.get(
                "population_weighted_mean_cell_to_road_snap_m"
            ),
            "maximum_cell_to_road_snap_m": row.get("maximum_cell_to_road_snap_m"),
        }
        for row in component_rows
        if not row.get("contains_mapped_healthcare_node", False)
    ]
    return {
        "source_analysis_revision": metrics.get("analysis_revision"),
        "generated_utc": metrics.get("generated_utc"),
        "population_year": metrics.get("population_year"),
        "population_source": metrics.get("population_source"),
        "population_cell_count": metrics.get("population_cell_count"),
        "modelled_population_without_healthcare_in_weak_component": metrics.get(
            "population_without_facility_in_weak_component"
        ),
        "weakly_connected_component_count": metrics.get("weakly_connected_component_count"),
        "weakly_connected_components_containing_healthcare": metrics.get(
            "weakly_connected_components_containing_healthcare"
        ),
        "population_weighted_median_road_snap_m": metrics.get(
            "population_weighted_median_nearest_road_snap_m"
        ),
        "population_weighted_p90_road_snap_m": metrics.get(
            "population_weighted_p90_nearest_road_snap_m"
        ),
        "maximum_population_cell_snap_m": metrics.get(
            "maximum_population_cell_snap_distance_m"
        ),
        "modelled_population_with_road_snap_over_50m": metrics.get(
            "population_with_nearest_road_snap_over_50m"
        ),
        "modelled_population_with_road_snap_over_100m": metrics.get(
            "population_with_nearest_road_snap_over_100m"
        ),
        "modelled_population_with_road_snap_over_250m": metrics.get(
            "population_with_nearest_road_snap_over_250m"
        ),
        "disconnected_population_components": disconnected,
        "interpretation": (
            "Context copied from the committed population-access analysis; not recalculated "
            "by this topology audit. Population weights are modelled estimates, not household counts."
        ),
    }


def facility_snap_audit(facilities: gpd.GeoDataFrame, graph: nx.MultiDiGraph) -> dict[str, Any]:
    details = []
    missing_geometry = 0
    for index, row in facilities.iterrows():
        access_point = facility_access_point(row.geometry)
        if access_point is None:
            missing_geometry += 1
            continue
        node_id, distance_m = nearest_node(access_point, graph)
        details.append(
            {
                "facility_id": normalize_id(row.get("id"))
                or normalize_id(row.get("osm_id"))
                or str(index),
                "facility_name": clean_value(row.get("name")) or "Unnamed facility",
                "facility_category": clean_value(row.get("facility_category"))
                or clean_value(row.get("healthcare"))
                or clean_value(row.get("amenity"))
                or "unspecified",
                "access_point_method": (
                    "mapped_point"
                    if row.geometry.geom_type == "Point"
                    else "polygon_representative_point"
                ),
                "snapped_node_id": node_id,
                "snap_distance_m": distance_m,
            }
        )
    distances = [float(row["snap_distance_m"]) for row in details]
    series = pd.Series(distances, dtype=float)
    summary = {
        "mapped_feature_count": len(facilities),
        "features_with_nearest_graph_node": len(details),
        "features_within_250m": sum(value <= 250 for value in distances),
        "features_over_250m": sum(value > 250 for value in distances),
        "features_without_usable_geometry": missing_geometry,
        "median_snap_distance_m": float(series.median()) if len(series) else None,
        "p90_snap_distance_m": float(series.quantile(0.9)) if len(series) else None,
        "maximum_snap_distance_m": max(distances) if distances else None,
        "features_over_50m": sum(value > 50 for value in distances),
        "features_over_100m": sum(value > 100 for value in distances),
    }
    return {"summary": summary, "features": details}


def endpoint_incident_tags(roads: gpd.GeoDataFrame) -> dict[str, list[dict[str, Any]]]:
    incidents: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for _, row in roads.iterrows():
        way_id = normalize_id(row.get("id"))
        record = {
            "way_id": way_id,
            "highway": clean_value(row.get("highway")),
            "bridge": clean_value(row.get("bridge")),
            "tunnel": clean_value(row.get("tunnel")),
            "layer": clean_value(row.get("layer")),
            "name": clean_value(row.get("name")),
            "ref": clean_value(row.get("ref")),
            "junction": clean_value(row.get("junction")),
            "access": clean_value(row.get("access")),
        }
        for raw_node in (row.get("u"), row.get("v")):
            node_id = normalize_id(raw_node)
            if node_id is not None:
                incidents[node_id].append(record)
    return incidents


def near_miss_endpoint_audit(
    graph: nx.MultiDiGraph,
    roads: gpd.GeoDataFrame,
    *,
    threshold_m: float = NEAR_MISS_THRESHOLD_M,
    coordinate_transformer: Transformer | None = None,
) -> dict[str, Any]:
    """Find close endpoint pairs in different weak components without connecting them."""
    node_ids = list(graph.nodes)
    points = [Point(float(graph.nodes[node]["x"]), float(graph.nodes[node]["y"])) for node in node_ids]
    tree = STRtree(points)
    component_by_node: dict[str, int] = {}
    for component_id, component in enumerate(nx.weakly_connected_components(graph)):
        for node_id in component:
            component_by_node[str(node_id)] = component_id
    incidents = endpoint_incident_tags(roads)
    total_pairs = 0
    candidates = []
    for index, point in enumerate(points):
        for candidate_index in tree.query(point.buffer(threshold_m)):
            other_index = int(candidate_index)
            if other_index <= index:
                continue
            first_id = str(node_ids[index])
            second_id = str(node_ids[other_index])
            first_component = component_by_node[first_id]
            second_component = component_by_node[second_id]
            if first_component == second_component:
                continue
            distance_m = float(point.distance(points[other_index]))
            if distance_m > threshold_m:
                continue
            total_pairs += 1
            first_incidents = incidents.get(first_id, [])
            second_incidents = incidents.get(second_id, [])
            all_incidents = first_incidents + second_incidents
            first_x = float(graph.nodes[first_id]["x"])
            first_y = float(graph.nodes[first_id]["y"])
            second_x = float(graph.nodes[second_id]["x"])
            second_y = float(graph.nodes[second_id]["y"])
            first_lonlat = (
                coordinate_transformer.transform(first_x, first_y)
                if coordinate_transformer
                else None
            )
            second_lonlat = (
                coordinate_transformer.transform(second_x, second_y)
                if coordinate_transformer
                else None
            )
            first_way_ids = {str(item["way_id"]) for item in first_incidents if item["way_id"]}
            second_way_ids = {str(item["way_id"]) for item in second_incidents if item["way_id"]}
            candidates.append(
                {
                    "node_id_a": first_id,
                    "node_id_b": second_id,
                    "component_id_a": first_component,
                    "component_id_b": second_component,
                    "distance_m": distance_m,
                    "coordinates_metric": {
                        "a": [first_x, first_y],
                        "b": [second_x, second_y],
                    },
                    "coordinates_wgs84": {
                        "a": {"longitude": first_lonlat[0], "latitude": first_lonlat[1]}
                        if first_lonlat
                        else None,
                        "b": {"longitude": second_lonlat[0], "latitude": second_lonlat[1]}
                        if second_lonlat
                        else None,
                    },
                    "way_ids_a": sorted(first_way_ids)[:10],
                    "way_ids_b": sorted(second_way_ids)[:10],
                    "shared_way_ids": sorted(first_way_ids & second_way_ids),
                    "same_way_id_on_both_endpoints": bool(first_way_ids & second_way_ids),
                    "road_names": sorted(
                        {item["name"] for item in all_incidents if item["name"]}
                    ),
                    "road_refs": sorted(
                        {item["ref"] for item in all_incidents if item["ref"]}
                    ),
                    "road_classes": sorted(
                        {item["highway"] for item in all_incidents if item["highway"]}
                    ),
                    "bridge_tags": sorted(
                        {item["bridge"] for item in all_incidents if item["bridge"]}
                    ),
                    "tunnel_tags": sorted(
                        {item["tunnel"] for item in all_incidents if item["tunnel"]}
                    ),
                    "layer_tags": sorted(
                        {item["layer"] for item in all_incidents if item["layer"]}
                    ),
                    "review_only": True,
                    "auto_connected": False,
                }
            )
            if len(candidates) > 2 * NEAR_MISS_SAMPLE_LIMIT:
                candidates.sort(
                    key=lambda item: (
                        item["distance_m"],
                        item["node_id_a"],
                        item["node_id_b"],
                    )
                )
                del candidates[NEAR_MISS_SAMPLE_LIMIT:]
    candidates.sort(key=lambda item: (item["distance_m"], item["node_id_a"], item["node_id_b"]))
    return {
        "threshold_m": threshold_m,
        "candidate_pair_count": total_pairs,
        "reported_pair_limit": NEAR_MISS_SAMPLE_LIMIT,
        "candidate_pairs": candidates[:NEAR_MISS_SAMPLE_LIMIT],
        "interpretation": (
            "Close endpoints in separate weak components are inspection candidates only. "
            "They may be mapping gaps, parallel carriageways, bridges, tunnels or grade-separated "
            "crossings. Pair counts are not unique gap counts and may share endpoint nodes. "
            "No edges are created or connected by this audit."
        ),
    }


def audit_study(study_id: str, config: dict[str, str]) -> dict[str, Any]:
    paths = {key: ROOT / value for key, value in config.items()}
    for key, path in paths.items():
        if key == "population_metrics":
            continue
        if not path.is_file():
            raise FileNotFoundError(f"Missing {study_id} {key} input: {path}")
    inventory = json.loads(paths["inventory"].read_text(encoding="utf-8"))
    population_metrics_path = paths["population_metrics"]
    population_metrics_source = "configured"
    if not population_metrics_path.is_file():
        # PR validation may run before the directionality-specific population workflow
        # has generated v2 for both studies. Preserve provenance when using v1 context.
        population_metrics_path = ROOT / (
            f"data/processed/{study_id}/engineering/population_weighted_access_v1/"
            "population_access_metrics.json"
        )
        population_metrics_source = "fallback_previous_revision"
    if not population_metrics_path.is_file():
        raise FileNotFoundError(f"Missing population metrics for {study_id}: {population_metrics_path}")
    population_metrics = json.loads(population_metrics_path.read_text(encoding="utf-8"))
    roads = gpd.read_file(paths["roads"])
    facilities = gpd.read_file(paths["facilities"])
    if roads.crs is None or facilities.crs is None:
        raise ValueError(f"{study_id} roads and facilities must declare a CRS.")
    metric_crs = inventory["metric_crs"]
    roads_m = roads.to_crs(metric_crs)
    facilities_m = facilities.to_crs(metric_crs)
    graph, graph_quality = build_graph(roads_m)
    weak_sizes = sorted(
        (len(component) for component in nx.weakly_connected_components(graph)),
        reverse=True,
    )
    strong_sizes = sorted(
        (len(component) for component in nx.strongly_connected_components(graph)),
        reverse=True,
    )
    return {
        "study_area": inventory["study_area"],
        "study_id": study_id,
        "source": {
            "source": inventory["source"],
            "source_file": inventory["source_file"],
            "source_file_sha256": inventory["source_file_sha256"],
            "source_file_bytes": inventory["source_file_bytes"],
            "processed_utc": inventory["processed_utc"],
            "metric_crs": metric_crs,
            "project_boundary_crs": inventory["project_boundary_crs"],
            "network_buffer_m": inventory["network_buffer_m"],
            "geometry_policy": inventory["geometry_policy"],
            "osm_edge_timestamp_range": inventory["osm_edge_timestamp_range"],
            "inventory_file": config["inventory"],
            "inventory_sha256": sha256_file(paths["inventory"]),
            "roads_file": config["roads"],
            "roads_sha256": sha256_file(paths["roads"]),
            "facilities_file": config["facilities"],
            "facilities_sha256": sha256_file(paths["facilities"]),
        },
        "inventory": {
            "road_segment_count": inventory["road_segment_count"],
            "unique_osm_way_count": inventory["unique_osm_way_count"],
            "mapped_in_buffer_osm_node_count": inventory["road_node_count"],
            "graph_endpoint_node_count": inventory["road_node_coordinate_audit"][
                "unique_graph_nodes"
            ],
            "healthcare_feature_count": inventory["healthcare_feature_count"],
            "road_node_coordinate_audit": inventory["road_node_coordinate_audit"],
        },
        "graph": {
            **graph_quality,
            "weak_component_sizes_top_20": weak_sizes[:20],
            "strong_component_sizes_top_20": strong_sizes[:20],
        },
        "facility_snapping": facility_snap_audit(facilities_m, graph),
        "population_access_context": population_context(population_metrics),
        "population_access_source": str(population_metrics_path.relative_to(ROOT)),
        "population_access_source_status": population_metrics_source,
        "population_access_analysis_revision": population_metrics.get("analysis_revision"),
        "population_access_metrics_sha256": sha256_file(population_metrics_path),
        "near_miss_endpoint_candidates": near_miss_endpoint_audit(
            graph,
            roads_m,
            coordinate_transformer=Transformer.from_crs(
                metric_crs, "EPSG:4326", always_xy=True
            ),
        ),
    }


def audit_legacy_savar() -> dict[str, Any]:
    path = ROOT / LEGACY_SAVAR_ROADS
    if not path.is_file():
        raise FileNotFoundError(path)
    roads = gpd.read_file(path)
    if roads.crs is None:
        raise ValueError("Legacy Savar clipped roads have no declared CRS.")
    roads_m = roads.to_crs("EPSG:32646")
    _, quality = build_graph(roads_m)
    return {
        "source_file": LEGACY_SAVAR_ROADS,
        "road_segment_count": len(roads),
        "unique_osm_way_count": int(roads["id"].map(normalize_id).nunique()),
        "graph_quality": quality,
        "interpretation": (
            "Legacy clipped network retained only as the before-state for Savar topology "
            "comparison; it is not used by the active scenario."
        ),
    }


def markdown_report(report: dict[str, Any]) -> str:
    savar = report["studies"]["savar"]
    bhayli = report["studies"]["bhayli"]
    rows = [
        "# R-ACCESS road-network topology audit v2",
        "",
        f"Generated UTC: {report['generated_utc']}",
        "",
        "## Comparable buffered graph inventory",
        "",
        "| Metric | Savar | Bhayli |",
        "|---|---:|---:|",
        f"| Road segments | {savar['graph']['road_features']:,} | {bhayli['graph']['road_features']:,} |",
        f"| Unique OSM ways | {savar['inventory']['unique_osm_way_count']:,} | {bhayli['inventory']['unique_osm_way_count']:,} |",
        f"| All OSM endpoint node IDs | {savar['graph']['unique_osm_node_ids']:,} | {bhayli['graph']['unique_osm_node_ids']:,} |",
        f"| Routable graph nodes | {savar['graph']['nodes']:,} | {bhayli['graph']['nodes']:,} |",
        f"| Routable road features / unknown direction / access restricted | {savar['graph']['routable_road_features']:,} / {savar['graph']['unknown_direction_features']:,} / {savar['graph']['access_restricted_features']:,} | {bhayli['graph']['routable_road_features']:,} / {bhayli['graph']['unknown_direction_features']:,} / {bhayli['graph']['access_restricted_features']:,} |",
        f"| Directed edges | {savar['graph']['directed_edges']:,} | {bhayli['graph']['directed_edges']:,} |",
        f"| Weak components | {savar['graph']['weakly_connected_components']:,} | {bhayli['graph']['weakly_connected_components']:,} |",
        f"| Strong components | {savar['graph']['strongly_connected_components']:,} | {bhayli['graph']['strongly_connected_components']:,} |",
        f"| Isolated nodes | {savar['graph']['isolated_nodes']:,} | {bhayli['graph']['isolated_nodes']:,} |",
        f"| Node IDs with endpoint spread over 1 m | {savar['graph']['nodes_spread_over_1m']:,} | {bhayli['graph']['nodes_spread_over_1m']:,} |",
        f"| Maximum pairwise endpoint spread (m) | {savar['graph']['maximum_node_coordinate_spread_m']:.3f} | {bhayli['graph']['maximum_node_coordinate_spread_m']:.3f} |",
        f"| Duplicate geometries | {savar['graph']['duplicate_geometry_features']:,} | {bhayli['graph']['duplicate_geometry_features']:,} |",
        f"| Invalid geometries | {savar['graph']['invalid_geometry_features']:,} | {bhayli['graph']['invalid_geometry_features']:,} |",
        f"| Zero-length geometries | {savar['graph']['zero_length_features']:,} | {bhayli['graph']['zero_length_features']:,} |",
        f"| Skipped road features | {savar['graph']['skipped_road_features']:,} | {bhayli['graph']['skipped_road_features']:,} |",
        "",
        "## Directionality and road classes",
        "",
        f"- Savar direction counts (segments): {savar['graph']['oneway_segment_counts']}.",
        f"- Bhayli direction counts (segments): {bhayli['graph']['oneway_segment_counts']}.",
        "- Full road-class counts and endpoint-level candidate details are in the JSON report.",
        "",
        "## Facility snapping",
        "",
        "| Metric | Savar | Bhayli |",
        "|---|---:|---:|",
        f"| Mapped features | {savar['facility_snapping']['summary']['mapped_feature_count']:,} | {bhayli['facility_snapping']['summary']['mapped_feature_count']:,} |",
        f"| Features with nearest graph node | {savar['facility_snapping']['summary']['features_with_nearest_graph_node']:,} | {bhayli['facility_snapping']['summary']['features_with_nearest_graph_node']:,} |",
        f"| Median snap (m) | {savar['facility_snapping']['summary']['median_snap_distance_m']:.2f} | {bhayli['facility_snapping']['summary']['median_snap_distance_m']:.2f} |",
        f"| P90 snap (m) | {savar['facility_snapping']['summary']['p90_snap_distance_m']:.2f} | {bhayli['facility_snapping']['summary']['p90_snap_distance_m']:.2f} |",
        f"| Maximum snap (m) | {savar['facility_snapping']['summary']['maximum_snap_distance_m']:.2f} | {bhayli['facility_snapping']['summary']['maximum_snap_distance_m']:.2f} |",
        f"| Features snapped over 50 m | {savar['facility_snapping']['summary']['features_over_50m']:,} | {bhayli['facility_snapping']['summary']['features_over_50m']:,} |",
        f"| Features over 250 m from graph | {savar['facility_snapping']['summary']['features_over_250m']:,} | {bhayli['facility_snapping']['summary']['features_over_250m']:,} |",
        "",
        "## Population-cell snapping context",
        "",
        f"The following values are copied from the committed population-access runs, not recalculated by this audit. Savar source: `{savar['population_access_source']}` (revision {savar['population_access_analysis_revision']}); Bhayli source: `{bhayli['population_access_source']}` (revision {bhayli['population_access_analysis_revision']}).",
        "",
        "| Metric | Savar | Bhayli |",
        "|---|---:|---:|",
        f"| Weak components in population analysis | {savar['population_access_context']['weakly_connected_component_count']:,} | {bhayli['population_access_context']['weakly_connected_component_count']:,} |",
        f"| Modelled population without healthcare in its weak component | {savar['population_access_context']['modelled_population_without_healthcare_in_weak_component']:,.2f} | {bhayli['population_access_context']['modelled_population_without_healthcare_in_weak_component']:,.2f} |",
        f"| Weighted median road snap (m) | {savar['population_access_context']['population_weighted_median_road_snap_m']:.2f} | {bhayli['population_access_context']['population_weighted_median_road_snap_m']:.2f} |",
        f"| Weighted P90 road snap (m) | {savar['population_access_context']['population_weighted_p90_road_snap_m']:.2f} | {bhayli['population_access_context']['population_weighted_p90_road_snap_m']:.2f} |",
        f"| Maximum cell snap (m) | {savar['population_access_context']['maximum_population_cell_snap_m']:.2f} | {bhayli['population_access_context']['maximum_population_cell_snap_m']:.2f} |",
        "",
        "## Savar clipped-to-buffered comparison",
        "",
        "| Metric | Legacy clipped | Corrected buffered |",
        "|---|---:|---:|",
        f"| Road segments | {report['legacy_savar_before_state']['road_segment_count']:,} | {savar['graph']['road_features']:,} |",
        f"| Unique OSM ways | {report['legacy_savar_before_state']['unique_osm_way_count']:,} | {savar['inventory']['unique_osm_way_count']:,} |",
        f"| Graph nodes | {report['legacy_savar_before_state']['graph_quality']['nodes']:,} | {savar['graph']['nodes']:,} |",
        f"| Directed edges | {report['legacy_savar_before_state']['graph_quality']['directed_edges']:,} | {savar['graph']['directed_edges']:,} |",
        f"| Nodes with endpoint spread over 1 m | {report['legacy_savar_before_state']['graph_quality']['nodes_spread_over_1m']:,} | {savar['graph']['nodes_spread_over_1m']:,} |",
        f"| Maximum pairwise spread (m) | {report['legacy_savar_before_state']['graph_quality']['maximum_node_coordinate_spread_m']:.3f} | {savar['graph']['maximum_node_coordinate_spread_m']:.3f} |",
        "",
        "## Near-miss endpoint candidates",
        "",
        f"- Savar: {savar['near_miss_endpoint_candidates']['candidate_pair_count']:,} cross-component endpoint pairs within {NEAR_MISS_THRESHOLD_M:.0f} m.",
        f"- Bhayli: {bhayli['near_miss_endpoint_candidates']['candidate_pair_count']:,} cross-component endpoint pairs within {NEAR_MISS_THRESHOLD_M:.0f} m.",
        "- These are review candidates, not confirmed missing links. Bridges, tunnels, parallel carriageways and grade-separated intersections may explain proximity.",
        "- Pair counts are not unique gap counts; multiple candidates can share the same endpoint node.",
        "- No nearby endpoints were automatically connected.",
        "",
        "## Interpretation and limitations",
        "",
        "- The OSM networks are current snapshots and are not field-verified road surveys.",
        "- The 2 km buffers are analytical extents, not complete citywide networks.",
        "- Mapped healthcare features are not exhaustive facility registers; OSM absence does not imply real-world absence.",
        "- Facility points and polygon representative points are snapping proxies, not verified public entrances.",
        "- Population-cell snap and disconnected-population values are inherited from committed WorldPop analysis outputs and remain modelled estimates.",
        "- A disconnected graph component is a candidate network completeness issue, not proof that residents are physically isolated.",
        "- Endpoint proximity does not establish road connectivity. No edges are created by this audit.",
        "- See the JSON output for source hashes, CRS, OSM timestamp ranges, class/oneway counts, component sizes and candidate-pair details.",
        "",
    ]
    return "\n".join(rows)


def main() -> int:
    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"Output already exists: {OUTPUT_DIR}. Use a new version folder; do not overwrite evidence."
        )
    studies = {study_id: audit_study(study_id, config) for study_id, config in STUDIES.items()}
    report = {
        "schema_version": 1,
        "audit_version": "road-network-topology-v2",
        "generated_utc": datetime.now(UTC).isoformat(),
        "near_miss_threshold_m": NEAR_MISS_THRESHOLD_M,
        "studies": studies,
        "legacy_savar_before_state": audit_legacy_savar(),
        "limitations": [
            "The audit does not validate roads or facility access in the field.",
            "Near-miss endpoint pairs are review-only and are never automatically connected.",
            "Population snapping context is inherited from previously committed WorldPop analysis runs.",
            "A disconnected component does not prove real-world isolation.",
        ],
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=False)
    (OUTPUT_DIR / "network_topology_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (OUTPUT_DIR / "network_topology_audit.md").write_text(
        markdown_report(report),
        encoding="utf-8",
    )
    print(json.dumps(
        {
            "output_dir": str(OUTPUT_DIR.relative_to(ROOT)),
            "studies": {
                study_id: {
                    "road_features": item["graph"]["road_features"],
                    "nodes": item["graph"]["nodes"],
                    "directed_edges": item["graph"]["directed_edges"],
                    "weak_components": item["graph"]["weakly_connected_components"],
                    "strong_components": item["graph"]["strongly_connected_components"],
                    "facility_snap": item["facility_snapping"]["summary"],
                    "near_miss_candidate_pairs": item["near_miss_endpoint_candidates"]["candidate_pair_count"],
                }
                for study_id, item in studies.items()
            },
            "legacy_savar_nodes_spread_over_1m": report["legacy_savar_before_state"]["graph_quality"]["nodes_spread_over_1m"],
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
