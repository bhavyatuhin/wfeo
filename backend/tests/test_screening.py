import csv
import json

import geopandas as gpd
import pytest
from shapely.geometry import MultiPolygon, Point, shape

from app.acquisition import osm, screening
from app.acquisition.osm import OverpassUnavailableError
from app.acquisition.screening import (
    BoundaryError,
    CandidateSpec,
    collapse_multipolygon,
    comparison_markdown,
    load_candidates,
    resolve_boundary,
    run_screening,
    write_comparison,
)
from tests.phase1_test_fixtures import square_geojson
from tests.synthetic import FakeFetcher


def boundary_gdf(side_m=3000, **extra):
    geom = shape(square_geojson(side_m))
    return gpd.GeoDataFrame(
        [
            {
                "osm_type": "relation",
                "osm_id": 42,
                "display_name": "Synthetic Area",
                "class": "boundary",
                **extra,
            }
        ],
        geometry=[geom],
        crs="EPSG:4326",
    )


def spec(cid="a", query="q a", published=()):
    return CandidateSpec(
        cid,
        f"Cand {cid}",
        {"type": "nominatim", "query": query},
        published_area_km2=tuple(published),
    )


# ---------------- configuration ----------------------------------------------------------------
def test_repository_candidates_file_is_valid_and_contains_no_inline_geometry():
    raw = (screening.DEFAULT_CANDIDATES_FILE).read_text(encoding="utf-8")
    assert "coordinates" not in raw  # boundaries come from OSM at run time, never typed in
    cands = load_candidates()
    assert 2 <= len(cands) <= 3
    assert all(c.boundary["type"] in screening.BOUNDARY_TYPES for c in cands)
    assert len({c.id for c in cands}) == len(cands)


def write_cfg(tmp_path, candidates):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"candidates": candidates}), encoding="utf-8")
    return p


def test_load_candidates_rejects_bad_config(tmp_path):
    ok = {"id": "a", "boundary": {"type": "nominatim", "query": "x"}}
    with pytest.raises(ValueError, match="boundary.type"):
        load_candidates(write_cfg(tmp_path, [{"id": "a", "boundary": {"type": "circle"}}]))
    with pytest.raises(ValueError, match="inline coordinates"):
        load_candidates(
            write_cfg(
                tmp_path,
                [
                    {
                        "id": "a",
                        "boundary": {"type": "geojson_file", "path": "x", "coordinates": [1]},
                    }
                ],
            )
        )
    with pytest.raises(ValueError, match="duplicate"):
        load_candidates(write_cfg(tmp_path, [ok, ok]))


# ---------------- boundary resolution -----------------------------------------------------------
def test_resolve_nominatim_records_geocoder_identity():
    f = FakeFetcher(boundaries={"q a": boundary_gdf()})
    geom, info = resolve_boundary(spec(), f)
    assert shape(geom).geom_type == "Polygon"
    assert info["geocoder_osm_id"] == 42 and info["geocoder_display_name"] == "Synthetic Area"
    assert info["query"] == {"type": "nominatim", "query": "q a"} and info["warnings"] == []


def test_non_boundary_class_and_area_mismatch_are_warned():
    f = FakeFetcher(boundaries={"q a": boundary_gdf(**{"class": "place"})})
    _, info = resolve_boundary(spec(published=[{"value": 5.0, "source": "test source"}]), f)
    text = " ".join(info["warnings"])
    assert "not an administrative" in text and "differs by 80%" in text and "test source" in text


