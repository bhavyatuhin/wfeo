from tests.conftest import square_geojson


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert set(body) == {"status", "service", "version", "time_utc"}  # no settings/credentials
    assert r.headers["cache-control"] == "no-store"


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


def test_network_scenarios_list_separate_case_studies(client):
    response = client.get("/api/network/scenarios")
    assert response.status_code == 200
    scenarios = {item["scenario_id"]: item for item in response.json()["scenarios"]}
    assert scenarios["savar_n5_2023"]["study_id"] == "savar"
    assert scenarios["bhayli_ford"]["study_id"] == "bhayli"
    assert scenarios["savar_n5_2023"]["available"] is True
    assert scenarios["bhayli_ford"]["available"] is True


def test_network_scenario_run_recomputes_savar_routes(client):
    response = client.post("/api/network/scenarios/savar_n5_2023/run")
    assert response.status_code == 200
    result = response.json()
    assert result["facility_count"] == 95
    assert result["directions"]["origin_to_facility"]["facilities_with_longer_routes"] == 30
    geometry = result["route_geometries"]
    assert geometry["type"] == "FeatureCollection"
    assert any(feature["properties"]["route_type"] == "baseline" for feature in geometry["features"])
    assert any(feature["properties"]["route_type"] == "alternative" for feature in geometry["features"])
    assert any(feature["properties"]["route_type"] == "closed-link" for feature in geometry["features"])
    for feature in geometry["features"]:
        for longitude, latitude in feature["geometry"]["coordinates"]:
            assert -180 <= longitude <= 180
            assert -90 <= latitude <= 90


def test_network_scenario_run_recomputes_bhayli_routes_on_buffered_graph(client):
    response = client.post("/api/network/scenarios/bhayli_ford/run")
    assert response.status_code == 200
    result = response.json()
    assert result["facility_count"] >= 12
    assert result["graph"]["nodes_spread_over_1m"] == 0
    assert result["closure"]["physical_segments_removed"] >= 1


def test_unknown_network_scenario_returns_404(client):
    response = client.post("/api/network/scenarios/not-a-scenario/run")
    assert response.status_code == 404
