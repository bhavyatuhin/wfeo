from __future__ import annotations

import json
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parents[1]
BOUNDARY_PATH = ROOT / "data/boundaries/savar_study_area.geojson"
OUTPUT_PATH = ROOT / "data/raw/savar/open_meteo_ecmwf_ifs_rainfall_2023-10.json"
API_ENDPOINT = "https://archive-api.open-meteo.com/v1/archive"
START_DATE = "2023-10-01"
END_DATE = "2023-10-10"
MODEL = "ecmwf_ifs"
TIMEZONE = "Asia/Dhaka"
SAMPLE_OFFSETS_DEGREES = 0.01


def sample_locations() -> tuple[list[dict[str, float | str]], dict[str, Any]]:
    data = json.loads(BOUNDARY_PATH.read_text(encoding="utf-8"))
    features = data.get("features", [])
    if len(features) != 1 or not features[0].get("geometry"):
        raise ValueError("Expected exactly one Savar project-boundary feature.")
    polygon = shape(features[0]["geometry"])
    if polygon.geom_type != "Polygon" or not polygon.is_valid:
        raise ValueError("Savar project boundary must be a valid Polygon.")

    centre = polygon.centroid
    offsets = [
        ("centre", 0.0, 0.0),
        ("north", 0.0, SAMPLE_OFFSETS_DEGREES),
        ("south", 0.0, -SAMPLE_OFFSETS_DEGREES),
        ("east", SAMPLE_OFFSETS_DEGREES, 0.0),
        ("west", -SAMPLE_OFFSETS_DEGREES, 0.0),
    ]
    locations = []
    for name, delta_lon, delta_lat in offsets:
        point = Point(centre.x + delta_lon, centre.y + delta_lat)
        if not polygon.covers(point):
            raise ValueError(
                f"Rainfall sample point {name} falls outside the project polygon."
            )
        locations.append({
            "sample_id": name,
            "latitude": float(point.y),
            "longitude": float(point.x),
        })
    return locations, {
        "boundary_path": str(BOUNDARY_PATH.relative_to(ROOT)),
        "boundary_geometry_type": polygon.geom_type,
        "boundary_centroid": {
            "latitude": float(centre.y),
            "longitude": float(centre.x),
        },
        "sample_offset_degrees": SAMPLE_OFFSETS_DEGREES,
        "sample_points": locations,
    }


def daily_totals(hourly: dict[str, Any]) -> list[dict[str, Any]]:
    times = hourly.get("time", [])
    precipitation = hourly.get("precipitation", [])
    rain = hourly.get("rain", [])
    if not (len(times) == len(precipitation) == len(rain)):
        raise ValueError("Open-Meteo hourly arrays have inconsistent lengths.")

    totals: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "hours_returned": 0,
            "precipitation_mm": 0.0,
            "rain_mm": 0.0,
            "precipitation_valid_hours": 0,
            "rain_valid_hours": 0,
        }
    )
    for timestamp, precip_value, rain_value in zip(
        times, precipitation, rain, strict=True
    ):
        day = str(timestamp).split("T", 1)[0]
        record = totals[day]
        record["hours_returned"] += 1
        if precip_value is not None:
            record["precipitation_mm"] += float(precip_value)
            record["precipitation_valid_hours"] += 1
        if rain_value is not None:
            record["rain_mm"] += float(rain_value)
            record["rain_valid_hours"] += 1

    return [
        {
            "date_local": day,
            "hours_returned": values["hours_returned"],
            "precipitation_mm": round(values["precipitation_mm"], 3),
            "rain_mm": round(values["rain_mm"], 3),
            "precipitation_valid_hours": values["precipitation_valid_hours"],
            "rain_valid_hours": values["rain_valid_hours"],
        }
        for day, values in sorted(totals.items())
    ]


