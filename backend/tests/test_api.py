from tests.conftest import square_geojson


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert set(body) == {"status", "service", "version", "time_utc"}  # no settings/credentials


def test_evidence_classes_lists_all_four(client):
    r = client.get("/api/evidence-classes")
    assert set(r.json()) == {
        "observed_flood",
        "environmental_susceptibility",
        "simulated_disruption",
        "context",
    }


def test_validate_study_area_in_range(client):
    r = client.post("/api/study-area/validate", json={"geometry": square_geojson(3000)})
    assert r.status_code == 200
    body = r.json()
    assert body["is_valid"] and body["within_target_range"]
    assert abs(body["area_km2"] - 9.0) < 1e-6
    assert body["target_range_km2"] == [5.0, 15.0]


def test_validate_study_area_too_small(client):
    r = client.post("/api/study-area/validate", json={"geometry": square_geojson(1000)})
    body = r.json()
    assert body["is_valid"] and not body["within_target_range"]


def test_validate_study_area_bad_geometry_reports_errors(client):
    r = client.post(
        "/api/study-area/validate", json={"geometry": {"type": "Point", "coordinates": [0, 0]}}
    )
    assert r.status_code == 200
    assert not r.json()["is_valid"] and r.json()["errors"]


def test_stack_imports_for_environment_check():
    import geopandas  # noqa: F401, E401
