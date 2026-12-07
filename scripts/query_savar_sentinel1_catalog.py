from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
BOUNDARY_PATH = ROOT / "data/boundaries/savar_study_area.geojson"
OUTPUT_PATH = ROOT / "data/raw/savar/sentinel1_catalog_2023-10.json"
SEARCH_ENDPOINT = "https://api.daac.asf.alaska.edu/services/search/param"
WINDOWS = {
    "pre_event_reference": {
        "start": "2023-09-01T00:00:00Z",
        "end": "2023-10-03T23:59:59Z",
    },
    "event_search_window": {
        "start": "2023-10-04T00:00:00Z",
        "end": "2023-10-09T23:59:59Z",
    },
    "post_event_reference": {
        "start": "2023-10-10T00:00:00Z",
        "end": "2023-11-09T23:59:59Z",
    },
}
GRD_LEVELS = "GRD_HD,GRD_MD,GRD_MS,GRD_FD"


def load_boundary_wkt() -> tuple[str, dict[str, Any]]:
    if not BOUNDARY_PATH.is_file():
        raise FileNotFoundError(BOUNDARY_PATH)
    data = json.loads(BOUNDARY_PATH.read_text(encoding="utf-8"))
    features = data.get("features", [])
    if len(features) != 1 or not features[0].get("geometry"):
        raise ValueError("Expected exactly one Savar project-boundary feature.")
    geometry = shape(features[0]["geometry"])
    if geometry.geom_type != "Polygon":
        raise ValueError(f"Expected a Polygon boundary, got {geometry.geom_type}.")
    if not geometry.is_valid:
        geometry = geometry.buffer(0)
    # ASF's intersectsWith endpoint simplifies outlines with more than 400 vertices.
    # Simplify slightly ourselves and retain the exact simplified WKT in the manifest.
    query_geometry = geometry.simplify(0.00001, preserve_topology=True)
    ring = list(query_geometry.exterior.coords)
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    coordinates = ",".join(f"{x:.7f} {y:.7f}" for x, y in ring)
    wkt = f"POLYGON(({coordinates}))"
    metadata = {
        "source_boundary": str(BOUNDARY_PATH.relative_to(ROOT)),
        "source_geometry_type": geometry.geom_type,
        "source_vertex_count": len(geometry.exterior.coords),
        "query_vertex_count": len(ring),
        "simplification_tolerance_degrees": 0.00001,
        "query_wkt": wkt,
    }
    return wkt, metadata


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
            "User-Agent": "R-ACCESS-WFEO-Sentinel1-Catalog/1.0",
        },
    )
    try:
        with urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
            response_status = int(response.status)
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"ASF catalogue query failed for {name}: HTTP {exc.code}: {body[:1500]}"
        ) from exc
    except URLError as exc:
        raise RuntimeError(f"ASF catalogue query failed for {name}: {exc}") from exc

    features = payload.get("features", [])
    if not isinstance(features, list):
        raise ValueError(f"ASF response for {name} did not contain a GeoJSON feature list.")

    records = []
    for feature in features:
        properties = feature.get("properties", {}) or {}
        records.append({
            "scene_name": properties.get("sceneName"),
            "file_name": properties.get("fileName"),
            "start_time": properties.get("startTime"),
            "stop_time": properties.get("stopTime"),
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
            "raw_properties": properties,
        })

    return {
        "window_name": name,
        "start": window["start"],
        "end": window["end"],
        "request_parameters": parameters,
        "request_url": url,
        "http_status": response_status,
        "feature_count": len(records),
        "records": records,
    }


def main() -> None:
    wkt, boundary_metadata = load_boundary_wkt()
    results = {}
    for index, (name, window) in enumerate(WINDOWS.items()):
        print(f"Querying ASF Sentinel-1 catalogue: {name}")
        results[name] = search_window(name, window, wkt)
        print(f"  returned {results[name]['feature_count']} products")
        if index < len(WINDOWS) - 1:
            time.sleep(1)

    all_records = [
        record
        for window_result in results.values()
        for record in window_result["records"]
    ]
    scene_keys = [
        record["scene_name"] or record["file_name"]
        for record in all_records
        if record["scene_name"] or record["file_name"]
    ]
    if len(scene_keys) != len(set(scene_keys)):
        raise ValueError("ASF catalogue returned duplicate scene identifiers across windows.")

    output = {
        "study_id": "savar",
        "event_id": "SAV-FLOOD-2023-001",
        "event_date": "2023-10-06",
        "catalogue_provider": "NASA Alaska Satellite Facility (ASF) DAAC",
        "catalogue_endpoint": SEARCH_ENDPOINT,
        "retrieved_utc": datetime.now(UTC).isoformat(),
        "dataset": "Sentinel-1",
        "beam_mode_filter": "IW",
        "processing_level_filter": GRD_LEVELS,
        "boundary": boundary_metadata,
        "search_windows": results,
        "total_unique_scene_count": len(set(scene_keys)),
        "interpretation": [
            "This is a catalogue inventory only; no Sentinel-1 imagery has been downloaded or classified.",
            "A scene footprint intersecting the project polygon does not guarantee useful coverage of the N5 event landmark.",
            "Acquisition time must be compared with the reported event chronology before classifying a scene as event or reference imagery.",
            "Urban SAR interpretation is affected by buildings, layover, shadow, vegetation, smooth surfaces and acquisition geometry.",
            "No flood extent, water depth, road closure or hydraulic connection is inferred from catalogue presence.",
            "ASF imagery downloads require a free NASA Earthdata Login account and acceptance of ASF's end-user licence.",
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
            name: item["feature_count"] for name, item in results.items()
        },
    }, indent=2))


if __name__ == "__main__":
    main()
