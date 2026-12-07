from __future__ import annotations

import importlib.util
from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "extract_waterways.py"
SPEC = importlib.util.spec_from_file_location("extract_waterways", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def make_features() -> gpd.GeoDataFrame:
    rows = [
        {"osm_type": "way", "id": 1, "version": 1, "waterway": "drain"},
        {
            "osm_type": "way",
            "id": 2,
            "version": 1,
            "waterway": "ditch",
            "covered": "yes",
        },
        {"osm_type": "way", "id": 3, "version": 1, "culvert": "yes"},
        {"osm_type": "way", "id": 4, "version": 1, "tunnel": "culvert"},
        {
            "osm_type": "way",
            "id": 5,
            "version": 1,
            "man_made": "pipeline",
            "substance": "water",
        },
        {"osm_type": "way", "id": 6, "version": 1, "waterway": "stream"},
        {"osm_type": "way", "id": 7, "version": 1, "culvert": "no"},
        {
            "osm_type": "way",
            "id": 8,
            "version": 1,
            "man_made": "pipeline",
            "substance": "gas",
        },
    ]
    geometry = [LineString([(0, 0), (1, 0)]) for _ in rows]
    return gpd.GeoDataFrame(rows, geometry=geometry, crs="EPSG:4326")


def test_classifies_only_explicit_drainage_evidence():
    result = MODULE.classify_drainage_candidates(make_features())
    assert result["id"].tolist() == [1, 2, 3, 4, 5]
    assert result["drainage_candidate_type"].tolist() == [
        "mapped_open_drain_or_ditch",
        "mapped_open_drain_or_ditch",
        "mapped_culvert_tag",
        "mapped_culvert_tunnel",
        "mapped_water_or_stormwater_pipeline",
    ]


def test_preserves_tag_evidence_and_covered_attribute():
    result = MODULE.classify_drainage_candidates(make_features())
    covered = result.loc[result["id"] == 2].iloc[0]
    assert covered["drainage_evidence_tags"] == "waterway=ditch;covered=yes"


def test_empty_input_returns_empty_geodataframe_with_schema():
    source = make_features().iloc[0:0].copy()
    result = MODULE.classify_drainage_candidates(source)
    assert result.empty
    assert "drainage_candidate_type" in result.columns
    assert "drainage_evidence_tags" in result.columns
