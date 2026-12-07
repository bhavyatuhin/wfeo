from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Any

from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parents[1]
CATALOGUE_PATH = ROOT / "data/raw/savar/sentinel1_catalog_2023-10.json"
LANDMARK_PATH = (
    ROOT
    / "data/processed/savar/observed_flood_evidence/"
    / "savar_reported_waterlogging_evidence_2023.geojson"
)
OUTPUT_PATH = (
    ROOT / "data/processed/savar/sentinel1_scene_pair_candidates_2023-10.json"
)
EVENT_DATE_LOCAL = date(2023, 10, 6)
LOCAL_TIMEZONE = ZoneInfo("Asia/Dhaka")


def to_local_time(value: str | None) -> str | None:
    if not value:
        return None
    timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    return timestamp.astimezone(LOCAL_TIMEZONE).isoformat()


def temporal_relation(value: str | None) -> str:
    if not value:
        return "unknown"
    local_date = datetime.fromisoformat(value).date()
    if local_date < EVENT_DATE_LOCAL:
        return "pre_event"
    if local_date == EVENT_DATE_LOCAL:
        return "on_reported_event_date"
    return "post_event"


def load_landmark() -> tuple[Point, dict[str, Any]]:
    data = json.loads(LANDMARK_PATH.read_text(encoding="utf-8"))
    matches = [
        feature
        for feature in data.get("features", [])
        if (feature.get("properties") or {}).get("feature_role")
        == "reported_event_landmark_reference"
    ]
    if len(matches) != 1:
        raise ValueError("Expected exactly one reported Savar N5 landmark proxy.")
    feature = matches[0]
    point = shape(feature["geometry"])
    if point.geom_type != "Point":
        raise ValueError("Reported Savar N5 landmark proxy must be a Point.")
    return point, {
        "source_path": str(LANDMARK_PATH.relative_to(ROOT)),
        "feature_role": "reported_event_landmark_reference",
        "longitude": float(point.x),
        "latitude": float(point.y),
        "interpretation": (
            "Media-landmark proxy, not a surveyed flood point or flood boundary."
        ),
    }


def enrich_records(
    catalogue: dict[str, Any], landmark: Point
) -> list[dict[str, Any]]:
    enriched = []
    for window_name, window in catalogue["search_windows"].items():
        for source_record in window["records"]:
            record = dict(source_record)
            record["catalogue_window"] = window_name
            record["start_time_local"] = to_local_time(record.get("start_time"))
            record["stop_time_local"] = to_local_time(record.get("stop_time"))
            record["temporal_relation_to_reported_event_date"] = temporal_relation(
                record["start_time_local"]
            )
            geometry = record.get("geometry")
            footprint = shape(geometry) if geometry else None
            record["covers_reported_n5_landmark"] = bool(
                footprint and footprint.covers(landmark)
            )
            enriched.append(record)
    return enriched


