from __future__ import annotations

import importlib.util
from pathlib import Path

import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parents[2]


def load_script(name: str, relative_path: str):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / relative_path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ACCESS = load_script(
    "build_savar_population_weighted_access",
    "scripts/build_savar_population_weighted_access.py",
)
EXTRACT = load_script(
    "extract_savar_buffered_osm_network",
    "scripts/extract_savar_buffered_osm_network.py",
)


def test_weighted_quantile_uses_population_weights():
    assert ACCESS.weighted_quantile([100, 200, 300], [1, 8, 1], 0.5) == 200


def test_n5_hypothetical_closure_removes_only_configured_way():
    graph = nx.MultiDiGraph()
    graph.add_edge("a", "b", length_m=10.0, way_id="384957857")
    graph.add_edge("b", "a", length_m=10.0, way_id="384957857")
    graph.add_edge("b", "c", length_m=15.0, way_id="other")

    disrupted, removed = ACCESS.build_simple_digraph(graph, closed=True)

    assert removed == 2
    assert not disrupted.has_edge("a", "b")
    assert not disrupted.has_edge("b", "a")
    assert disrupted.has_edge("b", "c")


def test_reverse_multisource_distances_measure_access_to_facilities():
    graph = nx.DiGraph()
    graph.add_edge("a", "b", length_m=10.0)
    graph.add_edge("b", "c", length_m=20.0)

    distances = ACCESS.multi_source_distances(
        graph, [("c", 0.0)], reverse=True
    )

    assert distances["c"] == 0.0
    assert distances["b"] == 20.0
    assert distances["a"] == 30.0


def test_buffered_osm_node_audit_reports_endpoint_disagreement():
    roads = gpd.GeoDataFrame(
        [
            {"u": "left", "v": "shared"},
            {"u": "shared", "v": "right"},
        ],
        geometry=[
            LineString([(0, 0), (100, 0)]),
            LineString([(101.5, 0), (200, 0)]),
        ],
        crs="EPSG:32646",
    )

    audit = EXTRACT.node_coordinate_audit(roads)

    assert audit["unique_graph_nodes"] == 3
    assert audit["nodes_with_spread_over_1m"] == 1
    assert audit["maximum_pairwise_spread_m"] == 1.5
