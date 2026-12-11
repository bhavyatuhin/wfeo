from __future__ import annotations

import sys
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
        "hospital", "clinic", "primary_care_centre", "doctor",
        "dentist", "physiotherapist", "pharmacy", "laboratory", "blood_bank",
    }