def build_pair_candidates(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    group_fields = (
        "platform",
        "flight_direction",
        "path_number",
        "frame_number",
        "beam_mode",
        "polarization",
    )
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for record in records:
        if not record.get("covers_reported_n5_landmark"):
            continue
        key = tuple(record.get(field) for field in group_fields)
        groups.setdefault(key, []).append(record)

    pairs = []
    for key, group_records in groups.items():
        dated_records = [
            record for record in group_records if record.get("start_time_local")
        ]
        pre_event = [
            record
            for record in dated_records
            if datetime.fromisoformat(record["start_time_local"]).date()
            < EVENT_DATE_LOCAL
        ]
        post_event = [
            record
            for record in dated_records
            if datetime.fromisoformat(record["start_time_local"]).date()
            > EVENT_DATE_LOCAL
        ]
        if not pre_event or not post_event:
            continue

        nearest_pre = max(
            pre_event,
            key=lambda record: datetime.fromisoformat(record["start_time_local"]),
        )
        nearest_post = min(
            post_event,
            key=lambda record: datetime.fromisoformat(record["start_time_local"]),
        )
        pre_date = datetime.fromisoformat(nearest_pre["start_time_local"]).date()
        post_date = datetime.fromisoformat(nearest_post["start_time_local"]).date()
        pre_id = nearest_pre.get("scene_name") or nearest_pre.get("file_name")
        post_id = nearest_post.get("scene_name") or nearest_post.get("file_name")
        group_label = f"{str(key[1]).lower()}_path{key[2]}_frame{key[3]}"
        pairs.append({
            "pair_id": f"{group_label}_{pre_date:%Y%m%d}_{post_date:%Y%m%d}",
            "acquisition_geometry_group": {
                field: value for field, value in zip(group_fields, key, strict=True)
            },
            "pre_event_scene": pre_id,
            "pre_event_time_local": nearest_pre["start_time_local"],
            "pre_event_days_before_event": (EVENT_DATE_LOCAL - pre_date).days,
            "post_event_scene": post_id,
            "post_event_time_local": nearest_post["start_time_local"],
            "post_event_days_after_event": (post_date - EVENT_DATE_LOCAL).days,
            "repeat_interval_days": (post_date - pre_date).days,
            "both_footprints_cover_reported_n5_landmark": True,
            "selection_status": "candidate_pair_not_yet_classified",
            "caveat": (
                "Same platform/orbit/path/frame/beam/polarisation candidate only. "
                "Verify calibration, incidence angle, tide, rainfall, urban layover/"
                "shadow and actual event chronology before change detection. "
                "Post-event scenes may miss transient inundation."
            ),
        })

    return sorted(
        pairs,
        key=lambda pair: (
            pair["pre_event_days_before_event"]
            + pair["post_event_days_after_event"],
            pair["post_event_days_after_event"],
        ),
    )


def main() -> None:
    catalogue = json.loads(CATALOGUE_PATH.read_text(encoding="utf-8"))
    landmark, landmark_metadata = load_landmark()
    records = enrich_records(catalogue, landmark)
    temporal_counts = Counter(
        record["temporal_relation_to_reported_event_date"] for record in records
    )
    pair_candidates = build_pair_candidates(records)
    output = {
        "study_id": "savar",
        "event_id": "SAV-FLOOD-2023-001",
        "event_date_local": EVENT_DATE_LOCAL.isoformat(),
        "timezone": "Asia/Dhaka",
        "source_catalogue": str(CATALOGUE_PATH.relative_to(ROOT)),
        "source_catalogue_retrieved_utc": catalogue.get("retrieved_utc"),
        "analysis_generated_utc": datetime.now(UTC).isoformat(),
        "reported_n5_landmark": landmark_metadata,
        "total_unique_scene_count": len(records),
        "scene_count_covering_reported_n5_landmark": sum(
            record["covers_reported_n5_landmark"] for record in records
        ),
        "scene_counts_by_temporal_relation": dict(temporal_counts),
        "reported_event_date_acquisition_count": temporal_counts.get(
            "on_reported_event_date", 0
        ),
        "same_geometry_pair_candidate_count": len(pair_candidates),
        "candidate_pair_count": len(pair_candidates),
        "candidate_pairs": pair_candidates,
        "scenes": [
            {
                "scene_name": record.get("scene_name"),
                "file_name": record.get("file_name"),
                "start_time_utc": record.get("start_time"),
                "start_time_local": record.get("start_time_local"),
                "temporal_relation_to_reported_event_date": record.get(
                    "temporal_relation_to_reported_event_date"
                ),
                "platform": record.get("platform"),
                "flight_direction": record.get("flight_direction"),
                "path_number": record.get("path_number"),
                "frame_number": record.get("frame_number"),
                "polarization": record.get("polarization"),
                "covers_reported_n5_landmark": record.get(
                    "covers_reported_n5_landmark"
                ),
                "catalogue_window": record.get("catalogue_window"),
            }
            for record in records
        ],
        "interpretation": [
            "Catalogue footprint coverage and orbit grouping are metadata checks only; no SAR imagery has been downloaded or classified.",
            "The N5 coordinate is a media-landmark proxy, not a surveyed flood point or flood boundary.",
            "Local acquisition dates are converted from UTC to Asia/Dhaka before comparison with the 6 October 2023 reported event date.",
            "A pre-event scene is not an event-date scene. The catalogue contains no acquisition on the reported event date.",
            "The candidate pairs have matching platform, orbit direction, relative path, frame, beam mode and polarisation; they still require radiometric and environmental QA.",
            "The nearest post-event candidates are 8 and 11 days after the reported date, so short-lived waterlogging may already have receded.",
        ],
        "status": "candidate_selection_only_no_imagery_downloaded_or_classified",
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "output": str(OUTPUT_PATH.relative_to(ROOT)),
        "scene_count": output["total_unique_scene_count"],
        "landmark_coverage_count": output[
            "scene_count_covering_reported_n5_landmark"
        ],
        "event_date_acquisition_count": output[
            "reported_event_date_acquisition_count"
        ],
        "pair_candidate_count": output["same_geometry_pair_candidate_count"],
    }, indent=2))


if __name__ == "__main__":
    main()
