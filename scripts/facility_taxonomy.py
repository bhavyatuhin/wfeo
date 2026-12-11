"""Shared OSM healthcare tag taxonomy for study-area accessibility analyses."""

from __future__ import annotations

from typing import Any

SERVICE_GROUPS = {
    "hospital_and_clinic": frozenset(
        {"hospital", "clinic", "primary_care_centre", "doctor"}
    ),
    "dental_and_rehabilitation": frozenset({"dentist", "physiotherapist"}),
    "pharmacy": frozenset({"pharmacy"}),
    "diagnostic_and_ancillary": frozenset({"laboratory", "blood_bank"}),
}

_HEALTHCARE_TAGS = {
    "hospital": "hospital",
    "clinic": "clinic",
    "community_clinic": "clinic",
    "pharmacy": "pharmacy",
    "dentist": "dentist",
    "doctor": "doctor",
    "doctors": "doctor",
    "centre": "primary_care_centre",
    "center": "primary_care_centre",
    "health_centre": "primary_care_centre",
    "health_center": "primary_care_centre",
    "health_post": "primary_care_centre",
    "primary_care": "primary_care_centre",
    "physiotherapist": "physiotherapist",
    "laboratory": "laboratory",
    "lab": "laboratory",
    "blood_bank": "blood_bank",
}

_AMENITY_TAGS = {
    "hospital": "hospital",
    "clinic": "clinic",
    "pharmacy": "pharmacy",
    "dentist": "dentist",
    "doctors": "doctor",
}


def _normalize_tag(value: Any) -> str:
    if value is None:
        return ""
    try:
        if value != value:
            return ""
    except (TypeError, ValueError):
        pass
    normalized = str(value).strip().lower()
    return "" if normalized in {"", "nan", "none", "<na>"} else normalized


def classify_osm_healthcare_tags(
    amenity: Any = None,
    healthcare: Any = None,
    emergency: Any = None,
) -> str:
    """Classify a feature using specific healthcare tags before broad amenity tags."""
    healthcare_tag = _normalize_tag(healthcare)
    amenity_tag = _normalize_tag(amenity)
    emergency_tag = _normalize_tag(emergency)

    if healthcare_tag in _HEALTHCARE_TAGS:
        return _HEALTHCARE_TAGS[healthcare_tag]
    if amenity_tag in _AMENITY_TAGS:
        return _AMENITY_TAGS[amenity_tag]
    if emergency_tag == "yes":
        return "emergency_tagged_unclassified"
    if healthcare_tag or amenity_tag:
        return "other_tagged_healthcare"
    return "unclassified"
