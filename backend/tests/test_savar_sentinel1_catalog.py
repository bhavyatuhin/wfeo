from __future__ import annotations

import importlib.util
from pathlib import Path

from shapely import wkt

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "query_savar_sentinel1_catalog",
    ROOT / "scripts/query_savar_sentinel1_catalog.py",
)
assert SPEC is not None and SPEC.loader is not None
CATALOG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CATALOG)


def test_sentinel_catalogue_boundary_is_closed_valid_and_simplified():
    query_wkt, metadata = CATALOG.load_boundary_wkt()
    geometry = wkt.loads(query_wkt)

    assert geometry.is_valid
    assert geometry.geom_type == "Polygon"
    assert metadata["query_vertex_count"] < metadata["source_vertex_count"]
    assert metadata["query_vertex_count"] <= 400
    coordinates = list(geometry.exterior.coords)
    assert coordinates[0] == coordinates[-1]


def test_sentinel_catalogue_windows_are_ordered_and_non_overlapping():
    windows = list(CATALOG.WINDOWS.values())
    assert len(windows) == 3
    assert windows[0]["end"] < windows[1]["start"]
    assert windows[1]["end"] < windows[2]["start"]
    assert windows[1]["start"].startswith("2023-10-04")
    assert windows[1]["end"].startswith("2023-10-09")
