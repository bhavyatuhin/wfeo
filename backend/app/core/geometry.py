"""Study-area geometry checks.

GeoJSON uses EPSG:4326 (longitude, latitude).
Metric calculations use the appropriate local UTM zone.
"""

from dataclasses import dataclass, field

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.validation import explain_validity

STORAGE_CRS = "EPSG:4326"
TARGET_AREA_KM2 = (5.0, 15.0)


@dataclass(frozen=True)
class StudyAreaCheck:
    is_valid: bool
    area_km2: float | None
    within_target_range: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metric_crs: str = "unknown"


def metric_crs_for_geometry(geom: BaseGeometry) -> str:
    centre = geom.representative_point()
    longitude = centre.x
    latitude = centre.y

    if not (-80 <= latitude <= 84):
        raise ValueError("UTM is not suitable outside latitudes 80S to 84N")

    zone = max(1, min(60, int((longitude + 180) // 6) + 1))

    if latitude >= 0:
        return f"EPSG:{32600 + zone}"
    return f"EPSG:{32700 + zone}"


def polygon_area_km2(geom_wgs84: BaseGeometry, metric_crs: str | None = None) -> float:
    if metric_crs is None:
        metric_crs = metric_crs_for_geometry(geom_wgs84)

    transformer = Transformer.from_crs(STORAGE_CRS, metric_crs, always_xy=True)

    def project(coords: np.ndarray) -> np.ndarray:
        x, y = transformer.transform(coords[:, 0], coords[:, 1])
        return np.column_stack([x, y])

    projected = shapely.transform(geom_wgs84, project)
    return projected.area / 1_000_000.0


def check_study_area(geojson_geometry: dict) -> StudyAreaCheck:
    try:
        geom = shape(geojson_geometry)
    except Exception as exc:
        return StudyAreaCheck(
            False,
            None,
            False,
            errors=[f"unreadable geometry: {exc}"],
        )

    if not isinstance(geom, Polygon):
        return StudyAreaCheck(
            False,
            None,
            False,
            errors=["geometry must be a single Polygon"],
        )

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
            False,
            None,
            False,
            errors=[f"invalid polygon: {explain_validity(geom)}"],
        )

    try:
        metric_crs = metric_crs_for_geometry(geom)
        area = polygon_area_km2(geom, metric_crs)
    except Exception as exc:
        return StudyAreaCheck(
            False,
            None,
            False,
            errors=[f"metric area calculation failed: {exc}"],
        )

    zone = int(metric_crs[-2:])
    zone_west = -180 + (zone - 1) * 6
    zone_east = zone_west + 6

    warnings = []
    if min_x < zone_west or max_x > zone_east:
        warnings.append(
            f"polygon extends outside its selected UTM zone; {metric_crs} distortion may increase"
        )

    lo, hi = TARGET_AREA_KM2

    return StudyAreaCheck(
        is_valid=True,
        area_km2=area,
        within_target_range=lo <= area <= hi,
        warnings=warnings,
        metric_crs=metric_crs,
    )
