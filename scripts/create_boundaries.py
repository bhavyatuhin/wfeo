
import json
import math
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import Point

# Project folders
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "boundaries"
OUTPUT.mkdir(parents=True, exist_ok=True)

# Both study areas will have exactly 14 km² of projected area.
AREA_M2 = 14_000_000
RADIUS_M = math.sqrt(AREA_M2 / math.pi)

STUDIES = [
    {
        "id": "savar",
        "name": "Savar, Bangladesh",
        "longitude": 90.25718,
        "latitude": 23.84713,
        "crs": "EPSG:32646",
        "filename": "savar_study_area.geojson",
    },
    {
        "id": "bhayli",
        "name": "Bhayli, Vadodara, India",
        "longitude": 73.12697,
        "latitude": 22.29052,
        "crs": "EPSG:32643",
        "filename": "bhayli_study_area.geojson",
    },
]

metadata = {
    "method": "Equal-area circular candidate study boundaries",
    "target_area_km2": 14.0,
    "radius_m": round(RADIUS_M, 3),
    "status": "candidate_pending_validation_and_visual_review",
    "studies": [],
}

for study in STUDIES:
    to_projected = Transformer.from_crs(
        "EPSG:4326", study["crs"], always_xy=True
    )
    to_wgs84 = Transformer.from_crs(
        study["crs"], "EPSG:4326", always_xy=True
    )

    x, y = to_projected.transform(
        study["longitude"], study["latitude"]
    )

    circle = Point(x, y).buffer(RADIUS_M, resolution=128)

    coordinates = [
        list(to_wgs84.transform(px, py))
        for px, py in circle.exterior.coords
    ]

    feature = {
        "type": "Feature",
        "properties": {
            "candidate_id": study["id"],
            "study_area": study["name"],
            "center_lon": study["longitude"],
            "center_lat": study["latitude"],
            "target_area_km2": 14.0,
            "radius_m": round(RADIUS_M, 3),
            "construction_crs": study["crs"],
            "boundary_status": "candidate_pending_validation_and_visual_review",
            "boundary_method": "projected_circle",
        },
        "geometry": {
            "type": "Polygon",
            "coordinates": [coordinates],
        },
    }

    geojson = {
        "type": "FeatureCollection",
        "name": f"{study['id']}_study_area",
        "features": [feature],
    }

    output_file = OUTPUT / study["filename"]
    output_file.write_text(
        json.dumps(geojson, indent=2),
        encoding="utf-8",
    )

    metadata["studies"].append({
        "id": study["id"],
        "name": study["name"],
        "center": [
            study["longitude"],
            study["latitude"],
        ],
        "crs": study["crs"],
        "file": study["filename"],
    })

    print(f"Created: {output_file}")
    print(f"  Centre: {study['latitude']}, {study['longitude']}")
    print(f"  Area: 14 km²")
    print(f"  Radius: {RADIUS_M:.2f} metres")
    print()

metadata_file = OUTPUT / "boundary_metadata.json"
metadata_file.write_text(
    json.dumps(metadata, indent=2),
    encoding="utf-8",
)

print("SUCCESS: Both candidate boundary files were generated.")
