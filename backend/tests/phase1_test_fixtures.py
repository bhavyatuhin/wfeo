"""Shared SYNTHETIC fixtures for Phase 1 tests; never real OSM observations."""

from pyproj import Transformer

# Approximate Savar-area anchor used only to generate deterministic test geometry.
ANCHOR_LON = 90.2640
ANCHOR_LAT = 23.8430
_TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32646", always_xy=True)
_TO_LL = Transformer.from_crs("EPSG:32646", "EPSG:4326", always_xy=True)
_CX, _CY = _TO_UTM.transform(ANCHOR_LON, ANCHOR_LAT)


def square_geojson(side_m: float, *, lon: float = ANCHOR_LON, lat: float = ANCHOR_LAT):
    """Return a square GeoJSON Polygon in lon/lat, centred on a test anchor."""
    cx, cy = _TO_UTM.transform(lon, lat)
    h = side_m / 2.0
    ring = [
        _TO_LL.transform(cx - h, cy - h),
        _TO_LL.transform(cx + h, cy - h),
        _TO_LL.transform(cx + h, cy + h),
        _TO_LL.transform(cx - h, cy + h),
        _TO_LL.transform(cx - h, cy - h),
    ]
    return {"type": "Polygon", "coordinates": [[[float(x), float(y)] for x, y in ring]]}
