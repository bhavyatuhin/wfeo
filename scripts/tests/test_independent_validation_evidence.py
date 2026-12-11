from __future__ import annotations

import copy
import json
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
    assert len(geojson["features"]) == 3
    assert all(feature["geometry"]["type"] == "Point" for feature in geojson["features"])
    assert {feature["properties"]["study_id"] for feature in geojson["features"]} == {
        "savar", "bhayli"
    }
    assert all(
        "not event GPS" in feature["properties"]["interpretation"]
        for feature in geojson["features"]
    )
    assert report["validation_checks"]["study_areas_kept_separate"] is True
