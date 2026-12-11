from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audit_independent_validation_evidence import (  # noqa: E402
    BHAYLI_EVENT,
    SAVAR_CATALOGUE,
    SAVAR_EVENT,
    SAVAR_PAIRS,
    build_audit,
    read_json,
    validate_bhayli_evidence,
    validate_project_source_register,
    validate_savar_evidence,
    validate_source_registry,
)


def test_savar_catalogue_is_metadata_only_and_has_no_event_date_scene():
    result = validate_savar_evidence(
        read_json(SAVAR_EVENT),
        read_json(SAVAR_CATALOGUE),
        read_json(SAVAR_PAIRS),
    )
    assert result["sentinel1_scene_count_intersecting_landmark"] == 11
    assert result["sentinel1_event_date_acquisition_count"] == 0
    assert result["same_geometry_pre_post_pair_candidates"] == 2
    assert result["satellite_imagery_downloaded"] is False
    assert result["satellite_classification_available"] is False
    assert result["observed_flood_polygon_available"] is False
    assert result["water_depth_mm"] is None
    assert result["road_reference"] == "N5"
    assert result["road_reference_offset_m"] == pytest.approx(57.17)


def test_savar_catalogue_count_mismatch_fails_closed():
    pairs = read_json(SAVAR_PAIRS)
    pairs["total_unique_scene_count"] += 1
    with pytest.raises(ValueError, match="scene count disagrees"):
        validate_savar_evidence(
            read_json(SAVAR_EVENT), read_json(SAVAR_CATALOGUE), pairs
        )


def test_bhayli_report_publication_date_is_not_an_event_date():
    result = validate_bhayli_evidence(read_json(BHAYLI_EVENT))
    assert result["report_published_date"] == "2019-07-01"
    assert result["event_date"] is None
    assert result["event_date_precision"].startswith("not reported")
    assert result["representative_location_anchors"] == 2
    assert result["confirmed_flooded_road_candidates"] == 0


def test_bhayli_publication_date_regression_is_rejected():
    data = read_json(BHAYLI_EVENT)
    for feature in data["features"]:
        properties = feature.get("properties", {})
        if properties.get("feature_role") == "area_report_anchor":
            properties["event_date"] = "2019-07-01"
    with pytest.raises(ValueError, match="must not be represented as an event date"):
        validate_bhayli_evidence(data)


def test_bhayli_road_candidate_cannot_be_promoted_to_flooded():
    data = read_json(BHAYLI_EVENT)
    for feature in data["features"]:
        properties = feature.get("properties", {})
        if properties.get("feature_role") == "nearby_road_candidate":
            properties["not_confirmed_flooded"] = False
            break
    with pytest.raises(ValueError, match="must remain explicitly unconfirmed"):
        validate_bhayli_evidence(data)


def test_source_registry_requires_unique_ids_and_traceable_https_sources():
    registry = {
        "sources": [
            {
                "source_id": "one", "name": "Source", "url": "https://example.org",
                "status": "catalogue_verified_not_downloaded",
                "independent_of_current_model": True, "validation_use": "Cross-check",
            },
            {
                "source_id": "one", "name": "Duplicate", "url": "http://example.org",
                "status": "unknown", "independent_of_current_model": "yes",
            },
        ]
    }
    errors = validate_source_registry(registry)
    assert any("unique" in error for error in errors)
    assert any("HTTPS" in error for error in errors)
    assert any("boolean" in error for error in errors)


def test_generated_audit_map_contains_only_point_proxies_not_candidate_roads():
    report, _rows, extras = build_audit()
    geojson = extras["geojson"]
    assert report["audit_status"].startswith("limited_independent_evidence")
    assert len(geojson["features"]) == 4
    assert all(feature["geometry"]["type"] == "Point" for feature in geojson["features"])
    assert sum(
        feature["properties"]["feature_role"] == "nearest_mapped_road_reference"
        for feature in geojson["features"]
    ) == 1
    assert {feature["properties"]["study_id"] for feature in geojson["features"]} == {
        "savar", "bhayli"
    }
    assert all(
        "event GPS" in feature["properties"]["interpretation"]
        for feature in geojson["features"]
    )
    assert report["validation_checks"]["study_areas_kept_separate"] is True


