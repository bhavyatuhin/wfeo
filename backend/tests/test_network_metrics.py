import networkx as nx
import pytest
import shapely

from app.network.metrics import (
    compute_graph_metrics,
    require_projected,
    street_counts,
    subgraph_within,
)
from tests.synthetic import CX, CY, make_graph, projected, toy_study_graph


def plus():
    nodes = {0: (0, 0), 1: (1000, 0), 2: (-1000, 0), 3: (0, 1000), 4: (0, -1000)}
    return make_graph(nodes, [(0, a, {}) for a in (1, 2, 3, 4)])


def test_plus_network_known_answers():
    m = compute_graph_metrics(projected(plus()), area_km2=4.0)
    assert m["road_segments"] == 4 and m["directed_edges"] == 8  # reciprocal edges count once
    assert m["total_road_length_km"] == pytest.approx(4.0, rel=1e-9)
    assert m["road_density_km_per_km2"] == pytest.approx(1.0)
    assert m["intersections"] == 1 and m["dead_ends"] == 4
    assert m["intersection_density_per_km2"] == pytest.approx(0.25)
    assert m["connected_components"] == 1 and m["largest_component_share"] == 1.0


def test_toy_study_graph_known_answers():
    G = projected(toy_study_graph())
    m = compute_graph_metrics(G, area_km2=9.0)
    # 24 grid segments (800 m) + fragment (300 m) + spur (1800 m)
    assert m["total_road_length_km"] == pytest.approx(19.2 + 0.3 + 1.8, rel=1e-9)
    assert m["connected_components"] == 2
    assert m["largest_component_share"] == pytest.approx(17 / 19)  # 16 grid + spur node vs 2


def test_components_and_largest_share():
    nodes = {1: (0, 0), 2: (100, 0), 3: (200, 0), 10: (5000, 0), 11: (5100, 0)}
    G = projected(make_graph(nodes, [(1, 2, {}), (2, 3, {}), (10, 11, {})]))
    m = compute_graph_metrics(G, area_km2=1.0)
    assert m["connected_components"] == 2
    assert m["largest_component_share"] == pytest.approx(3 / 5)


def test_one_way_chain_weak_vs_strong():
    nodes = {1: (0, 0), 2: (100, 0), 3: (200, 0)}
    G = projected(make_graph(nodes, [(1, 2, {}), (2, 3, {})], one_way=True))
    m = compute_graph_metrics(G, area_km2=1.0)
    assert m["connected_components"] == 1 and m["largest_component_share"] == 1.0
    assert m["largest_strong_component_share"] == pytest.approx(1 / 3)
    assert m["road_segments"] == 2 and m["directed_edges"] == 2


def test_maxspeed_shares_by_count_and_length():
    nodes = {1: (0, 0), 2: (100, 0), 3: (400, 0), 4: (1400, 0)}  # segments 100, 300, 1000 m
    edges = [(1, 2, {"maxspeed": "40"}), (2, 3, {}), (3, 4, {"maxspeed": ["50", "40"]})]
    m = compute_graph_metrics(projected(make_graph(nodes, edges)), area_km2=1.0)
    assert m["edges_with_maxspeed"] == 2
    assert m["pct_edges_with_maxspeed"] == pytest.approx(100 * 2 / 3)
    assert m["pct_length_with_maxspeed"] == pytest.approx(100 * 1100 / 1400)


@pytest.mark.parametrize("empty", ["", "   ", None, float("nan"), []])
def test_empty_maxspeed_values_do_not_count(empty):
    nodes = {1: (0, 0), 2: (100, 0)}
    G = make_graph(nodes, [(1, 2, {"maxspeed": empty})])
    m = compute_graph_metrics(projected(G), area_km2=1.0)
    assert m["edges_with_maxspeed"] == 0 and m["pct_edges_with_maxspeed"] == 0.0


def test_no_maxspeed_attribute_at_all():
    m = compute_graph_metrics(projected(plus()), area_km2=4.0)
    assert m["pct_edges_with_maxspeed"] == 0.0 and m["pct_length_with_maxspeed"] == 0.0


def test_empty_graph_is_handled():
    G = projected(plus())
    empty = G.subgraph([]).copy()
    m = compute_graph_metrics(empty, area_km2=1.0)
    assert m["nodes"] == 0 and m["largest_component_share"] is None and m["intersections"] == 0


def test_nodes_without_edges():
    G = nx.MultiDiGraph(crs="EPSG:32646")
    G.add_node(1, x=0.0, y=0.0)
    G.add_node(2, x=10.0, y=0.0)
    m = compute_graph_metrics(G, area_km2=1.0)
    assert m["connected_components"] == 2 and m["total_road_length_km"] == 0.0


def test_unprojected_graph_is_rejected():
    with pytest.raises(ValueError, match="projected"):
        compute_graph_metrics(plus(), area_km2=1.0)
    with pytest.raises(ValueError, match="projected"):
        require_projected(nx.MultiDiGraph())


def test_nonpositive_area_is_rejected():
    with pytest.raises(ValueError, match="positive"):
        compute_graph_metrics(projected(plus()), area_km2=0)


def test_street_counts_prefers_precomputed_attribute():
    G = projected(plus())
    nx.set_node_attributes(G, {n: 7 for n in G.nodes}, "street_count")
    assert set(street_counts(G).values()) == {7}


def test_street_count_override_keeps_true_degree_for_boundary_nodes():
    # Truncating to a polygon must not turn a real intersection into a dead end.
    G = projected(plus())
    full = street_counts(G)
    poly = shapely.box(CX - 500, CY - 500, CX + 1500, CY + 500)  # keeps node 0 and node 1 only
    sub = subgraph_within(G, poly)
    assert set(sub.nodes) == {0, 1}
    m_naive = compute_graph_metrics(sub, area_km2=1.0)
    m_true = compute_graph_metrics(sub, area_km2=1.0, street_count=full)
    assert m_naive["intersections"] == 0  # degree seen inside only
    assert m_true["intersections"] == 1  # true degree 4


def test_edge_length_is_geometrically_clipped_to_polygon():
    # A 1 km physical road crosses a 500 m-wide study polygon; only 500 m counts.
    nodes = {1: (0, 0), 2: (1000, 0)}
    full = projected(make_graph(nodes, [(1, 2, {"maxspeed": "40"})]))
    topology = full.subgraph([]).copy()
    poly = shapely.box(CX + 250, CY - 100, CX + 750, CY + 100)
    m = compute_graph_metrics(
        topology, area_km2=0.1, edge_source_graph=full, edge_clip_polygon=poly
    )
    assert m["total_road_length_km"] == pytest.approx(0.5)
    assert m["road_segments"] == 1
    assert m["pct_edges_with_maxspeed"] == pytest.approx(100.0)


def test_edge_length_clipping_excludes_fully_outside_roads():
    nodes = {1: (0, 0), 2: (1000, 0)}
    full = projected(make_graph(nodes, [(1, 2, {})]))
    topology = full.subgraph([]).copy()
    poly = shapely.box(1200, -100, 1500, 100)
    m = compute_graph_metrics(
        topology, area_km2=0.1, edge_source_graph=full, edge_clip_polygon=poly
    )
    assert m["total_road_length_km"] == 0.0
    assert m["road_segments"] == 0
