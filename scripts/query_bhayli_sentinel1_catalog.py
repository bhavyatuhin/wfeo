#!/usr/bin/env python3
"""Inventory Bhayli Sentinel-1 scenes around documented 2019 media context.

The 1 July article has no discrete event date. The 31 July date belongs to a
Vadodara-wide rainfall report that mentions Bhayli but does not identify a TP-3/TP-4
flooded road. All outputs therefore remain catalogue metadata, not observed flood maps.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
BOUNDARY_PATH = ROOT / "data/boundaries/bhayli_study_area.geojson"
OUTPUT_PATH = ROOT / "data/raw/bhayli/sentinel1_catalog_2019_context.json"
SEARCH_ENDPOINT = "https://api.daac.asf.alaska.edu/services/search/param"
WINDOWS = {
    "early_monsoon_tp3_tp4_report_context": {
        "start": "2019-06-15T00:00:00Z",
        "end": "2019-07-15T23:59:59Z",
        "anchor_type": "report_publication_window_not_event_date",
        "anchor_date": "2019-07-01",
    },
    "vadodara_31_july_regional_rain_context": {
        "start": "2019-07-24T00:00:00Z",
        "end": "2019-09-15T23:59:59Z",
        "anchor_type": "regional_rainfall_date_not_TP3_TP4_event_date",
        "anchor_date": "2019-07-31",
    },
}
GRD_LEVELS = "GRD_HD,GRD_MD,GRD_MS,GRD_FD"


def load_boundary_wkt() -> tuple[str, dict[str, Any]]:
    data = json.loads(BOUNDARY_PATH.read_text(encoding="utf-8"))
    features = data.get("features", [])
    if len(features) != 1 or not features[0].get("geometry"):
        raise ValueError("Expected exactly one Bhayli project-boundary feature.")
    geometry = shape(features[0]["geometry"])
    if geometry.geom_type != "Polygon":
        raise ValueError(f"Expected Polygon boundary, got {geometry.geom_type}.")
    if not geometry.is_valid:
        geometry = geometry.buffer(0)
    simplified = geometry.simplify(0.00001, preserve_topology=True)
    ring = list(simplified.exterior.coords)
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    coordinates = ",".join(f"{x:.7f} {y:.7f}" for x, y in ring)
    wkt = f"POLYGON(({coordinates}))"
    boundary_hash = hashlib.sha256(BOUNDARY_PATH.read_bytes()).hexdigest()
    query_hash = hashlib.sha256(wkt.encode("utf-8")).hexdigest()
    return wkt, {
        "source_boundary": str(BOUNDARY_PATH.relative_to(ROOT)),
        "source_boundary_sha256": boundary_hash,
        "source_geometry_type": geometry.geom_type,
        "source_vertex_count": len(geometry.exterior.coords),
        "query_vertex_count": len(ring),
        "simplification_tolerance_degrees": 0.00001,
        "query_geometry_sha256": query_hash,
    }


def search_window(name: str, window: dict[str, str], wkt: str) -> dict[str, Any]:
    parameters = {
        "dataset": "SENTINEL-1",
        "beamMode": "IW",
        "processingLevel": GRD_LEVELS,
        "start": window["start"],
        "end": window["end"],
        "intersectsWith": wkt,
        "output": "geojson",
        "maxResults": 500,
    }
    url = SEARCH_ENDPOINT + "?" + urlencode(parameters)
    request = Request(
        url,
        headers={
            "Accept": "application/geo+json, application/json",
            "User-Agent": "R-ACCESS-WFEO-Bhayli-Sentinel1-Catalog/1.0",
        },
    )
    try:
        with urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
            status = int(response.status)
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"ASF catalogue query failed for {name}: HTTP {exc.code}: {body[:1500]}"
        ) from exc
    except URLError as exc:
        raise RuntimeError(f"ASF catalogue query failed for {name}: {exc}") from exc

    records = []
    for feature in payload.get("features", []):
        properties = feature.get("properties") or {}
        records.append({
            "scene_name": properties.get("sceneName"),
            "file_name": properties.get("fileName"),
            "start_time_utc": properties.get("startTime"),
            "stop_time_utc": properties.get("stopTime"),
            "platform": properties.get("platform"),
            "beam_mode": properties.get("beamModeType"),
            "processing_level": properties.get("processingLevel"),
            "polarization": properties.get("polarization"),
            "flight_direction": properties.get("flightDirection"),
            "path_number": properties.get("pathNumber"),
            "frame_number": properties.get("frameNumber"),
            "bytes": properties.get("bytes"),
            "md5sum": properties.get("md5sum"),
            "download_url": properties.get("url"),
            "geometry": feature.get("geometry"),
        })
    return {
        "window_name": name,
        **window,
        "request_parameters": {
            key: value for key, value in parameters.items()
            if key != "intersectsWith"
        },
        "intersects_with_geometry_sha256": hashlib.sha256(
            wkt.encode("utf-8")
        ).hexdigest(),
        "http_status": status,
        "feature_count": len(records),
        "records": records,
    }


def geometry_groups(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        key = (
            record.get("platform"), record.get("flight_direction"),
            record.get("path_number"), record.get("frame_number"),
            record.get("beam_mode"), record.get("polarization"),
        )
        groups[key].append(record)
    output = []
    for key, items in sorted(groups.items(), key=lambda item: str(item[0])):
        dates = sorted(
            record["start_time_utc"] for record in items if record.get("start_time_utc")
        )
        output.append({
            "geometry_group": {
                "platform": key[0], "flight_direction": key[1],
                "path_number": key[2], "frame_number": key[3],
                "beam_mode": key[4], "polarization": key[5],
            },
            "scene_count": len(items),
            "acquisition_times_utc": dates,
            "interpretation": (
                "Matching acquisition metadata group only; not a classified or validated "
                "pre/post flood pair."
            ),
        })
    return output


def main() -> None:
    wkt, boundary = load_boundary_wkt()
    windows = {}
    for index, (name, window) in enumerate(WINDOWS.items()):
        print(f"Querying ASF Sentinel-1 catalogue: {name}")
        windows[name] = search_window(name, window, wkt)
        print(f"  returned {windows[name]['feature_count']} products")
        if index < len(WINDOWS) - 1:
            time.sleep(1)
    records = [
        record
        for result in windows.values()
        for record in result["records"]
    ]
    keys = [
        record.get("scene_name") or record.get("file_name")
        for record in records
        if record.get("scene_name") or record.get("file_name")
    ]
    if len(keys) != len(set(keys)):
        raise ValueError("ASF returned duplicate scene identifiers across windows.")
    regional_date = date(2019, 7, 31)
    event_day_count = 0
    for record in records:
        value = record.get("start_time_utc")
        if value:
            timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
            # India local date; the acquisition date is compared to a regional
            # rainfall date only, not to a TP-3/TP-4 event date.
            local_date = timestamp.astimezone(ZoneInfo("Asia/Kolkata")).date()
            if local_date == regional_date:
                event_day_count += 1
    output = {
        "study_id": "bhayli",
        "catalogue_provider": "NASA Alaska Satellite Facility DAAC",
        "catalogue_endpoint": SEARCH_ENDPOINT,
        "retrieved_utc": datetime.now(UTC).isoformat(),
        "dataset": "Sentinel-1",
        "beam_mode_filter": "IW",
        "processing_level_filter": GRD_LEVELS,
        "boundary": boundary,
        "report_contexts": {
            "tp3_tp4_early_monsoon": {
                "source_url": (
                    "https://timesofindia.indiatimes.com/city/vadodara/"
                    "after-downpours-deluge-of-woes-in-developing-areas/articleshow/70015980.cms"
                ),
                "report_published_date": "2019-07-01",
                "event_date": None,
                "interpretation": (
                    "Recurring early-monsoon waterlogging in TP-3/TP-4; "
                    "no discrete event date."
                ),
            },
            "vadodara_regional_rainfall": {
                "source_url": (
                    "https://timesofindia.indiatimes.com/city/vadodara/"
                    "fast-growing-areas-sink-faster-thanks-to-poor-infra/articleshow/70527443.cms"
                ),
                "report_published_date": "2019-08-05",
                "regional_rainfall_date": "2019-07-31",
                "local_TP3_TP4_event_date": None,
                "interpretation": (
                    "Bhayli is named among affected peripheral areas; the specific road "
                    "cutoff in the article is at Undera, not a TP-3/TP-4 road."
                ),
            },
        },
        "search_windows": windows,
        "total_unique_scene_count": len(set(keys)),
        "scene_count_intersecting_project_boundary": len(records),
        "acquisition_count_on_2019_07_31_local_date": event_day_count,
        "geometry_groups": geometry_groups(records),
        "status": "catalogue_inventory_only_no_imagery_downloaded_or_classified",
        "interpretation": [
            "The 1 July 2019 TP-3/TP-4 report publication date is not an event date.",
            (
                "31 July 2019 is a regional Vadodara rainfall date from a separate report, "
                "not a confirmed TP-3/TP-4 road event."
            ),
            (
                "Catalogue footprints intersect the project-defined boundary; "
                "this does not prove floodwater was present."
            ),
            "No imagery has been downloaded, calibrated, classified or compared with road links.",
            (
                "No road closure, water depth or inundation extent is inferred "
                "from catalogue presence."
            ),
        ],
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "output": str(OUTPUT_PATH.relative_to(ROOT)),
        "unique_scenes": output["total_unique_scene_count"],
        "window_counts": {
            name: result["feature_count"] for name, result in windows.items()
        },
        "regional_rain_date_acquisitions": event_day_count,
    }, indent=2))


if __name__ == "__main__":
    main()