def test_bhayli_sentinel_catalogue_is_context_only_and_has_no_local_event_date():
    catalogue = {
        "status": "catalogue_inventory_only_no_imagery_downloaded_or_classified",
        "report_contexts": {
            "tp3_tp4_early_monsoon": {"event_date": None},
            "vadodara_regional_rainfall": {"local_TP3_TP4_event_date": None},
        },
        "search_windows": {
            "early_monsoon_tp3_tp4_report_context": {
                "feature_count": 2,
                "records": [
                    {"start_time_utc": "2019-07-02T01:02:08Z"},
                    {"start_time_utc": "2019-07-14T01:02:08Z"},
                ],
            },
            "vadodara_31_july_regional_rain_context": {
                "feature_count": 3,
                "records": [
                    {"start_time_utc": "2019-07-26T01:02:09Z"},
                    {"start_time_utc": "2019-08-31T01:02:11Z"},
                    {"start_time_utc": "2019-09-12T01:02:12Z"},
                ],
            },
        },
        "total_unique_scene_count": 5,
        "acquisition_count_on_2019_07_31_local_date": 0,
        "geometry_groups": [{}],
    }
    result = validate_bhayli_evidence(read_json(BHAYLI_EVENT), catalogue)
    assert result["sentinel1_scene_count_intersecting_project_boundary"] == 5
    assert result["sentinel1_early_monsoon_report_window_scene_count"] == 2
    assert result["sentinel1_regional_rain_window_scene_count"] == 3
    assert result["sentinel1_regional_rain_date_acquisition_count"] == 0
    assert result["sentinel1_after_regional_rain_date_scene_count"] == 2
    assert result["sentinel1_first_after_regional_rain_date_days"] == 31
    assert result["satellite_classification_available"] is False


def test_bhayli_catalogue_rejects_regional_date_as_local_event():
    catalogue = {
        "status": "catalogue_inventory_only_no_imagery_downloaded_or_classified",
        "report_contexts": {
            "tp3_tp4_early_monsoon": {"event_date": None},
            "vadodara_regional_rainfall": {"local_TP3_TP4_event_date": "2019-07-31"},
        },
        "search_windows": {},
        "total_unique_scene_count": 0,
        "acquisition_count_on_2019_07_31_local_date": 0,
        "geometry_groups": [],
    }
    with pytest.raises(ValueError, match="Regional rainfall date cannot be promoted"):
        validate_bhayli_evidence(read_json(BHAYLI_EVENT), catalogue)



def test_project_source_registry_validates_required_independent_sources():
    registry = read_json(
        Path(__file__).resolve().parents[2]
        / "data/validation/independent_validation_sources.json"
    )
    assert validate_project_source_register(registry) == []


def test_project_source_registry_rejects_missing_required_source():
    registry = {
        "sources": [
            {
                "source_id": "dghs_facility_registry_bangladesh",
                "name": "DGHS",
                "url": "https://example.org/dghs",
                "status": "excel_export_verified",
                "independent_of_current_model": True,
                "validation_use": "Facility identity cross-check",
            }
        ]
    }
    errors = validate_project_source_register(registry)
    assert any(
        "missing required independent source: census_india_vadodara_2011" in error
        for error in errors
    )



def test_dghs_savar_aggregate_snapshot_is_complete_and_scoped():
    path = (
        Path(__file__).resolve().parents[2]
        / "data/validation/dghs_savar_facility_type_counts_20261211.csv"
    )
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 13
    assert {row["upazila"] for row in rows} == {"Savar"}
    assert {row["district"] for row in rows} == {"Dhaka"}
    assert sum(int(row["registry_count"]) for row in rows) == 259
    assert all(int(row["registry_count"]) >= 0 for row in rows)
