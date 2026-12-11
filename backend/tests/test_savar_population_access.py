from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString, Point, box

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_PATH = str(ROOT / "scripts")
if SCRIPTS_PATH not in sys.path:
    sys.path.insert(0, SCRIPTS_PATH)


def load_script(name: str, relative_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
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


def test_n5_hypothetical_closure_removes_only_configured_111m_edge():
    graph = nx.MultiDiGraph()
    graph.add_edge("a", "b", length_m=50.0, way_id="384957857")
    graph.add_edge(
        "5619406354",
        "2987573545",
        length_m=111.083,
        way_id="384957857",
    )
    graph.add_edge("2987573545", "c", length_m=50.0, way_id="384957857")
    graph.add_edge("b", "c", length_m=15.0, way_id="other")

    audit = ACCESS.closure_edge_audit(graph)
    disrupted, removed = ACCESS.build_simple_digraph(graph, closed=True)

    assert audit["directed_edge_count"] == 1
    assert audit["physical_segment_count"] == 1
    assert audit["segment_length_m"] == 111.083
    assert removed == 1
    assert not disrupted.has_edge("5619406354", "2987573545")
    assert disrupted.has_edge("a", "b")
    assert disrupted.has_edge("2987573545", "c")
    assert disrupted.has_edge("b", "c")


def test_reverse_multisource_distances_measure_access_to_facilities():
    graph = nx.DiGraph()
    graph.add_edge("a", "b", length_m=10.0)
    graph.add_edge("b", "c", length_m=20.0)

    distances = ACCESS.multi_source_distances(graph, [("c", 0.0)], reverse=True)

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


def test_buffered_drainage_candidates_require_explicit_osm_tags():
    source = gpd.GeoDataFrame(
        [
            {"id": 1, "waterway": "drain"},
            {"id": 2, "culvert": "yes"},
            {"id": 3, "waterway": "stream"},
            {"id": 4, "culvert": "no"},
            {"id": 5, "waterway": "drain", "tunnel": "culvert"},
            {"id": 6, "waterway": "ditch"},
        ],
        geometry=[LineString([(0, 0), (1, 0)]) for _ in range(6)],
        crs="EPSG:4326",
    )

    result = EXTRACT.classify_drainage_candidates(source)

    assert result["id"].tolist() == [1, 2, 5, 6]
    assert result["drainage_candidate_type"].tolist() == [
        "mapped_drain_candidate",
        "mapped_culvert_candidate",
        "mapped_culvert_candidate",
        "mapped_ditch_candidate",
    ]
    assert result.iloc[2]["drainage_evidence_tags"] == "waterway=drain;tunnel=culvert"


def test_healthcare_feature_snap_audit_distinguishes_features_from_unique_nodes():
    graph = nx.MultiDiGraph()
    graph.add_node("n1", x=0.0, y=0.0)
    graph.add_node("n2", x=1000.0, y=0.0)
    facilities = gpd.GeoDataFrame(
        [
            {"id": 1, "amenity": "hospital"},
            {"id": 2, "amenity": "clinic"},
            {"id": 3, "amenity": "pharmacy"},
            {"id": 4, "amenity": "dentist"},
            {"id": 5, "emergency": "yes"},
            {"id": 6},
        ],
        geometry=[
            Point(10, 0),
            Point(100, 0),
            Point(200, 0),
            Point(500, 0),
            Point(900, 0),
            None,
        ],
        crs="EPSG:32646",
    )

    seeds, diagnostics = ACCESS.facility_seeds(
        facilities,
        graph,
        lambda geometry: geometry if geometry is not None else None,
    )

    assert len(diagnostics) == 6
    assert len(seeds) == 2
    assert [item["facility_category"] for item in diagnostics] == [
        "hospital",
        "clinic",
        "pharmacy",
        "dentist",
        "emergency_tagged_unclassified",
        "unclassified",
    ]
    assert [item["snap_status"] for item in diagnostics] == [
        "within_50m",
        "50_to_100m",
        "100_to_250m",
        "over_250m",
        "50_to_100m",
        "no_access_point",
    ]


def test_drainage_candidate_priority_uses_boundary_and_landmark_distance():
    candidates = gpd.GeoDataFrame(
        [
            {"id": 1, "drainage_candidate_type": "mapped_drain_candidate"},
            {"id": 2, "drainage_candidate_type": "mapped_culvert_candidate"},
            {"id": 3, "drainage_candidate_type": "mapped_ditch_candidate"},
        ],
        geometry=[
            LineString([(45, 50), (55, 50)]),
            LineString([(700, 50), (710, 50)]),
            LineString([(1200, 50), (1210, 50)]),
        ],
        crs="EPSG:32646",
    )

    records = EXTRACT.drainage_candidate_priority_records(
        candidates, box(0, 0, 100, 100), Point(50, 50)
    )

    assert [record["osm_id"] for record in records] == [1, 2, 3]
    assert records[0]["intersects_project_boundary"] is True
    assert records[0]["field_survey_priority"] == "within_boundary_near_n5_landmark"
    assert records[1]["field_survey_priority"] == "buffer_only_near_n5_landmark"
    assert records[2]["field_survey_priority"] == "buffer_only"
