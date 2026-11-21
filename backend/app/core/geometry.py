"""Study-area geometry checks.

Conventions (PROJECT_DECISIONS.md D-004): GeoJSON/exchange in EPSG:4326 (lon, lat);
metric computation in EPSG:32646 (WGS 84 / UTM zone 46N, valid for 90E-96E, covers Savar).
"""

from dataclasses import dataclass, field

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.validation import explain_validity

STORAGE_CRS = "EPSG:4326"
METRIC_CRS = "EPSG:32646"
TARGET_AREA_KM2 = (5.0, 15.0)  # inclusive study-area range set by the research brief
UTM46_LON_RANGE = (90.0, 96.0)

_TO_METRIC = Transformer.from_crs(STORAGE_CRS, METRIC_CRS, always_xy=True)


@dataclass(frozen=True)
class StudyAreaCheck:
    is_valid: bool
    area_km2: float | None
    within_target_range: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def polygon_area_km2(geom_wgs84: BaseGeometry) -> float:
    """Planar area in km^2 after projecting a lon/lat geometry to the metric CRS."""

    def _project(coords: np.ndarray) -> np.ndarray:
        x, y = _TO_METRIC.transform(coords[:, 0], coords[:, 1])
        return np.column_stack([x, y])

    projected = shapely.transform(geom_wgs84, _project)
    return projected.area / 1_000_000.0


def check_study_area(geojson_geometry: dict) -> StudyAreaCheck:
    """Validate a GeoJSON (lon, lat) polygon against the study-area brief."""
    try:
        geom = shape(geojson_geometry)
    except Exception as exc:  # shapely raises various types for malformed GeoJSON
        return StudyAreaCheck(False, None, False, errors=[f"unreadable geometry: {exc}"])

    if not isinstance(geom, Polygon):
        return StudyAreaCheck(False, None, False, errors=["geometry must be a single Polygon"])

    min_x, min_y, max_x, max_y = geom.bounds
    if not (-180 <= min_x and max_x <= 180 and -90 <= min_y and max_y <= 90):
        return StudyAreaCheck(
            False,
            None,
            False,
            errors=["coordinates outside lon/lat range; GeoJSON order is [longitude, latitude]"],
        )

    if not geom.is_valid:
        return StudyAreaCheck(
            False, None, False, errors=[f"invalid polygon: {explain_validity(geom)}"]
        )

    warnings: list[str] = []
    if not (UTM46_LON_RANGE[0] <= min_x and max_x <= UTM46_LON_RANGE[1]):
        warnings.append(f"polygon extends outside UTM zone 46N; {METRIC_CRS} distortion increases")

    area = polygon_area_km2(geom)
    lo, hi = TARGET_AREA_KM2
    return StudyAreaCheck(True, area, lo <= area <= hi, warnings=warnings)
