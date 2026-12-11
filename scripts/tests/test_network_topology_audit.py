from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
from pyproj import Transformer
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audit_network_topology import near_miss_endpoint_audit  # noqa: E402


def test_near_miss_endpoints_are_review_only_and_never_connected():
    roads = gpd.GeoDataFrame(
        [
            {
                "u": "a",
                "v": "b",
                "id": 1,
                "highway": "residential",
                "oneway": "no",
                "bridge": None,
                "tunnel": None,
                "layer": None,
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "x",
                "v": "y",
                "id": 2,
                "highway": "service",
                "oneway": "no",
                "bridge": "yes",
                "tunnel": None,
                "layer": "1",
                "geometry": LineString([(10.5, 0), (20, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    graph = nx.MultiDiGraph()
    graph.add_node("a", x=0.0, y=0.0)
    graph.add_node("b", x=10.0, y=0.0)
    graph.add_node("x", x=10.5, y=0.0)
    graph.add_node("y", x=20.0, y=0.0)
    graph.add_edge("a", "b")
    graph.add_edge("b", "a")
    graph.add_edge("x", "y")
    graph.add_edge("y", "x")
    before_edges = graph.number_of_edges()

    result = near_miss_endpoint_audit(
        graph,
        roads,
        threshold_m=2.0,
        coordinate_transformer=Transformer.from_crs(
            "EPSG:32646", "EPSG:4326", always_xy=True
        ),
    )

    assert result["candidate_pair_count"] >= 1
    assert all(item["review_only"] for item in result["candidate_pairs"])
    assert all(not item["auto_connected"] for item in result["candidate_pairs"])
    assert any(
        {item["node_id_a"], item["node_id_b"]} == {"b", "x"}
        and item["distance_m"] == 0.5
        and item["coordinates_wgs84"]["a"] is not None
        for item in result["candidate_pairs"]
    )
    assert graph.number_of_edges() == before_edges


def test_near_miss_report_preserves_grade_separation_tags():
    roads = gpd.GeoDataFrame(
        [
            {
                "u": "a",
                "v": "b",
                "id": 1,
                "highway": "residential",
                "oneway": "no",
                "bridge": None,
                "tunnel": None,
                "layer": None,
                "geometry": LineString([(0, 0), (10, 0)]),
            },
            {
                "u": "x",
                "v": "y",
                "id": 2,
                "highway": "primary",
                "oneway": "yes",
                "bridge": "yes",
                "tunnel": None,
                "layer": "1",
                "geometry": LineString([(10.5, 0), (20, 0)]),
            },
        ],
        crs="EPSG:32646",
    )
    graph = nx.MultiDiGraph()
    graph.add_node("a", x=0.0, y=0.0)
    graph.add_node("b", x=10.0, y=0.0)
    graph.add_node("x", x=10.5, y=0.0)
    graph.add_node("y", x=20.0, y=0.0)
    graph.add_edge("a", "b")
    graph.add_edge("x", "y")

    result = near_miss_endpoint_audit(graph, roads, threshold_m=2.0)
    pair = next(
        item
        for item in result["candidate_pairs"]
        if {item["node_id_a"], item["node_id_b"]} == {"b", "x"}
    )
    assert pair["bridge_tags"] == ["yes"]
    assert pair["layer_tags"] == ["1"]
    assert pair["review_only"] is True
    assert pair["auto_connected"] is False
