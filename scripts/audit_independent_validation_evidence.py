#!/usr/bin/env python3
"""Audit independent evidence availability without promoting proxies to observations.

This script is intentionally an evidence audit, not a flood classifier. It validates
source classes, event-date precision, and the existing Savar/Bhayli evidence records.
It emits JSON, CSV, GeoJSON and Markdown with hashes of every input.
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE_REGISTRY = ROOT / "data/validation/independent_validation_sources.json"
SAVAR_EVENT = ROOT / (
    "data/processed/savar/observed_flood_evidence/"
    "savar_reported_waterlogging_evidence_2023.geojson"
)
BHAYLI_EVENT = ROOT / (
    "data/processed/bhayli/observed_flood_evidence/"
    "bhayli_tp3_tp4_waterlogging_context_2019.geojson"
)
SAVAR_CATALOGUE = ROOT / "data/raw/savar/sentinel1_catalog_2023-10.json"
SAVAR_PAIRS = ROOT / "data/processed/savar/sentinel1_scene_pair_candidates_2023-10.json"
BHAYLI_CATALOGUE = ROOT / "data/raw/bhayli/sentinel1_catalog_2019_context.json"
OUTPUT = ROOT / "data/processed/independent_validation_audit_v1"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_source_registry(registry: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    sources = registry.get("sources")
    if not isinstance(sources, list) or not sources:
        return ["source registry must contain a non-empty sources list"]
    ids = [source.get("source_id") for source in sources]
    if len(ids) != len(set(ids)):
        errors.append("source_id values must be unique")
    for source in sources:
        source_id = source.get("source_id", "<missing>")
        if not source.get("name"):
            errors.append(f"{source_id}: missing name")
        if not str(source.get("url", "")).startswith("https://"):
            errors.append(f"{source_id}: URL must be HTTPS")
        if not source.get("status"):
            errors.append(f"{source_id}: missing acquisition/verification status")
        if not isinstance(source.get("independent_of_current_model"), bool):
            errors.append(f"{source_id}: independent_of_current_model must be boolean")
        if source.get("status", "").startswith("acquired") and not source.get("validation_use"):
            errors.append(f"{source_id}: acquired source needs a stated validation use")
    return errors


def validate_project_source_register(registry: dict[str, Any]) -> list[str]:
    errors = validate_source_registry(registry)
    by_id = {
        source.get("source_id"): source
        for source in registry.get("sources", [])
        if isinstance(source, dict)
    }
    required = {
        "dghs_facility_registry_bangladesh": "excel_export_verified",
        "census_india_vadodara_2011": "24 486 03898 802596 0026",
        "bbs_census_2022_u01_dhaka_mirror": "not a direct benchmark",
        "asf_sentinel1_bhayli_2019": "catalogue_acquired_imagery_not_downloaded",
    }
    for source_id, expected in required.items():
        source = by_id.get(source_id)
        if source is None:
            errors.append(f"missing required independent source: {source_id}")
            continue
        searchable = " ".join(
            str(source.get(key, ""))
            for key in ("status", "spatial_detail", "validation_use", "limitations")
        )
        if expected not in searchable:
            errors.append(
                f"{source_id}: source register does not preserve required validation detail"
            )
    return errors


def validate_savar_evidence(
    event_data: dict[str, Any],
    catalogue: dict[str, Any],
    pairs: dict[str, Any],
) -> dict[str, Any]:
    features = event_data.get("features", [])
    landmarks = [
        feature for feature in features
        if (feature.get("properties") or {}).get("feature_role")
        == "reported_event_landmark_reference"
    ]
    road_references = [
        feature for feature in features
        if (feature.get("properties") or {}).get("feature_role")
        == "nearest_mapped_road_reference"
    ]
    roads = [
        feature for feature in features
        if (feature.get("properties") or {}).get("feature_role")
        == "nearest_osm_road_edge"
    ]
    if len(landmarks) != 1:
        raise ValueError("Savar evidence must contain exactly one reported-event landmark proxy.")
    if len(road_references) != 1 or len(roads) != 1:
        raise ValueError(
            "Savar evidence must contain one mapped road point and one road edge reference."
        )
    landmark = landmarks[0]
    properties = landmark.get("properties") or {}
    if properties.get("evidence_class") != "media_reported_event":
        raise ValueError("Savar landmark must remain media_reported_event.")
    if properties.get("event_date") != "2023-10-06":
        raise ValueError("Savar reported date must remain 2023-10-06.")
    if properties.get("water_depth_mm") is not None:
        raise ValueError("No measured N5 water depth is supported by the source.")
    event_count = int(pairs.get("reported_event_date_acquisition_count", -1))
    scene_count = int(pairs.get("total_unique_scene_count", -1))
    pair_count = int(pairs.get("candidate_pair_count", -1))
    if event_count != 0:
        raise ValueError(
            "Savar catalogue currently records no acquisition on the reported event date."
        )
    if scene_count != int(catalogue.get("total_unique_scene_count", -2)):
        raise ValueError("Savar scene count disagrees between catalogue and pair analysis.")
    if pair_count != len(pairs.get("candidate_pairs", [])):
        raise ValueError("Savar candidate-pair count is inconsistent.")
    if pairs.get("status") != "candidate_selection_only_no_imagery_downloaded_or_classified":
        raise ValueError("Savar pair status must not imply image classification.")
    return {
        "study_id": "savar",
        "evidence_id": properties.get("evidence_id"),
        "evidence_class": properties.get("evidence_class"),
        "report_published_date": properties.get("event_date"),
        "event_date": properties.get("event_date"),
        "event_date_precision": "reported_calendar_date; event time not specified",
        "reported_location": properties.get("reported_location"),
        "location_role": "media-landmark proxy; not surveyed event GPS",
        "road_reference": (
            (road_references[0].get("properties") or {}).get("road_ref")
            or (road_references[0].get("properties") or {}).get("road_name")
        ),
        "road_reference_offset_m": (
            (road_references[0].get("properties") or {}).get("distance_from_landmark_m")
        ),
        "reported_condition": properties.get("reported_condition"),
        "water_depth_mm": None,
        "observed_flood_polygon_available": False,
        "satellite_imagery_downloaded": False,
        "satellite_classification_available": False,
        "sentinel1_scene_count_intersecting_landmark": scene_count,
        "sentinel1_event_date_acquisition_count": event_count,
        "same_geometry_pre_post_pair_candidates": pair_count,
        "interpretation": (
            "Media-reported road disruption near a mapped landmark. The road centreline "
            "is a location reference, not an observed flood footprint. No satellite "
            "classification or measured depth is available."
        ),
    }


def validate_bhayli_evidence(
    event_data: dict[str, Any], catalogue: dict[str, Any] | None = None
) -> dict[str, Any]:
    features = event_data.get("features", [])
    anchors = [
        feature for feature in features
        if (feature.get("properties") or {}).get("feature_role") == "area_report_anchor"
    ]
    candidates = [
        feature for feature in features
        if (feature.get("properties") or {}).get("feature_role") in {
            "nearby_road_candidate", "terrain_sensitive_road_candidate"
        }
    ]
    if len(anchors) != 2:
        raise ValueError("Bhayli TP-3/TP-4 context must retain two representative parcel anchors.")
    for feature in anchors:
        properties = feature.get("properties") or {}
        if properties.get("report_published_date") != "2019-07-01":
            raise ValueError("Bhayli report publication date must be 2019-07-01.")
        if properties.get("event_date") is not None:
            raise ValueError("Bhayli publication date must not be represented as an event date.")
        if properties.get("event_date_precision") != "not_reported":
            raise ValueError("Bhayli event-date precision must be explicitly not_reported.")
        if properties.get("evidence_class") != "media_reported_area_level":
            raise ValueError("Bhayli TP-3/TP-4 evidence must remain area-level media context.")
    confirmed = [
        feature for feature in candidates
        if (feature.get("properties") or {}).get("not_confirmed_flooded") is not True
    ]
    if confirmed:
        raise ValueError("Bhayli nearby road candidates must remain explicitly unconfirmed.")
    satellite_summary: dict[str, Any] = {
        "sentinel1_scene_count_intersecting_project_boundary": None,
        "sentinel1_early_monsoon_report_window_scene_count": None,
        "sentinel1_regional_rain_window_scene_count": None,
        "sentinel1_regional_rain_date_acquisition_count": None,
        "sentinel1_after_regional_rain_date_scene_count": None,
        "sentinel1_first_after_regional_rain_date_days": None,
        "sentinel1_geometry_group_count": None,
    }
    if catalogue is not None:
        if catalogue.get("status") != (
            "catalogue_inventory_only_no_imagery_downloaded_or_classified"
        ):
            raise ValueError("Bhayli Sentinel-1 inventory must remain catalogue-only.")
        contexts = catalogue.get("report_contexts", {})
        if contexts.get("tp3_tp4_early_monsoon", {}).get("event_date") is not None:
            raise ValueError("Bhayli TP-3/TP-4 report publication date is not an event date.")
        if contexts.get("vadodara_regional_rainfall", {}).get(
            "local_TP3_TP4_event_date"
        ) is not None:
            raise ValueError("Regional rainfall date cannot be promoted to a TP-3/TP-4 event date.")
        regional_window = catalogue.get("search_windows", {}).get(
            "vadodara_31_july_regional_rain_context", {}
        )
        early_window = catalogue.get("search_windows", {}).get(
            "early_monsoon_tp3_tp4_report_context", {}
        )
        all_records = [
            record
            for window in catalogue.get("search_windows", {}).values()
            for record in window.get("records", [])
        ]
        if len(all_records) != int(catalogue.get("total_unique_scene_count", -1)):
            raise ValueError("Bhayli Sentinel-1 unique scene count is inconsistent.")
        regional_date = date(2019, 7, 31)
        after_dates = [
            datetime.fromisoformat(record["start_time_utc"].replace("Z", "+00:00")).date()
            for record in all_records
            if datetime.fromisoformat(
                record["start_time_utc"].replace("Z", "+00:00")
            ).date() > regional_date
        ]
        first_after_days = (
            (min(after_dates) - regional_date).days if after_dates else None
        )
        if int(catalogue.get("acquisition_count_on_2019_07_31_local_date", -1)) != 0:
            raise ValueError("No Bhayli Sentinel-1 acquisition is expected on 31 July 2019.")
        satellite_summary = {
            "sentinel1_scene_count_intersecting_project_boundary": len(all_records),
            "sentinel1_early_monsoon_report_window_scene_count": int(
                early_window.get("feature_count", 0)
            ),
            "sentinel1_regional_rain_window_scene_count": int(
                regional_window.get("feature_count", 0)
            ),
            "sentinel1_regional_rain_date_acquisition_count": 0,
            "sentinel1_after_regional_rain_date_scene_count": len(after_dates),
            "sentinel1_first_after_regional_rain_date_days": first_after_days,
            "sentinel1_geometry_group_count": len(catalogue.get("geometry_groups", [])),
        }
    return {
        "study_id": "bhayli",
        "evidence_id": (anchors[0].get("properties") or {}).get("evidence_id"),
        "evidence_class": "media_reported_area_level",
        "report_published_date": "2019-07-01",
        "event_date": None,
        "event_date_precision": "not reported; recurring early-monsoon waterlogging described",
        "reported_area": "Vasna-Bhayli TP-3 and TP-4",
        "representative_location_anchors": len(anchors),
        "nearby_road_candidates": len(candidates),
        "confirmed_flooded_road_candidates": 0,
        "water_depth_mm": None,
        "observed_flood_polygon_available": False,
        "satellite_imagery_downloaded": False,
        "satellite_classification_available": False,
        **satellite_summary,
        "interpretation": (
            "The 1 July 2019 publication date is not an event date. The two point "
            "geometries are representative RERA parcel anchors, not event GPS. Nearby "
            "OSM roads are screening candidates only; none is confirmed flooded."
        ),
    }


def build_audit(root: Path = ROOT) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    registry_path = root / SOURCE_REGISTRY.relative_to(ROOT)
    savar_event_path = root / SAVAR_EVENT.relative_to(ROOT)
    bhayli_event_path = root / BHAYLI_EVENT.relative_to(ROOT)
    catalogue_path = root / SAVAR_CATALOGUE.relative_to(ROOT)
    pairs_path = root / SAVAR_PAIRS.relative_to(ROOT)
    registry = read_json(registry_path)
    errors = validate_project_source_register(registry)
    if errors:
        raise ValueError("; ".join(errors))
    savar = validate_savar_evidence(
        read_json(savar_event_path), read_json(catalogue_path), read_json(pairs_path)
    )
    bhayli_catalogue_path = root / BHAYLI_CATALOGUE.relative_to(ROOT)
    bhayli_catalogue = (
        read_json(bhayli_catalogue_path) if bhayli_catalogue_path.exists() else None
    )
    bhayli = validate_bhayli_evidence(
        read_json(bhayli_event_path), bhayli_catalogue
    )
    source_rows = registry["sources"]
    inputs = [registry_path, savar_event_path, bhayli_event_path, catalogue_path, pairs_path]
    if bhayli_catalogue_path.exists():
        inputs.append(bhayli_catalogue_path)
    report = {
        "schema_version": 1,
        "analysis_version": "independent-event-validation-audit-v1",
        "generated_utc": datetime.now(UTC).isoformat(),
        "audit_status": "limited_independent_evidence; no local satellite flood classification",
        "studies": {"savar": savar, "bhayli": bhayli},
        "source_counts": {
            "total": len(source_rows),
            "independent_source_leads": sum(
                bool(row["independent_of_current_model"]) for row in source_rows
            ),
            "acquired_model_inputs": sum(
                row["status"] == "acquired_model_input" for row in source_rows
            ),
            "official_portal_or_catalogue_verified_not_acquired": sum(
                "verified" in row["status"] and "not_" in row["status"] for row in source_rows
            ),
        },
        "validation_checks": {
            "savar_reported_event_date_is_not_satellite_acquisition_date": (
                savar["sentinel1_event_date_acquisition_count"] == 0
            ),
            "savar_satellite_classification_not_claimed": (
                not savar["satellite_classification_available"]
            ),
            "bhayli_publication_date_not_event_date": bhayli["event_date"] is None,
            "bhayli_candidate_roads_not_promoted_to_observed_flood": (
                bhayli["confirmed_flooded_road_candidates"] == 0
            ),
            "bhayli_catalogue_not_classified": (
                not bhayli["satellite_classification_available"]
            ),
            "study_areas_kept_separate": (
                savar["study_id"] == "savar" and bhayli["study_id"] == "bhayli"
            ),
        },
        "provenance": {
            str(path.relative_to(root)): {"sha256": sha256(path), "bytes": path.stat().st_size}
            for path in inputs
        },
        "limitations": [
            (
                "No independent official road, facility, or boundary geometry was "
                "downloaded and spatially matched in this audit."
            ),
            (
                "The DGHS and Vadodara district directories are potential facility "
                "cross-checks, not verified complete inventories or capacity data."
            ),
            (
                "BBS 2022 and Census India 2011 are administrative population benchmarks; "
                "no compatible administrative crosswalk to the project-defined circles "
                "has been built."
            ),
            (
                "Savar has no Sentinel-1 acquisition on the 6 October 2023 reported date; "
                "the two catalogue pairs are candidates only and no imagery has been classified."
            ),
            (
                "Bhayli TP-3/TP-4 evidence is recurring area-level media context with no "
                "discrete event date, exact flooded road, depth, duration, or surveyed extent."
            ),
            (
                "The 31 July 2019 heavy-rain date is mentioned in a separate Vadodara report; "
                "its explicit road-cutoff example is Undera and must not be transferred to Bhayli."
            ),
            (
                "NRSC cumulative flood maps and regional hazard layers are not event-specific "
                "proof of local road inundation."
            ),
            "WorldPop and OSM remain model inputs, not independent validation datasets.",
        ],
    }
    evidence_rows = [savar, bhayli, {
        "study_id": "bhayli",
        "evidence_id": "BHY-VADODARA-2019-REGIONAL-CONTEXT",
        "evidence_class": "media_reported_regional_context",
        "report_published_date": "2019-08-05",
        "event_date": "2019-07-31",
        "event_date_precision": (
            "regional heavy-rain date stated in report; "
            "not a TP-3/TP-4 road event date"
        ),
        "reported_area": "Vadodara peripheral areas including Bhayli",
        "reported_condition": (
            "Bhayli is named among peripheral areas affected by waterlogging; "
            "the specific road cutoff described is at Undera."
        ),
        "water_depth_mm": None,
        "observed_flood_polygon_available": False,
        "satellite_classification_available": False,
        "interpretation": "Regional chronology only; no Bhayli road closure geometry is supported.",
    }]
    # The map contains only existing point proxies. It deliberately excludes road candidates.
    features = []
    for study_id, path in (("savar", savar_event_path), ("bhayli", bhayli_event_path)):
        data = read_json(path)
        allowed_roles = (
            {"reported_event_landmark_reference", "nearest_mapped_road_reference"}
            if study_id == "savar" else {"area_report_anchor"}
        )
        for feature in data.get("features", []):
            props = feature.get("properties") or {}
            feature_role = props.get("feature_role")
            if feature_role not in allowed_roles:
                continue
            features.append({
                "type": "Feature",
                "geometry": feature.get("geometry"),
                "properties": {
                    "study_id": study_id,
                    "evidence_id": props.get("evidence_id"),
                    "evidence_class": props.get("evidence_class"),
                    "feature_role": feature_role,
                    "event_date": props.get("event_date"),
                    "report_published_date": props.get(
                        "report_published_date", props.get("event_date")
                    ),
                    "interpretation": (
                        "Media landmark proxy; not event GPS or a flood boundary."
                        if feature_role == "reported_event_landmark_reference"
                        else (
                            "Nearest mapped OSM N5 road point to the media landmark; "
                            "not surveyed event GPS, a flood boundary or a confirmed closure."
                        )
                        if feature_role == "nearest_mapped_road_reference"
                        else "Representative parcel anchor; not event GPS or a flooded location."
                    ),
                    "source_url": props.get("source_url"),
                },
            })
    geojson = {
        "type": "FeatureCollection",
        "name": "media_reported_event_location_proxies_only",
        "features": features,
    }
    return report, evidence_rows, {"registry": source_rows, "geojson": geojson}


def write_outputs(root: Path = ROOT) -> dict[str, Any]:
    report, evidence_rows, extras = build_audit(root)
    out = root / OUTPUT.relative_to(ROOT)
    out.mkdir(parents=True, exist_ok=True)
    (out / "independent_validation_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out / "event_evidence_context.geojson").write_text(
        json.dumps(extras["geojson"], indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with (out / "event_evidence_register.csv").open("w", newline="", encoding="utf-8") as stream:
        fields = [
            "study_id", "evidence_id", "evidence_class", "report_published_date",
            "event_date", "event_date_precision", "reported_area", "reported_location",
            "road_reference", "road_reference_offset_m", "reported_condition",
            "representative_location_anchors", "nearby_road_candidates",
            "sentinel1_scene_count_intersecting_project_boundary",
            "sentinel1_early_monsoon_report_window_scene_count",
            "sentinel1_regional_rain_window_scene_count",
            "sentinel1_regional_rain_date_acquisition_count",
            "sentinel1_after_regional_rain_date_scene_count",
            "sentinel1_first_after_regional_rain_date_days",
            "sentinel1_geometry_group_count",
            "confirmed_flooded_road_candidates", "water_depth_mm",
            "observed_flood_polygon_available", "satellite_classification_available",
            "interpretation",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(evidence_rows)
    with (out / "independent_source_registry.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        fields = [
            "source_id", "name", "provider", "url", "report_url",
            "detail_report_url", "aggregate_snapshot", "capture_path",
            "provenance_path", "related_osm_feature", "related_source_urls", "entry_reference",
            "geography", "data_type", "status", "independent_of_current_model",
            "spatial_detail", "validation_use", "limitations",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for source in extras["registry"]:
            writer.writerow({
                **source,
                "aggregate_snapshot": json.dumps(
                    source.get("aggregate_snapshot", {}), sort_keys=True
                ),
                "geography": ";".join(source["geography"]),
                "related_source_urls": ";".join(
                    source.get("related_source_urls", [])
                ),
                "data_type": ";".join(source["data_type"]),
                "limitations": " | ".join(source["limitations"]),
            })
    lines = [
        "# Independent evidence validation audit",
        "",
        f"Generated: {report['generated_utc']}",
        "",
        f"**Status:** {report['audit_status']}.",
        "",
        "## Savar",
        "",
        (
            "- 6 October 2023 media report: waterlogging disrupted vehicular movement "
            "near the Mushroom Development Institute on N5."
        ),
        (
            "- The event point is a mapped landmark proxy; the nearest OSM road "
            "reference is not a surveyed flood point."
        ),
        f"- ASF catalogue: {savar_scene_line(report['studies']['savar'])}",
        (
            "- No SAR imagery was downloaded or classified; no flood polygon or "
            "road-surface depth is available."
        ),
        "",
        "## Bhayli",
        "",
        (
            "- 1 July 2019 is the publication date of an area-level report about recurring "
            "early-monsoon waterlogging in TP-3/TP-4, not a discrete event date."
        ),
        (
            "- Two representative parcel anchors are not event GPS; nearby OSM road "
            "segments remain unconfirmed candidates."
        ),
        (
            "- A separate 5 August 2019 report mentions heavy rain on 31 July and Bhayli "
            "among affected peripheral areas, but its explicit road-cutoff example is "
            "at Undera."
        ),
        "- No local event-specific satellite classification or road closure geometry is available.",
        (
            "- Bhayli ASF catalogue: "
            f"{report['studies']['bhayli']['sentinel1_scene_count_intersecting_project_boundary']}"
            " scenes across two report-context windows; "
            f"{report['studies']['bhayli']['sentinel1_regional_rain_date_acquisition_count']}"
            " on 31 July; first later scene is "
            f"{report['studies']['bhayli']['sentinel1_first_after_regional_rain_date_days']}"
            " days after that regional date. Catalogue only, not classified."
            if report["studies"]["bhayli"]["sentinel1_scene_count_intersecting_project_boundary"]
            is not None
            else "- Bhayli ASF catalogue query not yet committed."
        ),
        "",
        "## Independent source availability",
        "",
        "| Source | Status | Best use |",
        "|---|---|---|",
    ]
    for source in extras["registry"]:
        lines.append(
            f"| {source['name']} | {source['status']} | {source['validation_use']} |"
        )
    lines.extend(["", "## Limitations", ""])
    lines.extend(f"- {item}" for item in report["limitations"])
    (out / "independent_validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def savar_scene_line(study: dict[str, Any]) -> str:
    return (
        f"{study['sentinel1_scene_count_intersecting_landmark']} scenes intersect "
        "the landmark proxy, "
        f"{study['sentinel1_event_date_acquisition_count']} on the reported date, and "
        f"{study['same_geometry_pre_post_pair_candidates']} same-geometry pre/post candidates "
        "(catalogue metadata only)."
    )


def main() -> None:
    report = write_outputs()
    print(json.dumps({
        "output": str(OUTPUT.relative_to(ROOT)),
        "audit_status": report["audit_status"],
        "studies": list(report["studies"]),
        "source_count": report["source_counts"]["total"],
        "validation_checks": report["validation_checks"],
    }, indent=2))


if __name__ == "__main__":
    main()
