from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from facility_taxonomy import (  # noqa: E402
    SERVICE_GROUPS,
    classify_osm_healthcare_tags,
)


def test_specific_healthcare_tag_overrides_broad_amenity_tag():
    assert classify_osm_healthcare_tags(
        amenity="hospital", healthcare="physiotherapist", emergency="yes"
    ) == "physiotherapist"
    assert classify_osm_healthcare_tags(
        amenity="pharmacy", healthcare="clinic"
    ) == "clinic"


def test_primary_care_and_ancillary_tags_are_distinguished():
    assert classify_osm_healthcare_tags(healthcare="centre") == "primary_care_centre"
    assert classify_osm_healthcare_tags(healthcare="health_post") == "primary_care_centre"
    assert classify_osm_healthcare_tags(healthcare="laboratory") == "laboratory"
    assert classify_osm_healthcare_tags(healthcare="blood_bank") == "blood_bank"


def test_amenity_fallback_and_emergency_only_tags_remain_explicit():
    assert classify_osm_healthcare_tags(amenity="hospital") == "hospital"
    assert classify_osm_healthcare_tags(amenity="dentist") == "dentist"
    assert classify_osm_healthcare_tags(emergency="yes") == "emergency_tagged_unclassified"
    assert classify_osm_healthcare_tags() == "unclassified"


def test_service_groups_are_disjoint_and_cover_classified_services():
    categories = [category for group in SERVICE_GROUPS.values() for category in group]
    assert len(categories) == len(set(categories))
    assert set(categories) == {
        "hospital",
        "clinic",
        "primary_care_centre",
        "doctor",
        "dentist",
        "physiotherapist",
        "pharmacy",
        "laboratory",
        "blood_bank",
    }


def test_committed_savar_and_bhayli_feature_counts_use_shared_taxonomy():
    root = Path(__file__).resolve().parents[2]
    expected = {
        "savar": {
            "hospital": 18,
            "clinic": 3,
            "pharmacy": 72,
            "laboratory": 1,
            "dentist": 3,
            "emergency_tagged_unclassified": 1,
        },
        "bhayli": {
            "hospital": 64,
            "clinic": 18,
            "primary_care_centre": 4,
            "physiotherapist": 1,
            "dentist": 1,
        },
    }
    for study_id in ("savar", "bhayli"):
        path = (
            root
            / f"data/processed/{study_id}/essential_facilities/"
            f"{study_id}_healthcare_facilities_buffer_2km.geojson"
        )
        features = json.loads(path.read_text(encoding="utf-8"))["features"]
        observed = Counter(
            classify_osm_healthcare_tags(
                amenity=feature["properties"].get("amenity"),
                healthcare=feature["properties"].get("healthcare"),
                emergency=feature["properties"].get("emergency"),
            )
            for feature in features
        )
        assert dict(observed) == expected[study_id]