def test_point_result_and_empty_result_are_rejected():
    pt = gpd.GeoDataFrame([{"osm_id": 1}], geometry=[Point(90.26, 23.85)], crs="EPSG:4326")
    with pytest.raises(BoundaryError, match="Point"):
        resolve_boundary(spec(), FakeFetcher(boundaries={"q a": pt}))
    with pytest.raises(BoundaryError, match="no boundary"):
        resolve_boundary(
            spec(), FakeFetcher(boundaries={"q a": gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")})
        )


def test_multipolygon_keeps_main_part_and_records_dropped_fragment():
    main = shape(square_geojson(3000))
    tiny = shape(square_geojson(50, lon=90.30))
    poly, notes = collapse_multipolygon(MultiPolygon([tiny, main]))
    assert poly.equals(main) and "dropped 1 fragment" in notes[0]


def test_multipolygon_with_two_significant_parts_needs_human_decision():
    a, b = shape(square_geojson(3000)), shape(square_geojson(3000, lon=90.35))
    with pytest.raises(BoundaryError, match="human decision"):
        collapse_multipolygon(MultiPolygon([a, b]))


def test_geojson_file_boundary(tmp_path):
    p = tmp_path / "area.geojson"
    p.write_text(
        json.dumps({"type": "Feature", "properties": {}, "geometry": square_geojson(3000)}),
        encoding="utf-8",
    )
    s = CandidateSpec("f", "File", {"type": "geojson_file", "path": str(p)})
    geom, info = resolve_boundary(s, FakeFetcher())
    assert geom["type"] == "Polygon" and info["basis"] == "human-supplied file"


def test_geojson_file_errors_are_clear(tmp_path):
    with pytest.raises(osm.InvalidStudyAreaError, match="cannot read"):
        resolve_boundary(
            CandidateSpec(
                "f", "F", {"type": "geojson_file", "path": str(tmp_path / "nope.geojson")}
            ),
            FakeFetcher(),
        )
    p = tmp_path / "two.geojson"
    p.write_text(json.dumps({"type": "FeatureCollection", "features": [{}, {}]}), encoding="utf-8")
    with pytest.raises(osm.InvalidStudyAreaError, match="exactly one"):
        osm.read_geojson_polygon(p)


# ---------------- screening run + comparison ----------------------------------------------------
def run_two(tmp_path):
    f = FakeFetcher(
        boundaries={"q a": boundary_gdf(), "q b": OverpassUnavailableError("geocoder down")}
    )
    sleeps = []
    outcomes = run_screening(
        [spec("a", "q a"), spec("b", "q b")],
        fetcher=f,
        buffer_m=500,
        output_root=tmp_path / "raw",
        manifest_dir=tmp_path / "man",
        pause_s=7,
        sleep=sleeps.append,
    )
    return outcomes, sleeps


def test_one_failure_does_not_stop_other_candidates_and_pauses_between(tmp_path):
    outcomes, sleeps = run_two(tmp_path)
    assert [o.status for o in outcomes] == ["ok", "failed"]
    assert "geocoder down" in outcomes[1].error and outcomes[1].summary is None
    assert sleeps == [7]  # polite pause between candidates
    assert outcomes[0].manifest_path.exists()
    manifest = json.loads(outcomes[0].manifest_path.read_text(encoding="utf-8"))
    assert manifest["candidate"]["boundary"]["geocoder_osm_id"] == 42


def test_comparison_outputs_contain_required_columns_and_definitions(tmp_path):
    outcomes, _ = run_two(tmp_path)
    csv_path, md_path = write_comparison(
        outcomes, osm.DEFAULT_CATEGORIES, 500, tmp_path / "cmp", stamp="T"
    )
    rows = list(csv.DictReader(csv_path.read_text(encoding="utf-8").splitlines()))
    assert [r["status"] for r in rows] == ["ok", "failed"]
    ok = rows[0]
    for col in (
        "study_area_km2",
        "total_road_length_km",
        "intersections",
        "connected_components",
        "largest_component_share",
        "pct_edges_with_maxspeed",
        "facilities_hospital",
        "facilities_clinic",
        "facilities_school",
        "facilities_fire_station",
        "facilities_police",
    ):
        assert col in ok, col
    assert (
        rows[1]["candidate_id"] == "b"
        and "geocoder down" in rows[1]["warnings"]
        and rows[1].get("intersections", "") == ""
    )

    md = md_path.read_text(encoding="utf-8")
    assert "No study area has been selected" in md and "do not show that any area floods" in md
    assert "## Metric definitions" in md and "street_count >= 3" in md
    assert "FAILED: geocoder down" in md and "(c) OpenStreetMap" in md


def test_markdown_handles_all_failed():
    out = [screening.ScreeningOutcome("x", "X", "failed", error="boom")]
    assert "FAILED: boom" in comparison_markdown(out, osm.DEFAULT_CATEGORIES, 0)


def test_screening_cli_rejects_unknown_ids(tmp_path, capsys):
    p = write_cfg(tmp_path, [{"id": "a", "boundary": {"type": "nominatim", "query": "x"}}])
    assert screening.main(["--candidates", str(p), "--only", "zzz"]) == 2
    assert "unknown candidate ids" in capsys.readouterr().err
