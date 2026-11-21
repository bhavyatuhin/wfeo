import pytest
from fastapi.testclient import TestClient
from pyproj import Transformer

from app.main import app

# Coordinate anchor near Savar used ONLY to place synthetic test geometry. Not a study area.
ANCHOR_LON, ANCHOR_LAT = 90.26, 23.85

_TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32646", always_xy=True)
_TO_LONLAT = Transformer.from_crs("EPSG:32646", "EPSG:4326", always_xy=True)


def square_geojson(side_m: float, lon: float = ANCHOR_LON, lat: float = ANCHOR_LAT) -> dict:
    """Synthetic square, exact side length in metres in EPSG:32646, as lon/lat GeoJSON."""
    cx, cy = _TO_UTM.transform(lon, lat)
    h = side_m / 2
    corners_utm = [(cx - h, cy - h), (cx + h, cy - h), (cx + h, cy + h), (cx - h, cy + h)]
    ring = [list(_TO_LONLAT.transform(x, y)) for x, y in corners_utm]
    ring.append(ring[0])
    return {"type": "Polygon", "coordinates": [ring]}


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
