"""Road-network screening metrics (Phase 1).

All lengths come from edge geometry in a *local projected metric CRS* selected for the study
area, not from latitude/longitude. Graphs passed in must already be projected.

Terminology used in the screening table (also written next to every comparison table):
see METRIC_DEFINITIONS.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import networkx as nx
import numpy as np
import osmnx as ox
import shapely
from pyproj import CRS

METRIC_DEFINITIONS: dict[str, str] = {
    "area_km2": (
        "Area of the study polygon, computed in the study area's projected metric CRS "
        "(not the buffered area)."
    ),
    "total_road_length_km": (
        "Sum of physical road-segment geometry clipped to the study polygon (km). "
        "Reciprocal directed edges of a two-way road are counted once. Length is measured on "
        "projected edge geometry; crossing segments contribute only their in-polygon portion."
    ),
    "road_segments": (
        "Number of physical road segments (undirected edges) after OSMnx simplification; one "
        "segment runs between two intersections/dead ends, so counts depend on simplification."
    ),
    "intersections": (
        "Graph nodes where three or more physical street segments meet (street_count >= 3). "
        "Dead ends (street_count = 1) are reported separately. No intersection consolidation "
        "is applied, so complex junctions and dual carriageways can inflate the count."
    ),
    "connected_components": (
        "Number of weakly connected components of the road graph inside the study polygon "
        "(direction ignored). Fragments may be joined by roads outside the polygon; see the "
        "buffered_* columns for the same measure including the acquisition buffer."
    ),
    "largest_component_share": (
        "Share of nodes in the largest weakly connected component (0-1). Computed on nodes, "
        "not length."
    ),
    "largest_strong_component_share": (
        "Share of nodes in the largest strongly connected component (0-1): nodes that can reach "
        "each other respecting one-way restrictions."
    ),
    "pct_edges_with_maxspeed": (
        "Percentage of physical road segments carrying a non-empty OSM 'maxspeed' tag. This "
        "measures tag availability only, not whether the value is correct."
    ),
    "pct_length_with_maxspeed": "As above but weighted by segment length.",
    "facilities_<category>": (
        "Count of OSM features (nodes, ways or relations) classified into the category by tag "
        "rules, one primary category per feature, inside the study polygon. Counts reflect what "
        "is mapped in OSM, not what exists."
    ),
}


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    if isinstance(value, (list, tuple, set)):
        return any(_has_value(v) for v in value)
    if isinstance(value, str):
        return value.strip() != ""
    return True


def require_projected(G: nx.MultiDiGraph) -> None:
    crs = G.graph.get("crs")
    if crs is None or not CRS.from_user_input(crs).is_projected:
        raise ValueError(
            "graph must be projected to a metric CRS (e.g. the appropriate local UTM zone) first"
        )


def street_counts(G: nx.MultiDiGraph) -> dict[int, int]:
    """Physical street segments per node; uses the OSMnx 'street_count' attribute if complete."""
    attr = {n: d.get("street_count") for n, d in G.nodes(data=True)}
    if G.number_of_nodes() and all(v is not None for v in attr.values()):
        return {n: int(v) for n, v in attr.items()}
    return dict(ox.stats.count_streets_per_node(G))


def subgraph_within(G: nx.MultiDiGraph, polygon_metric: shapely.Polygon) -> nx.MultiDiGraph:
    """Induced subgraph on nodes inside a polygon given in the graph's (projected) CRS."""
    require_projected(G)
    ids = list(G.nodes)
    if not ids:
        return G.copy()
    xs = np.array([G.nodes[n]["x"] for n in ids], dtype=float)
    ys = np.array([G.nodes[n]["y"] for n in ids], dtype=float)
    inside = shapely.contains_xy(polygon_metric, xs, ys)
    return G.subgraph([n for n, m in zip(ids, inside, strict=True) if m]).copy()


