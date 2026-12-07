import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

import networkx as nx
import osmnx as ox
import pytest
import requests
from shapely.geometry import shape

from app.acquisition import osm
from app.acquisition.osm import (
    DEFAULT_CATEGORIES,
    REPO_DATA_DIR,
    AcquisitionError,
    FacilityCategory,
    InvalidStudyAreaError,
    NoDataError,
    OsmnxFetcher,
    OverpassUnavailableError,
    SyntheticDataGuardError,
    acquire_osm,
    buffered_polygon,
    build_categories,
    classify_facilities,
    overpass_tag_filter,
)
from tests.phase1_test_fixtures import square_geojson
from tests.synthetic import BANGLA_NAME, FakeFetcher, FakeRealFetcher, make_graph, toy_features


def run(tmp_path, fetcher=None, geojson=None, **kw):
    return acquire_osm(
        geojson or square_geojson(3000),
        candidate_id="toy_area",
        candidate_name="Toy area (SYNTHETIC)",
        buffer_m=kw.pop("buffer_m", 500),
        output_root=tmp_path / "raw",
        manifest_dir=tmp_path / "manifests",
        fetcher=fetcher or FakeFetcher(),
        run_id="20260101T000000Z",
        **kw,
    )


# ---------------- facility categories ----------------------------------------------------
def study_metric():
    return osm.to_metric(shape(square_geojson(3000)))


def study_metric_crs():
    return osm.metric_crs_for_geometry(shape(square_geojson(3000)))


def test_classification_priority_semicolons_and_dropped():
    fac, dropped = classify_facilities(
        toy_features(), DEFAULT_CATEGORIES, study_metric(), study_metric_crs()
    )
    by_id = {r.osm_id: r for r in fac.itertuples()}
    assert by_id[4].category == "fire_station"  # 'fire_station;police': first by priority
    assert by_id[5].category == "hospital"  # amenity=hospital beats healthcare=clinic
    assert 6 not in by_id and dropped == 1  # pharmacy: not a default category
    assert by_id[1].name == BANGLA_NAME and by_id[3].name is None  # missing tag -> null
    assert set(fac["osm_geometry_type"]) == {"Point", "Polygon"}
    assert len(fac) == 6


def test_study_area_membership_uses_representative_point():
    fac, _ = classify_facilities(
        toy_features(), DEFAULT_CATEGORIES, study_metric(), study_metric_crs()
    )
    inside = {r.osm_id for r in fac.itertuples() if r.in_study_area}
    assert inside == {1, 2, 4, 5, 7}  # node 3 is 2.5 km east: outside 1.5 km half-width
    assert fac.crs.to_string() == "EPSG:4326"
    assert all(g.geom_type == "Point" for g in fac.geometry)


def test_optional_and_custom_categories():
    cats = build_categories(["pharmacy"], {"shelter": {"emergency": ["assembly_point"]}})
    assert [c.name for c in cats][-2:] == ["pharmacy", "shelter"]
    fac, dropped = classify_facilities(toy_features(), cats, study_metric(), study_metric_crs())
    assert "pharmacy" in set(fac["category"]) and dropped == 0
    assert overpass_tag_filter(cats)["emergency"] == ["assembly_point"]
    with pytest.raises(ValueError, match="unknown optional"):
        build_categories(["nope"])
    with pytest.raises(ValueError, match="duplicate"):
        build_categories(["pharmacy"], {"pharmacy": {"amenity": ["pharmacy"]}})


def test_tag_filter_merges_keys():
    f = overpass_tag_filter(DEFAULT_CATEGORIES)
    assert f["amenity"] == ["clinic", "fire_station", "hospital", "police", "school"]
    assert f["healthcare"] == ["clinic", "hospital"]


def test_category_ignores_non_string_values():
    assert not FacilityCategory("x", {"amenity": ("hospital",)}).matches({"amenity": float("nan")})


