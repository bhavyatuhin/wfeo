"""SYNTHETIC test helpers. Nothing here is OpenStreetMap data or an observation.

Toy network (all coordinates are metres east/north of a Savar-area anchor, EPSG:32646):
  * 4x4 grid, nodes at x,y in {-1200,-400,400,1200}, 800 m spacing  -> 24 segments = 19.2 km
      - 12 intersections (8 edge nodes with 3 streets, 4 inner nodes with 4; corners have 2)
      - maxspeed tag on the 3 horizontal edges of each of the two lowest rows (6 edges)
  * a disconnected fragment inside the study area: 2 nodes, one 300 m segment (no maxspeed)
  * an 'outside' spur: node at x=3000 joined to the grid, 1800 m (outside a 3000 m square area)
"""

from __future__ import annotations

import geopandas as gpd
import networkx as nx
import osmnx as ox
import pandas as pd
from pyproj import Transformer
from shapely.geometry import Point, Polygon

from tests.phase1_test_fixtures import ANCHOR_LAT, ANCHOR_LON

_TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32646", always_xy=True)
_TO_LL = Transformer.from_crs("EPSG:32646", "EPSG:4326", always_xy=True)
CX, CY = _TO_UTM.transform(ANCHOR_LON, ANCHOR_LAT)

BANGLA_NAME = (
    "\u09b8\u09be\u09ad\u09be\u09b0 \u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2"  # UTF-8 check
)


def lonlat(dx: float, dy: float) -> tuple[float, float]:
    return _TO_LL.transform(CX + dx, CY + dy)


def make_graph(
    nodes: dict[int, tuple[float, float]],
    edges: list[tuple[int, int, dict]],
    one_way: bool = False,
) -> nx.MultiDiGraph:
    """Unprojected (EPSG:4326) OSMnx-style graph; edge 'length' is the straight-line distance."""
    G = nx.MultiDiGraph(crs="EPSG:4326")
    for n, (dx, dy) in nodes.items():
        lon, lat = lonlat(dx, dy)
        G.add_node(n, x=lon, y=lat)
    for u, v, attrs in edges:
        (x1, y1), (x2, y2) = nodes[u], nodes[v]
        length = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5
        a = {"length": length, "highway": "residential", **attrs}
        G.add_edge(u, v, 0, **a)
        if not one_way:
            G.add_edge(v, u, 0, **a)
    return G


def projected(G: nx.MultiDiGraph) -> nx.MultiDiGraph:
    return ox.projection.project_graph(G, to_crs="EPSG:32646")


def toy_study_graph() -> nx.MultiDiGraph:
    coords = [-1200, -400, 400, 1200]
    nodes: dict[int, tuple[float, float]] = {}
    ids = {}
    k = 1
    for j, y in enumerate(coords):
        for i, x in enumerate(coords):
            ids[(i, j)] = k
            nodes[k] = (x, y)
            k += 1
    edges: list[tuple[int, int, dict]] = []
    for j in range(4):
        for i in range(4):
            if i < 3:
                tag = {"maxspeed": "40"} if j in (0, 1) else {}
                edges.append((ids[(i, j)], ids[(i + 1, j)], tag))
            if j < 3:
                edges.append((ids[(i, j)], ids[(i, j + 1)], {}))
    nodes[100], nodes[101] = (0.0, 1400.0), (300.0, 1400.0)  # fragment inside the study area
    edges.append((100, 101, {}))
    nodes[200] = (3000.0, 400.0)  # outside spur joined to node at (1200, 400)
    edges.append((ids[(3, 2)], 200, {"highway": "primary"}))
    return make_graph(nodes, edges)


def toy_features() -> gpd.GeoDataFrame:
    """OSMnx-shaped feature table (index = element, id). SYNTHETIC."""

    def box(dx, dy, half=30.0):
        return Polygon(
            [
                lonlat(dx - half, dy - half),
                lonlat(dx + half, dy - half),
                lonlat(dx + half, dy + half),
                lonlat(dx - half, dy + half),
            ]
        )

    rows = [
        (
            ("node", 1),
            {"amenity": "hospital", "name": BANGLA_NAME, "beds": "50"},
            Point(*lonlat(0, 0)),
        ),
        (("way", 2), {"amenity": "school", "name": "Synthetic School"}, box(500, 500)),
        (("node", 3), {"healthcare": "clinic"}, Point(*lonlat(2500, 0))),  # outside study area
        (("node", 4), {"amenity": "fire_station;police"}, Point(*lonlat(-500, -500))),  # priority
        (("node", 5), {"amenity": "hospital", "healthcare": "clinic"}, Point(*lonlat(100, 100))),
        (("node", 6), {"amenity": "pharmacy"}, Point(*lonlat(0, 200))),  # not a default category
        (("way", 7), {"amenity": "police"}, box(-700, 700)),
    ]
    idx = pd.MultiIndex.from_tuples([r[0] for r in rows], names=["element", "id"])
    df = pd.DataFrame([r[1] for r in rows], index=idx)
    return gpd.GeoDataFrame(df, geometry=[r[2] for r in rows], crs="EPSG:4326")


class FakeFetcher:
    """Synthetic OSMFetcher: returns canned data, never touches the network."""

    is_real = False
    name = "synthetic-test-fetcher"

    def __init__(self, graph=None, features=None, boundaries=None, fail: Exception | None = None):
        self.graph = graph if graph is not None else toy_study_graph()
        self.features = features if features is not None else toy_features()
        self.boundaries = boundaries or {}
        self.fail = fail
        self.calls: list[str] = []

    def fetch_graph(self, polygon, **kwargs):
        self.calls.append("graph")
        if self.fail:
            raise self.fail
        return self.graph.copy()

    def fetch_features(self, polygon, tags):
        self.calls.append("features")
        return self.features.copy()

    def fetch_boundary(self, spec):
        self.calls.append("boundary")
        result = self.boundaries.get(spec.get("query") or spec.get("id"))
        if isinstance(result, Exception):
            raise result
        return result

    def describe(self):
        return {"fetcher": self.name}


class FakeRealFetcher(FakeFetcher):
    """Claims is_real=True so the REAL provenance code path can be unit-tested. Test-only; output
    goes to tmp directories and is never data."""

    is_real = True