def compute_graph_metrics(
    G: nx.MultiDiGraph,
    *,
    area_km2: float,
    street_count: Mapping[int, int] | None = None,
    edge_source_graph: nx.MultiDiGraph | None = None,
    edge_clip_polygon: shapely.Geometry | None = None,
) -> dict[str, float | int | None]:
    """Screening metrics for a projected road graph.

    ``G`` supplies the in-area topology metrics. When ``edge_source_graph`` and
    ``edge_clip_polygon`` are supplied, road-length/tag metrics are computed from the full
    acquired graph after geometrically clipping each physical (undirected) edge to the polygon.
    This retains the in-polygon portions of roads whose endpoints both lie outside the polygon.
    All inputs must use the same projected metric CRS.
    """
    require_projected(G)
    if area_km2 <= 0:
        raise ValueError("area_km2 must be positive")

    n = G.number_of_nodes()
    out: dict[str, float | int | None] = {
        "nodes": n,
        "directed_edges": G.number_of_edges(),
        "road_segments": 0,
        "total_road_length_km": 0.0,
        "road_density_km_per_km2": 0.0,
        "intersections": 0,
        "intersection_density_per_km2": 0.0,
        "dead_ends": 0,
        "connected_components": 0,
        "largest_component_share": None,
        "largest_strong_component_share": None,
        "edges_with_maxspeed": 0,
        "pct_edges_with_maxspeed": None,
        "pct_length_with_maxspeed": None,
    }
    if n > 0:
        counts = dict(street_count) if street_count is not None else street_counts(G)
        node_counts = [counts[v] for v in G.nodes if v in counts]
        out["intersections"] = sum(1 for c in node_counts if c >= 3)
        out["dead_ends"] = sum(1 for c in node_counts if c == 1)
        out["intersection_density_per_km2"] = out["intersections"] / area_km2

        weak = [len(c) for c in nx.weakly_connected_components(G)]
        strong = [len(c) for c in nx.strongly_connected_components(G)]
        out["connected_components"] = len(weak)
        out["largest_component_share"] = max(weak) / n
        out["largest_strong_component_share"] = max(strong) / n

    source = edge_source_graph if edge_source_graph is not None else G
    require_projected(source)
    if edge_clip_polygon is not None and edge_source_graph is None:
        # It is valid to clip G itself, but callers should pass the full graph when G is a
        # node-filtered subgraph so boundary-crossing segments are not lost.
        pass
    if source.number_of_edges() == 0:
        return out

    undirected = ox.convert.to_undirected(source)
    edges = ox.convert.graph_to_gdfs(undirected, nodes=False, edges=True, fill_edge_geometry=True)
    if edge_clip_polygon is not None:
        if not shapely.is_valid(edge_clip_polygon) or edge_clip_polygon.is_empty:
            raise ValueError("edge_clip_polygon must be a non-empty valid geometry")
        clipped = edges.geometry.intersection(edge_clip_polygon)
        lengths_all = clipped.length.to_numpy(dtype=float)
        keep = lengths_all > 0.0
        edges = edges.loc[keep].copy()
        edges.geometry = clipped.loc[keep]
    lengths_m = edges.geometry.length.to_numpy(dtype=float)
    if len(edges) == 0:
        out["road_segments"] = 0
        out["total_road_length_km"] = 0.0
        out["road_density_km_per_km2"] = 0.0
        out["edges_with_maxspeed"] = 0
        out["pct_edges_with_maxspeed"] = 0.0
        out["pct_length_with_maxspeed"] = None
        return out
    if "maxspeed" in edges.columns:
        has_ms = np.array([_has_value(v) for v in edges["maxspeed"]], dtype=bool)
    else:
        has_ms = np.zeros(len(edges), dtype=bool)

    total_m = float(lengths_m.sum())
    out["road_segments"] = int(len(edges))
    out["total_road_length_km"] = total_m / 1000.0
    out["road_density_km_per_km2"] = total_m / 1000.0 / area_km2
    out["edges_with_maxspeed"] = int(has_ms.sum())
    out["pct_edges_with_maxspeed"] = 100.0 * float(has_ms.sum()) / len(edges)
    out["pct_length_with_maxspeed"] = (
        100.0 * float(lengths_m[has_ms].sum()) / total_m if total_m > 0 else None
    )
    return out
