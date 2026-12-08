import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_data_dir
from app.main import app


def _valid_polygon_fc() -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"candidate_id": "test_area"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [73.11, 22.28],
                            [73.14, 22.28],
                            [73.14, 22.31],
                            [73.11, 22.31],
                            [73.11, 22.28],
                        ]
                    ],
                },
            }
        ],
    }


def _setup_minimal_study(tmp_path: Path, study_id: str = "bhayli") -> Path:
    bdir = tmp_path / "boundaries"
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / f"{study_id}_study_area.geojson").write_text(
        json.dumps(_valid_polygon_fc()), encoding="utf-8"
    )
    (bdir / "boundary_metadata.json").write_text(
        json.dumps(
            {
                "studies": [
                    {
                        "id": study_id,
                        "name": "Bhayli, Vadodara, India",
                        "crs": "EPSG:32643",
                        "file": f"{study_id}_study_area.geojson",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    pdir = tmp_path / "processed" / study_id
    pdir.mkdir(parents=True, exist_ok=True)
    return pdir


def test_list_datasets_discovers_savar_and_bhayli(client: TestClient) -> None:
    r = client.get("/api/datasets")
    assert r.status_code == 200
    body = r.json()
    by_id = {d["study_id"]: d for d in body["datasets"]}

    assert set(by_id) == {"savar", "bhayli"}

    savar = by_id["savar"]
    assert savar["name"] == "Savar, Bangladesh"
    assert savar["country"] == "Bangladesh"
    assert savar["metric_crs"] == "EPSG:32646"
    assert savar["study_area_km2"] == pytest.approx(14.0, abs=0.05)
    assert savar["integrity"] == "partial"
    assert savar["domain_availability"]["boundary"] is True
    assert savar["domain_availability"]["terrain"] is False
    assert savar["domain_integrity"]["terrain"] == "missing"
    assert savar["domain_availability"]["hydrology"] is True
    assert savar["domain_availability"]["transport_network"] is False
    assert savar["domain_availability"]["network_resilience"] is False
    assert savar["domain_availability"]["healthcare_accessibility"] is False
    assert savar["domain_integrity"]["hydrology"] == "ok"
    assert savar["domain_integrity"]["transport_network"] == "missing"
    assert set(savar["available_layers"]) == {
        "study-area",
        "roads",
        "waterways",
        "waterbodies",
        "flow-sensitive-10ha",
        "flow-stable-10ha",
        "flow-sensitive-100ha",
        "flow-stable-100ha",
        "roads-flow-sensitive-10ha",
        "roads-flow-stable-10ha",
    }
    assert "roads" in savar["available_layers"]
    assert "roads" not in savar["unavailable_layers"]
    assert "facilities" in savar["unavailable_layers"]

    bhayli = by_id["bhayli"]
    assert bhayli["name"] == "Bhayli, Vadodara, India"
    assert bhayli["country"] == "India"
    assert bhayli["metric_crs"] == "EPSG:32643"
    assert bhayli["study_area_km2"] == pytest.approx(14.0, abs=0.05)
    assert bhayli["integrity"] == "partial"
    assert bhayli["domain_availability"]["boundary"] is True
    assert bhayli["domain_availability"]["transport_network"] is True
    assert bhayli["domain_availability"]["essential_facilities"] is True
    assert bhayli["layer_integrity"]["waterways"] == "empty"
    assert bhayli["layer_feature_counts"]["waterways"] == 0
    assert set(bhayli["available_layers"]) == {
        "study-area",
        "roads",
        "intersections",
        "facilities",
        "waterways",
        "waterbodies",
        "flow-sensitive-10ha",
        "flow-stable-10ha",
        "flow-sensitive-100ha",
        "flow-stable-100ha",
        "roads-flow-sensitive-10ha",
        "roads-flow-stable-10ha",
    }


def test_savar_summary_reports_only_processed_domains(client: TestClient) -> None:
    r = client.get("/api/datasets/savar/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["study_id"] == "savar"
    assert body["country"] == "Bangladesh"
    assert body["data_origin"] == "derived"

    counts = body["counts"]["study_area"]
    assert counts["road_segments"] is None
    assert counts["total_road_length_km"] is None
    assert counts["intersections"] is None
    assert counts["facilities_total"] is None
    assert counts["connected_components"] is None
    assert counts["waterways_count"] == 7
    assert counts["waterbodies_count"] == 84
    assert "observed flood extent" in body["evidence"]["flood"].lower()


def test_bhayli_summary_reports_real_processed_counts(client: TestClient) -> None:
    r = client.get("/api/datasets/bhayli/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["study_id"] == "bhayli"
    assert body["country"] == "India"
    assert body["coverage"]["metric_crs"] == "EPSG:32643"

    counts = body["counts"]["study_area"]
    assert counts["road_segments"] == 6148
    assert counts["total_road_length_km"] == pytest.approx(200.691, abs=0.01)
    assert counts["intersections"] == 5333
    assert counts["facilities_total"] == 12
    assert counts["connected_components"] == 16
    assert counts["largest_component_share"] == pytest.approx(0.99098, abs=0.001)
    assert counts["waterways_count"] == 0
    assert counts["waterbodies_count"] == 2
    assert len(body["limitations"]) > 0


@pytest.mark.parametrize(
    ("study_id", "layer_id", "min_features"),
    [
        ("savar", "study-area", 1),
        ("savar", "roads", 13993),
        ("savar", "waterways", 7),
        ("savar", "waterbodies", 84),
        ("savar", "flow-sensitive-10ha", 1),
        ("savar", "flow-stable-10ha", 1),
        ("savar", "flow-sensitive-100ha", 1),
        ("savar", "flow-stable-100ha", 1),
        ("savar", "roads-flow-sensitive-10ha", 591),
        ("savar", "roads-flow-stable-10ha", 3),
        ("bhayli", "study-area", 1),
        ("bhayli", "roads", 23302),
        ("bhayli", "intersections", 5333),
        ("bhayli", "facilities", 12),
        ("bhayli", "waterways", 0),
        ("bhayli", "waterbodies", 2),
        ("bhayli", "flow-sensitive-10ha", 1),
        ("bhayli", "flow-stable-10ha", 1),
        ("bhayli", "flow-sensitive-100ha", 1),
        ("bhayli", "flow-stable-100ha", 0),
        ("bhayli", "roads-flow-sensitive-10ha", 693),
        ("bhayli", "roads-flow-stable-10ha", 45),
    ],
)
def test_available_layers_return_geojson_feature_collections(
    client: TestClient, study_id: str, layer_id: str, min_features: int
) -> None:
    r = client.get(f"/api/datasets/{study_id}/layers/{layer_id}")
    assert r.status_code == 200
    fc = r.json()
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == min_features


def test_missing_study_or_unavailable_layer_returns_404(client: TestClient) -> None:
    assert client.get("/api/datasets/savar/layers/roads").status_code == 200
    assert client.get("/api/datasets/savar/layers/facilities").status_code == 404
    assert client.get("/api/datasets/bhayli/layers/nonexistent").status_code == 404
    assert client.get("/api/datasets/unknown_city/summary").status_code == 404
    assert client.get("/api/datasets/bhayli/summary?run_id=invalid").status_code == 404


def test_missing_metadata_returns_empty_catalog_not_error(tmp_path: Path) -> None:
    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    try:
        with TestClient(app) as c:
            r = c.get("/api/datasets")
            assert r.status_code == 200
            body = r.json()
            assert body["datasets"] == []
            assert body["hint"] is not None
            assert str(tmp_path) not in body["hint"]
    finally:
        app.dependency_overrides.clear()


def test_valid_empty_geojson_is_available_and_marked_empty(tmp_path: Path) -> None:
    pdir = _setup_minimal_study(tmp_path, "bhayli")
    hydro = pdir / "hydrology"
    hydro.mkdir()
    empty_fc = {"type": "FeatureCollection", "features": []}
    (hydro / "waterways.geojson").write_text(json.dumps(empty_fc), encoding="utf-8")
    (hydro / "waterbodies.geojson").write_text(json.dumps(empty_fc), encoding="utf-8")
    (hydro / "hydrology_summary.json").write_text(
        json.dumps({"clipped_waterway_feature_count": 0}), encoding="utf-8"
    )

    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    try:
        with TestClient(app) as c:
            ds = c.get("/api/datasets").json()["datasets"][0]
            assert ds["domain_availability"]["hydrology"] is True
            assert ds["domain_integrity"]["hydrology"] == "empty"
            assert ds["layer_integrity"]["waterways"] == "empty"
            assert ds["layer_feature_counts"]["waterways"] == 0
            assert "waterways" in ds["available_layers"]

            layer_resp = c.get("/api/datasets/bhayli/layers/waterways")
            assert layer_resp.status_code == 200
            assert layer_resp.json()["features"] == []
    finally:
        app.dependency_overrides.clear()


def test_malformed_json_records_integrity_error_without_hiding_failure(tmp_path: Path) -> None:
    pdir = _setup_minimal_study(tmp_path, "bhayli")
    hydro = pdir / "hydrology"
    hydro.mkdir()
    empty_fc = {"type": "FeatureCollection", "features": []}
    (hydro / "waterways.geojson").write_text(json.dumps(empty_fc), encoding="utf-8")
    (hydro / "waterbodies.geojson").write_text(json.dumps(empty_fc), encoding="utf-8")
    (hydro / "hydrology_summary.json").write_text("{broken json", encoding="utf-8")

    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    try:
        with TestClient(app) as c:
            ds = c.get("/api/datasets").json()["datasets"][0]
            assert ds["integrity"] == "malformed"
            assert ds["domain_availability"]["hydrology"] is False
            assert ds["domain_integrity"]["hydrology"] == "malformed"
            assert any("hydrology_summary.json" in err for err in ds["integrity_errors"])

            summary = c.get("/api/datasets/bhayli/summary").json()
            assert summary["integrity"]["status"] == "malformed"
            assert summary["verification"]["status"] == "error"
            assert any("hydrology_summary.json" in w for w in summary["warnings"])
    finally:
        app.dependency_overrides.clear()


def test_non_feature_collection_geojson_returns_422(tmp_path: Path) -> None:
    pdir = _setup_minimal_study(tmp_path, "bhayli")
    fac = pdir / "essential_facilities"
    fac.mkdir()
    (fac / "bhayli_healthcare_facilities.geojson").write_text(
        json.dumps({"type": "Point", "coordinates": [73.12, 22.29]}), encoding="utf-8"
    )

    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    try:
        with TestClient(app) as c:
            ds = c.get("/api/datasets").json()["datasets"][0]
            assert "facilities" not in ds["available_layers"]
            assert "facilities" in ds["malformed_layers"]
            assert ds["layer_integrity"]["facilities"] == "malformed"

            r = c.get("/api/datasets/bhayli/layers/facilities")
            assert r.status_code == 422
            assert str(tmp_path) not in r.text
    finally:
        app.dependency_overrides.clear()


def test_invalid_geojson_feature_structure_returns_422(tmp_path: Path) -> None:
    pdir = _setup_minimal_study(tmp_path, "bhayli")
    net = pdir / "transport_network"
    net.mkdir()
    (net / "bhayli_roads.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [{"type": "Feature", "properties": "not-an-object"}],
            }
        ),
        encoding="utf-8",
    )
    (net / "bhayli_road_nodes.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8"
    )
    (net / "bhayli_road_inventory.json").write_text("{}", encoding="utf-8")

    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    try:
        with TestClient(app) as c:
            ds = c.get("/api/datasets").json()["datasets"][0]
            assert ds["domain_integrity"]["transport_network"] == "malformed"
            assert ds["layer_integrity"]["roads"] == "malformed"

            missing_resp = c.get("/api/datasets/bhayli/layers/facilities")
            malformed_resp = c.get("/api/datasets/bhayli/layers/roads")
            assert missing_resp.status_code == 404
            assert malformed_resp.status_code == 422
            assert str(tmp_path) not in malformed_resp.text
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("csv_content", ["", "   \n", "\xff\xfe\x00"])
def test_empty_or_malformed_csv_fails_domain_validation(tmp_path: Path, csv_content: str) -> None:
    pdir = _setup_minimal_study(tmp_path, "bhayli")
    res = pdir / "network_resilience"
    res.mkdir()
    (res / "bhayli_network_resilience_summary.json").write_text("{}", encoding="utf-8")
    csv_path = res / "bhayli_network_scenario_results.csv"
    if csv_content.startswith("\xff"):
        csv_path.write_bytes(b"\xff\xfe\x00\x00")
    else:
        csv_path.write_text(csv_content, encoding="utf-8")

    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    try:
        with TestClient(app) as c:
            ds = c.get("/api/datasets").json()["datasets"][0]
            assert ds["domain_availability"]["network_resilience"] is False
            assert ds["domain_integrity"]["network_resilience"] == "malformed"
            assert ds["integrity"] == "malformed"
    finally:
        app.dependency_overrides.clear()


def test_unreadable_geotiff_fails_terrain_validation(tmp_path: Path) -> None:
    pdir = _setup_minimal_study(tmp_path, "bhayli")
    terrain = pdir / "terrain"
    terrain.mkdir()
    (terrain / "dem_30m.tif").write_bytes(b"not a valid geotiff")
    (terrain / "slope_degrees.tif").write_bytes(b"")

    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    try:
        with TestClient(app) as c:
            ds = c.get("/api/datasets").json()["datasets"][0]
            assert ds["domain_availability"]["terrain"] is False
            assert ds["domain_integrity"]["terrain"] == "malformed"
            assert ds["integrity"] == "malformed"
            assert any("dem_30m.tif" in err for err in ds["integrity_errors"])
    finally:
        app.dependency_overrides.clear()


def test_metadata_path_traversal_is_rejected(tmp_path: Path) -> None:
    bdir = tmp_path / "boundaries"
    bdir.mkdir(parents=True)
    outside = tmp_path / "secret_outside.geojson"
    outside.write_text(json.dumps(_valid_polygon_fc()), encoding="utf-8")
    (bdir / "bhayli_study_area.geojson").write_text(
        json.dumps(_valid_polygon_fc()), encoding="utf-8"
    )
    (bdir / "boundary_metadata.json").write_text(
        json.dumps(
            {
                "studies": [
                    {
                        "id": "escape_file",
                        "name": "Traversal File",
                        "crs": "EPSG:32646",
                        "file": "../secret_outside.geojson",
                    },
                    {
                        "id": "../escape_id",
                        "name": "Traversal ID",
                        "crs": "EPSG:32646",
                        "file": "bhayli_study_area.geojson",
                    },
                    {
                        "id": "bhayli",
                        "name": "Bhayli, Vadodara, India",
                        "crs": "EPSG:32643",
                        "file": "bhayli_study_area.geojson",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    app.dependency_overrides[get_data_dir] = lambda: tmp_path
    try:
        with TestClient(app) as c:
            r = c.get("/api/datasets")
            assert r.status_code == 200
            body = r.json()
            assert [d["study_id"] for d in body["datasets"]] == ["bhayli"]
            assert len(body["skipped_manifests"]) == 2
            assert str(tmp_path) not in json.dumps(body)
            assert c.get("/api/datasets/escape_file/summary").status_code == 404
    finally:
        app.dependency_overrides.clear()
