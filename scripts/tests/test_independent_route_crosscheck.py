from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import LineString
from scipy.sparse import csr_matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audit_independent_route_crosscheck import (  # noqa: E402
    build_independent_arcs,
    distance_matches,
    distances_from,
    oneway_direction,
    sparse_graph,
    status_for,
)


def test_oneway_semantics_fail_closed_for_unknown_and_conditional():
    assert oneway_direction("yes") == "forward"
    assert oneway_direction("-1") == "reverse"
    assert oneway_direction("no") == "both"
    assert oneway_direction(None, "roundabout", "residential") == "forward"
    assert oneway_direction(None, None, "motorway") == "forward"
    assert oneway_direction("alternating") == "unknown"
    assert oneway_direction("no", conditional="yes @ (Mo-Fr)") == "unknown"


def test_independent_arc_builder_preserves_direction_and_removes_only_target_segment():
    roads = gpd.GeoDataFrame(
        [
            {"u": "1", "v": "2", "id": "10", "oneway": "yes", "highway": "primary",
             "geometry": LineString([(0, 0), (10, 0)])},
            {"u": "2", "v": "3", "id": "11", "oneway": "no", "highway": "residential",
             "geometry": LineString([(10, 0), (20, 0)])},
        ],
        geometry="geometry",
        crs="EPSG:32646",
    )
    baseline, closure, counts = build_independent_arcs(roads, "0")
    assert baseline == [("1", "2", 10.0), ("2", "3", 10.0), ("3", "2", 10.0)]
    assert closure == [("2", "3", 10.0), ("3", "2", 10.0)]
    assert counts["removed_arcs"] == 1


def test_sparse_solver_handles_parallel_edges_and_directed_unreachability():
    arcs = [
        ("a", "b", 9.0),
        ("a", "b", 4.0),
        ("b", "c", 5.0),
    ]
    nodes = ["a", "b", "c"]
    graph = sparse_graph(arcs, nodes)
    result = distances_from(graph, nodes, ["a", "c"])
    assert result["a"][2] == pytest.approx(9.0)
    assert result["c"][0] == float("inf")
    assert status_for(result["a"][2]) == "reachable"
    assert status_for(result["c"][0]) == "unreachable"


def test_distance_tolerance_and_unreachable_comparison():
    assert distance_matches(100.0, 100.01)
    assert not distance_matches(100.0, 100.2)
    assert distance_matches(None, float("inf"))