def test_no_features_gives_empty_frame():
    import geopandas as gpd

    fac, dropped = classify_facilities(
        gpd.GeoDataFrame(geometry=[], crs="EPSG:4326"),
        DEFAULT_CATEGORIES,
        study_metric(),
        study_metric_crs(),
    )
    assert len(fac) == 0 and dropped == 0 and "category" in fac.columns


# ---------------- polygons ---------------------------------------------------------------
def test_buffer_is_computed_in_metres():
    poly = shape(square_geojson(3000))
    assert buffered_polygon(poly, 0) is poly
    area = osm.to_metric(buffered_polygon(poly, 500)).area / 1e6
    assert area == pytest.approx(9 + 6 + 3.14159 * 0.25, rel=2e-3)  # square + sides + corners
    with pytest.raises(ValueError):
        buffered_polygon(poly, -1)


@pytest.mark.parametrize(
    "geometry",
    [
        {
            "type": "Polygon",
            "coordinates": [[[90.2, 23.8], [90.3, 23.9], [90.3, 23.8], [90.2, 23.9], [90.2, 23.8]]],
        },
        {"type": "Point", "coordinates": [90.26, 23.85]},
        {
            "type": "Polygon",
            "coordinates": [[[23.8, 90.2], [23.8, 90.3], [23.9, 90.3], [23.9, 90.2], [23.8, 90.2]]],
        },
        {"nonsense": 1},
    ],
    ids=["self-intersecting", "point", "swapped-lat-lon", "garbage"],
)
def test_invalid_polygons_are_rejected_before_any_fetch(tmp_path, geometry):
    fetcher = FakeFetcher()
    with pytest.raises(InvalidStudyAreaError):
        run(tmp_path, fetcher, geojson=geometry)
    assert fetcher.calls == []
    assert not (tmp_path / "raw").exists()


def test_bad_candidate_id(tmp_path):
    with pytest.raises(ValueError, match="candidate_id"):
        acquire_osm(
            square_geojson(3000),
            candidate_id="Bad Id",
            output_root=tmp_path,
            manifest_dir=tmp_path,
            fetcher=FakeFetcher(),
        )


def test_out_of_range_area_is_flagged_not_hidden(tmp_path):
    r = run(tmp_path, geojson=square_geojson(1000))  # 1 km2
    assert r.summary["within_target_range"] is False
    assert any("outside" in w for w in r.warnings)


# ---------------- missing / incomplete data -----------------------------------------------
def test_empty_graph_raises_no_data_and_writes_nothing(tmp_path):
    G = make_graph({}, [])
    with pytest.raises(NoDataError):
        run(tmp_path, FakeFetcher(graph=G))
    assert not (tmp_path / "raw").exists() and not (tmp_path / "manifests").exists()