def fetch_location(location: dict[str, float | str]) -> dict[str, Any]:
    parameters = {
        "latitude": location["latitude"],
        "longitude": location["longitude"],
        "start_date": START_DATE,
        "end_date": END_DATE,
        "hourly": "precipitation,rain",
        "models": MODEL,
        "timezone": TIMEZONE,
        "timeformat": "iso8601",
        "precipitation_unit": "mm",
        "cell_selection": "nearest",
        "elevation": "nan",
    }
    url = API_ENDPOINT + "?" + urlencode(parameters)
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "R-ACCESS-WFEO-Rainfall-Context/1.0",
        },
    )
    try:
        with urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
            status = int(response.status)
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Open-Meteo request failed for {location['sample_id']}: "
            f"HTTP {exc.code}: {body[:1500]}"
        ) from exc
    except URLError as exc:
        raise RuntimeError(
            f"Open-Meteo request failed for {location['sample_id']}: {exc}"
        ) from exc

    if payload.get("error"):
        raise RuntimeError(
            f"Open-Meteo returned an error for {location['sample_id']}: "
            f"{payload.get('reason')}"
        )
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict) or not hourly.get("time"):
        raise ValueError(
            f"Open-Meteo returned no hourly rainfall for {location['sample_id']}."
        )

    return {
        "sample_location": location,
        "http_status": status,
        "request_parameters": parameters,
        "request_url": url,
        "returned_grid_cell": {
            "latitude": payload.get("latitude"),
            "longitude": payload.get("longitude"),
            "elevation_m": payload.get("elevation"),
        },
        "timezone": payload.get("timezone"),
        "utc_offset_seconds": payload.get("utc_offset_seconds"),
        "generationtime_ms": payload.get("generationtime_ms"),
        "hourly_units": payload.get("hourly_units"),
        "hourly": hourly,
        "daily_totals": daily_totals(hourly),
    }


def main() -> None:
    locations, boundary_metadata = sample_locations()
    results = {}
    for index, location in enumerate(locations):
        print(f"Fetching ECMWF IFS rainfall context: {location['sample_id']}")
        results[str(location["sample_id"])] = fetch_location(location)
        if index < len(locations) - 1:
            time.sleep(0.5)

    unique_grid_cells = {
        (
            result["returned_grid_cell"]["latitude"],
            result["returned_grid_cell"]["longitude"],
        )
        for result in results.values()
    }
    output = {
        "study_id": "savar",
        "event_id": "SAV-FLOOD-2023-001",
        "event_date": "2023-10-06",
        "provider": "Open-Meteo Historical Weather API",
        "model": MODEL,
        "model_resolution": "approximately 9 km",
        "temporal_resolution": "hourly",
        "period_local": {
            "start_date": START_DATE,
            "end_date": END_DATE,
            "timezone": TIMEZONE,
        },
        "retrieved_utc": datetime.now(UTC).isoformat(),
        "boundary": boundary_metadata,
        "unique_returned_model_grid_cell_count": len(unique_grid_cells),
        "locations": results,
        "interpretation": [
            "ECMWF IFS historical model output is regional model/reanalysis context, not a Savar rain-gauge observation.",
            "The model grid is approximately 9 km and may represent most or all of the project circle with only one grid cell.",
            "The returned grid-cell coordinates are recorded; requested point coordinates are not treated as independent observed gauges.",
            "Do not use these values as design rainfall, a local intensity-duration-frequency curve, or a substitute for BMD/BWDB station data.",
            "Open-Meteo historical data combines observations and model-based reconstruction; it can differ from nearby gauge totals.",
            "Daily totals are sums of returned hourly values in Asia/Dhaka local time; they are not asserted to match the BMD accumulation windows unless the hourly interval convention is verified.",
        ],
        "licence_and_attribution": {
            "api_licence": "CC BY 4.0",
            "attribution": "Weather data by Open-Meteo.com; ECMWF IFS model data.",
            "terms": "Non-commercial API use; check current Open-Meteo terms before redistribution or commercial use.",
        },
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({
        "output": str(OUTPUT_PATH.relative_to(ROOT)),
        "unique_model_grid_cells": len(unique_grid_cells),
        "sample_points": len(results),
        "model": MODEL,
    }, indent=2))


if __name__ == "__main__":
    main()