def test_no_facilities_still_succeeds_with_warning(tmp_path):
    import geopandas as gpd

    r = run(tmp_path, FakeFetcher(features=gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")))
    assert r.summary["facilities_total"] == 0 and r.summary["facilities_hospital"] == 0
    assert any("no facilities" in w for w in r.warnings)
    assert json.loads(r.files["facilities"].read_text(encoding="utf-8"))["features"] == []


def test_fetch_failure_leaves_no_partial_outputs(tmp_path):
    with pytest.raises(OverpassUnavailableError):
        run(tmp_path, FakeFetcher(fail=OverpassUnavailableError("service down")))
    assert not (tmp_path / "raw").exists() and not (tmp_path / "manifests").exists()


def test_existing_run_dir_is_not_overwritten(tmp_path):
    run(tmp_path)
    with pytest.raises(AcquisitionError, match="already exists"):
        run(tmp_path)


# ---------------- end-to-end outputs --------------------------------------------------------
def test_summary_values_match_analytic_toy_network(tmp_path):
    s = run(tmp_path).summary
    assert s["study_area_km2"] == pytest.approx(9.0, rel=1e-6) and s["within_target_range"] is True
    assert s["total_road_length_km"] == pytest.approx(19.8, rel=1e-6)
    assert s["intersections"] == 12
    assert s["connected_components"] == 2 and s["largest_component_share"] == pytest.approx(16 / 18)
    assert s["pct_edges_with_maxspeed"] == pytest.approx(100 * 6 / 26)
    assert s["pct_length_with_maxspeed"] == pytest.approx(100 * 4.8 / 19.8)
    assert s["buffered_total_road_length_km"] == pytest.approx(21.3, rel=1e-6)
    assert s["buffered_connected_components"] == 2
    assert s["acquisition_area_km2"] > s["study_area_km2"]
    assert (
        s["facilities_hospital"],
        s["facilities_school"],
        s["facilities_fire_station"],
        s["facilities_police"],
    ) == (2, 1, 1, 1)
    assert s["facilities_clinic"] == 0 and s["facilities_clinic_incl_buffer"] == 1
    assert s["data_origin"] == "synthetic"


def test_files_written_and_readable(tmp_path):
    r = run(tmp_path)
    assert set(p.name for p in r.files.values()) == {
        "study_area.geojson",
        "road_network.graphml",
        "intersections.geojson",
        "facilities.geojson",
        "screening_summary.csv",
    }
    # GraphML stores custom node attributes as text; pass node_dtypes to get integers back.
    G = ox.load_graphml(r.files["road_network"], node_dtypes={"in_study_area": int})
    assert isinstance(G, nx.MultiDiGraph) and G.number_of_nodes() == 19
    assert sum(d["in_study_area"] for _, d in G.nodes(data=True)) == 18  # all but the outside spur

    fac = json.loads(r.files["facilities"].read_bytes().decode("utf-8"))
    names = {f["properties"]["name"] for f in fac["features"]}
    assert BANGLA_NAME in names  # UTF-8 preserved, not escaped away or mangled
    assert all(
        "beds" in f["properties"] for f in fac["features"]
    )  # absent tags are null, not missing
    assert {f["properties"]["category"] for f in fac["features"]} == {
        "hospital",
        "clinic",
        "school",
        "fire_station",
        "police",
    }

    inter = json.loads(r.files["intersections"].read_text(encoding="utf-8"))
    assert all(f["properties"]["street_count"] >= 3 for f in inter["features"])
    assert len(inter["features"]) == 12  # spur node (1 street) excluded; (1200,400) has 4

    rows = list(
        csv.DictReader(r.files["screening_summary"].read_text(encoding="utf-8").splitlines())
    )
    assert (
        len(rows) == 1
        and rows[0]["candidate_id"] == "toy_area"
        and rows[0]["intersections"] == "12"
    )


def test_files_are_lf_and_deterministic_across_runs(tmp_path):
    a = run(tmp_path / "a")
    b = run(tmp_path / "b")
    for role in ("facilities", "intersections", "study_area", "road_network"):
        assert a.files[role].read_bytes() == b.files[role].read_bytes(), role
    assert b"\r\n" not in a.files["facilities"].read_bytes()


# ---------------- manifest ------------------------------------------------------------------
def test_manifest_contents_and_hashes(tmp_path):
    r = run(tmp_path)
    m = json.loads(r.manifest_path.read_text(encoding="utf-8"))
    assert r.manifest_path.name == "osm_toy_area_20260101T000000Z.json"
    assert (
        m["source"]["licence"].startswith("Open Database Licence")
        and "OpenStreetMap" in m["source"]["attribution"]
    )
    assert m["data_origin"] == "synthetic" and "SYNTHETIC" in m["synthetic_warning"]
    for key in ("started_utc", "finished_utc"):
        datetime.strptime(m["retrieval"][key], "%Y-%m-%dT%H:%M:%SZ")
    q = m["query"]
    assert q["network_type"] == "drive" and q["buffer_m"] == 500
    assert q["facility_tag_filter"]["amenity"] and "hospital" in q["facility_categories"]
    assert m["simplification"] == {
        "simplify": True,
        "retain_all": True,
        "truncate_by_edge": False,
        "intersection_consolidation": None,
        "note": m["simplification"]["note"],
    }
    sp = m["study_polygon"]
    assert (
        sp["crs"] == "EPSG:4326"
        and sp["metric_crs"] == "EPSG:32646"
        and sp["geojson"]["type"] == "Polygon"
    )
    assert sp["area_km2"] == pytest.approx(9.0, rel=1e-6)
    assert m["acquisition_polygon"]["buffer_m"] == 500
    assert m["versions"]["osmnx"] == ox.__version__ and m["versions"]["networkx"] == nx.__version__
    assert len(m["limitations"]) >= 5 and any("MAPPED" in x for x in m["limitations"])
    roles = {f["role"] for f in m["files"]}
    assert roles == {
        "study_area",
        "road_network",
        "intersections",
        "facilities",
        "screening_summary",
    }
    for f in m["files"]:
        # recompute the hash from the file actually on disk
        actual = hashlib.sha256(Path(r.files[f["role"]]).read_bytes()).hexdigest()
        assert f["sha256"] == actual and f["bytes"] == r.files[f["role"]].stat().st_size


def test_real_origin_manifest_carries_validated_provenance(tmp_path):
    # FakeRealFetcher only exercises the REAL provenance branch; its data lives in tmp_path.
    m = json.loads(run(tmp_path, FakeRealFetcher()).manifest_path.read_text(encoding="utf-8"))
    assert m["data_origin"] == "real_observation" and m["synthetic_warning"] is None
    prov = next(f["provenance"] for f in m["files"] if f["role"] == "road_network")
    assert prov["origin"] == "real_observation" and prov["licence"].startswith("Open Database")
    assert prov["retrieved_at"].endswith("Z") or "+00:00" in prov["retrieved_at"]
    derived = next(f["provenance"] for f in m["files"] if f["role"] == "screening_summary")
    assert derived["origin"] == "derived" and len(derived["inputs"]) == 2


def test_boundary_info_and_warnings_flow_into_manifest(tmp_path):
    info = {
        "type": "nominatim",
        "geocoder_osm_id": 123,
        "warnings": ["area differs from published"],
    }
    r = run(tmp_path, boundary_info=info)
    m = json.loads(r.manifest_path.read_text(encoding="utf-8"))
    assert m["candidate"]["boundary"]["geocoder_osm_id"] == 123
    assert "area differs from published" in m["warnings"]


# ---------------- synthetic-data guard ------------------------------------------------------
def test_synthetic_data_cannot_enter_repo_data_dir(tmp_path):
    target = REPO_DATA_DIR / "raw" / "osm"
    with pytest.raises(SyntheticDataGuardError):
        acquire_osm(
            square_geojson(3000),
            candidate_id="guard_test",
            output_root=target,
            manifest_dir=tmp_path,
            fetcher=FakeFetcher(),
        )
    with pytest.raises(SyntheticDataGuardError):
        acquire_osm(
            square_geojson(3000),
            candidate_id="guard_test",
            output_root=tmp_path,
            manifest_dir=REPO_DATA_DIR / "manifests",
            fetcher=FakeFetcher(),
        )
    assert not (target / "guard_test").exists()


# ---------------- fetcher: retries, errors, settings -----------------------------------------
def make_fetcher(**kw):
    sleeps: list[float] = []
    kw.setdefault("cache_folder", Path("unused"))
    f = OsmnxFetcher(retry_delay_s=1.0, sleep=sleeps.append, **kw)
    return f, sleeps


def test_transient_errors_are_retried_with_backoff_then_succeed():
    f, sleeps = make_fetcher()
    calls = iter(
        [requests.exceptions.ConnectionError("reset"), requests.exceptions.Timeout("slow"), "OK"]
    )

    def fn():
        v = next(calls)
        if isinstance(v, Exception):
            raise v
        return v

    assert f._call("test", fn) == "OK"
    assert sleeps == [1.0, 2.0]
    assert [a["outcome"] for a in f.attempt_log] == ["failed", "failed", "ok"]


def test_exhausted_retries_give_actionable_error():
    f, _ = make_fetcher(overpass_url="https://overpass.example.test/api")

    def fn():
        raise requests.exceptions.ConnectionError("no route")

    with pytest.raises(OverpassUnavailableError) as e:
        f._call("drivable network", fn)
    msg = str(e.value)
    assert (
        "overpass.example.test" in msg
        and "3 attempt" in msg
        and "OVERPASS_URL" in msg
        and "Nothing was written" in msg
    )


def test_http_429_is_transient_but_400_is_not():
    f, sleeps = make_fetcher()
    n = {"c": 0}

    def busy():
        n["c"] += 1
        if n["c"] < 2:
            raise ox._errors.ResponseStatusCodeError("Server returned HTTP status code 429")
        return "ok"

    assert f._call("t", busy) == "ok" and len(sleeps) == 1

    def bad():
        raise ox._errors.ResponseStatusCodeError("Server returned HTTP status code 400")

    f2, sleeps2 = make_fetcher()
    with pytest.raises(OverpassUnavailableError, match="1 attempt"):
        f2._call("t", bad)
    assert sleeps2 == []


def test_insufficient_response_becomes_no_data_error_and_unknown_errors_are_wrapped():
    f, _ = make_fetcher()

    def none():
        raise ox._errors.InsufficientResponseError("no elements")

    with pytest.raises(NoDataError):
        f._call("t", none)

    def boom():
        raise RuntimeError("weird")

    with pytest.raises(AcquisitionError, match="unexpected RuntimeError"):
        f._call("t", boom)


def test_configured_sets_polite_settings_and_restores_globals(tmp_path):
    before = {
        n: getattr(ox.settings, n)
        for n in (
            "overpass_url",
            "requests_timeout",
            "use_cache",
            "cache_folder",
            "useful_tags_way",
            "http_user_agent",
            "overpass_settings",
        )
    }
    f = OsmnxFetcher(
        overpass_url="https://overpass.example.test/api",
        contact="me@example.test",
        cache_folder=tmp_path / "c",
        use_cache=False,
        timeout_s=77,
        snapshot_date="2026-01-01T00:00:00Z",
    )
    with f.configured():
        assert ox.settings.overpass_url == "https://overpass.example.test/api"
        assert ox.settings.overpass_rate_limit is True  # respects Overpass slot availability
        assert ox.settings.requests_timeout == 77 and ox.settings.use_cache is False
        assert "me@example.test" in ox.settings.http_user_agent
        assert {"surface", "maxspeed", "bridge", "tunnel"} <= set(ox.settings.useful_tags_way)
        assert '[date:"2026-01-01T00:00:00Z"]' in ox.settings.overpass_settings
    assert {n: getattr(ox.settings, n) for n in before} == before


def test_default_fetcher_reads_settings_from_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("OSM_CONTACT", "contact@example.test")
    monkeypatch.setenv("OVERPASS_URL", "https://overpass.example.test/api")
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        f = osm._default_fetcher()
        assert (
            f.overpass_url == "https://overpass.example.test/api"
            and "contact@example.test" in f.user_agent
        )
    finally:
        get_settings.cache_clear()


def test_cli_reports_errors_without_traceback(tmp_path, capsys):
    bad = tmp_path / "bad.geojson"
    bad.write_text(json.dumps({"type": "Point", "coordinates": [90, 23]}), encoding="utf-8")
    code = osm.main(
        [
            "--polygon",
            str(bad),
            "--candidate-id",
            "x",
            "--output-root",
            str(tmp_path / "o"),
            "--manifest-dir",
            str(tmp_path / "m"),
        ]
    )
    assert code == 1 and "ERROR" in capsys.readouterr().err


def test_geocoding_failure_names_nominatim_not_overpass(monkeypatch):
    f, _ = make_fetcher(max_attempts=1)

    def down(*a, **k):
        raise requests.exceptions.ConnectionError("no dns")

    monkeypatch.setattr(ox, "geocode_to_gdf", down)
    with pytest.raises(OverpassUnavailableError, match="nominatim"):
        f.fetch_boundary({"type": "nominatim", "query": "x"})
