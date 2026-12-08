"""Dataset catalog discovery and serving for local boundary and processed study outputs.

Discovers study areas from ``data/boundaries/boundary_metadata.json``, prevents path
traversal from metadata entries, and validates each domain's JSON, GeoJSON, CSV, and
GeoTIFF files without loading full rasters into memory or mislabelling malformed files
as missing or observed flood events.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import rasterio
from rasterio.errors import RasterioError
from shapely.geometry import shape

from app.core.evidence import DataOrigin, EvidenceClass
from app.core.geometry import check_study_area, metric_crs_for_geometry, polygon_area_km2

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = REPO_ROOT / "data"
LOCAL_RUN_ID = "local-processed"
_ID_RE = re.compile(r"^[a-z0-9_]+$")

DOMAIN_NAMES: tuple[str, ...] = (
    "boundary",
    "terrain",
    "hydrology",
    "transport_network",
    "essential_facilities",
    "susceptibility_indicators",
    "road_exposure",
    "network_resilience",
    "healthcare_accessibility",
)

LAYER_SPECS: dict[str, dict[str, str]] = {
    "study-area": {
        "label": "Study-area boundary",
        "evidence_class": EvidenceClass.CONTEXT.value,
        "data_kind": "boundary_polygon",
        "note": (
            "Candidate circular study boundary in EPSG:4326; "
            "status is tracked in boundary_metadata.json."
        ),
    },
    "roads": {
        "label": "Road network",
        "evidence_class": EvidenceClass.CONTEXT.value,
        "data_kind": "osm_road_network",
        "note": (
            "OpenStreetMap road segments match the configured network used for disruption "
            "recomputation: Savar uses its study-area enriched graph and Bhayli uses its "
            "2 km context-buffer graph (ODbL 1.0). Road presence does not establish flood "
            "exposure or passability."
        ),
    },
    "intersections": {
        "label": "Road network nodes",
        "evidence_class": EvidenceClass.CONTEXT.value,
        "data_kind": "osm_road_nodes",
        "note": (
            "OpenStreetMap road network nodes inside the study boundary "
            "(all mapped network vertices, not exclusively 3+ way intersections)."
        ),
    },
    "facilities": {
        "label": "Essential facilities",
        "evidence_class": EvidenceClass.CONTEXT.value,
        "data_kind": "osm_facilities",
        "note": (
            "OpenStreetMap-mapped healthcare facilities inside the study boundary. "
            "Counts reflect mapped OSM features, not a complete clinical register."
        ),
    },
    "waterways": {
        "label": "Mapped waterways",
        "evidence_class": EvidenceClass.CONTEXT.value,
        "data_kind": "osm_hydrology_lines",
        "note": (
            "Clipped OSM linear waterways. Absence of a mapped drain does not establish "
            "absence of a physical drain; not an observed flood extent."
        ),
    },
    "waterbodies": {
        "label": "Mapped waterbodies",
        "evidence_class": EvidenceClass.CONTEXT.value,
        "data_kind": "osm_hydrology_polygons",
        "note": (
            "Clipped OSM mapped waterbodies (lakes, ponds, wetlands, river polygons). "
            "Not an observed flood extent."
        ),
    },
    "flow-sensitive-10ha": {
        "label": "Conditioning-sensitive flow-concentration corridors (10 ha)",
        "evidence_class": EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY.value,
        "data_kind": "terrain_hydrology_screening_polygon",
        "note": (
            "D8 flow-accumulation corridor that changes under DEM depression-conditioning "
            "scenarios. It is a screening proxy, not a flood extent or depth prediction."
        ),
    },
    "flow-stable-10ha": {
        "label": "Conditioning-stable flow-concentration corridors (10 ha)",
        "evidence_class": EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY.value,
        "data_kind": "terrain_hydrology_screening_polygon",
        "note": (
            "D8 flow-accumulation corridor retained across the tested DEM conditioning "
            "scenarios. It is a screening proxy, not a flood extent or depth prediction."
        ),
    },
    "flow-sensitive-100ha": {
        "label": "Conditioning-sensitive flow-concentration corridors (100 ha)",
        "evidence_class": EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY.value,
        "data_kind": "terrain_hydrology_screening_polygon",
        "note": (
            "Broader D8 flow-accumulation corridor that changes under DEM depression-conditioning "
            "scenarios. It is a screening proxy, not a flood extent or depth prediction."
        ),
    },
    "flow-stable-100ha": {
        "label": "Conditioning-stable flow-concentration corridors (100 ha)",
        "evidence_class": EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY.value,
        "data_kind": "terrain_hydrology_screening_polygon",
        "note": (
            "Broader D8 flow-accumulation corridor retained across the tested DEM conditioning "
            "scenarios. It is a screening proxy, not a flood extent or depth prediction."
        ),
    },
    "roads-flow-sensitive-10ha": {
        "label": "Road segments intersecting sensitive flow corridors (10 ha)",
        "evidence_class": EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY.value,
        "data_kind": "road_hydrology_screening_intersections",
        "note": (
            "Mapped road segments intersecting conditioning-sensitive D8 flow corridors. "
            "These are investigation candidates, not confirmed flooded or impassable roads."
        ),
    },
    "roads-flow-stable-10ha": {
        "label": "Road segments intersecting stable flow corridors (10 ha)",
        "evidence_class": EvidenceClass.ENVIRONMENTAL_SUSCEPTIBILITY.value,
        "data_kind": "road_hydrology_screening_intersections",
        "note": (
            "Mapped road segments intersecting D8 flow corridors retained across tested "
            "conditioning scenarios. These are investigation candidates, not confirmed "
            "flooded roads."
        ),
    },
}


class DatasetCatalogError(Exception):
    """Base error for dataset catalog lookup."""


class StudyNotFoundError(DatasetCatalogError):
    """Requested study area or run_id was not found."""


class LayerNotFoundError(DatasetCatalogError):
    """Requested layer_id is not a recognized layer name."""


class LayerUnavailableError(DatasetCatalogError):
    """Requested layer is recognized but not processed/available for this study area."""


class LayerMalformedError(DatasetCatalogError):
    """Requested layer exists on disk but failed structural or readability validation."""


@dataclass(frozen=True)
class _FileValidation:
    status: str  # "ok" | "empty" | "missing" | "malformed"
    data: dict[str, Any] | None = None
    feature_count: int | None = None
    error: str | None = None


@dataclass(frozen=True)
class _ValidatedBoundary:
    metric_crs: str
    area_km2: float
    bbox_wsen: list[float]
    rep_lat_lng: list[float]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class _StudyContext:
    study_id: str
    name: str
    country: str
    metric_crs: str
    center_lat_lng: list[float]
    bbox_wsen: list[float]
    study_area_km2: float
    boundary_status: str
    boundary_path: Path
    processed_dir: Path
    domain_availability: dict[str, bool]
    domain_integrity: dict[str, str]
    file_integrity: dict[str, str]
    layer_paths: dict[str, Path]
    layer_integrity: dict[str, str]
    layer_feature_counts: dict[str, int]
    unavailable_layers: dict[str, str]
    malformed_layers: dict[str, str]
    integrity_errors: list[str]
    retrieved_utc: str | None
    integrity_status: str
    warnings: list[str]


def _resolve_within(base_dir: Path, relative_path: str) -> Path | None:
    """Resolve ``relative_path`` strictly inside ``base_dir``; return None on traversal."""
    if not relative_path or "\x00" in relative_path:
        return None
    candidate = Path(relative_path)
    if candidate.is_absolute() or ".." in candidate.parts:
        return None
    try:
        base_resolved = base_dir.resolve()
        target_resolved = (base_resolved / candidate).resolve()
    except OSError:
        return None
    if not target_resolved.is_relative_to(base_resolved):
        return None
    return target_resolved


def _extract_country(name: str) -> str:
    parts = [part.strip() for part in name.split(",") if part.strip()]
    return parts[-1] if len(parts) > 1 else "Unknown"


def _extract_polygon_geometry(geojson_obj: dict[str, Any]) -> dict[str, Any] | None:
    obj_type = geojson_obj.get("type")
    if obj_type == "FeatureCollection":
        features = geojson_obj.get("features")
        if not isinstance(features, list) or len(features) != 1:
            return None
        feat = features[0]
        if not isinstance(feat, dict):
            return None
        geom = feat.get("geometry")
        return geom if isinstance(geom, dict) else None
    if obj_type == "Feature":
        geom = geojson_obj.get("geometry")
        return geom if isinstance(geom, dict) else None
    if obj_type == "Polygon":
        return geojson_obj
    return None


def _is_git_lfs_pointer(path: Path) -> bool:
    """Return True when checkout contains an LFS pointer instead of the hydrated asset."""
    try:
        with path.open("rb") as stream:
            return stream.read(128).startswith(b"version https://git-lfs.github.com/spec/v1")
    except OSError:
        return False


def _validate_json_file(path: Path, label: str) -> _FileValidation:
    if not path.is_file() or _is_git_lfs_pointer(path):
        return _FileValidation(status="missing")
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, ValueError):
        return _FileValidation(status="malformed", error=f"{label} is not valid UTF-8 JSON.")
    if not isinstance(data, dict):
        return _FileValidation(status="malformed", error=f"{label} root must be a JSON object.")
    return _FileValidation(status="ok", data=data)


def _is_valid_geojson_feature(feat: Any) -> bool:
    if not isinstance(feat, dict) or feat.get("type") != "Feature":
        return False
    if "geometry" not in feat:
        return False
    geom = feat["geometry"]
    if geom is not None:
        if not isinstance(geom, dict) or not isinstance(geom.get("type"), str):
            return False
        if geom["type"] == "GeometryCollection":
            if not isinstance(geom.get("geometries"), list):
                return False
        elif "coordinates" not in geom:
            return False
    props = feat.get("properties")
    if props is not None and not isinstance(props, dict):
        return False
    return True


def _validate_geojson_file(path: Path, label: str) -> _FileValidation:
    json_check = _validate_json_file(path, label)
    if json_check.status != "ok" or json_check.data is None:
        return json_check

    data = json_check.data
    if data.get("type") != "FeatureCollection":
        return _FileValidation(
            status="malformed",
            error=f"{label} must be a GeoJSON FeatureCollection.",
        )
    features = data.get("features")
    if not isinstance(features, list):
        return _FileValidation(
            status="malformed",
            error=f"{label} must contain a features array.",
        )
    for idx, feat in enumerate(features):
        if not _is_valid_geojson_feature(feat):
            return _FileValidation(
                status="malformed",
                error=f"{label} contains an invalid GeoJSON feature at index {idx}.",
            )
    status = "empty" if len(features) == 0 else "ok"
    return _FileValidation(status=status, data=data, feature_count=len(features))


def _validate_csv_file(path: Path, label: str) -> _FileValidation:
    if not path.is_file() or _is_git_lfs_pointer(path):
        return _FileValidation(status="missing")
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            if not header or not any(cell.strip() for cell in header):
                return _FileValidation(
                    status="malformed",
                    error=f"{label} has no readable CSV header row.",
                )
            first_row = next(reader, None)
    except (OSError, UnicodeDecodeError, csv.Error):
        return _FileValidation(status="malformed", error=f"{label} is not a readable CSV file.")
    status = "empty" if first_row is None else "ok"
    return _FileValidation(status=status)


def _validate_geotiff_file(path: Path, label: str) -> _FileValidation:
    if not path.is_file() or _is_git_lfs_pointer(path):
        return _FileValidation(status="missing")
    try:
        with rasterio.open(path) as ds:
            if ds.width <= 0 or ds.height <= 0 or ds.count < 1:
                return _FileValidation(
                    status="malformed",
                    error=f"{label} has invalid raster dimensions or band count.",
                )
            if ds.crs is None or not ds.dtypes:
                return _FileValidation(
                    status="malformed",
                    error=f"{label} is missing raster CRS or dtype metadata.",
                )
    except (RasterioError, OSError, ValueError):
        return _FileValidation(
            status="malformed",
            error=f"{label} is not a readable GeoTIFF raster.",
        )
    return _FileValidation(status="ok")


@lru_cache(maxsize=32)
def _validate_boundary_cached(
    resolved_path_str: str, mtime_ns: int, size: int, requested_crs: str | None
) -> tuple[_ValidatedBoundary | None, str | None]:
    del mtime_ns, size  # cache key invalidators
    path = Path(resolved_path_str)
    geo_check = _validate_geojson_file(path, "Boundary GeoJSON")
    if geo_check.status == "missing":
        return None, "boundary file is missing"
    if geo_check.status == "malformed" or geo_check.data is None:
        return None, geo_check.error or "boundary file is malformed"

    geom_dict = _extract_polygon_geometry(geo_check.data)
    if geom_dict is None:
        return None, "boundary file has no single Polygon geometry"

    check = check_study_area(geom_dict)
    if not check.is_valid or check.area_km2 is None:
        return None, "; ".join(check.errors) or "invalid boundary geometry"

    shapely_geom = shape(geom_dict)
    minx, miny, maxx, maxy = shapely_geom.bounds
    metric_crs = requested_crs or metric_crs_for_geometry(shapely_geom)
    area_km2 = polygon_area_km2(shapely_geom, metric_crs)
    rep = shapely_geom.representative_point()

    return (
        _ValidatedBoundary(
            metric_crs=metric_crs,
            area_km2=round(area_km2, 4),
            bbox_wsen=[float(minx), float(miny), float(maxx), float(maxy)],
            rep_lat_lng=[float(rep.y), float(rep.x)],
            warnings=tuple(check.warnings),
        ),
        None,
    )


def _aggregate_domain_status(statuses: list[str]) -> str:
    if any(s == "malformed" for s in statuses):
        return "malformed"
    if any(s == "missing" for s in statuses):
        return "missing"
    if any(s == "empty" for s in statuses):
        return "empty"
    return "ok"


def _evaluate_study_context(
    entry: dict[str, Any],
    *,
    boundaries_dir: Path,
    processed_root: Path,
    default_status: str,
) -> tuple[_StudyContext | None, dict[str, str] | None]:
    study_id = str(entry.get("id") or "").strip()
    filename = str(entry.get("file") or "").strip()
    if not study_id or not filename:
        return None, {"file": Path(filename).name or "unknown", "reason": "missing id or file"}
    if not _ID_RE.match(study_id):
        return None, {
            "file": Path(filename).name or "unknown",
            "reason": "invalid study id in boundary_metadata.json",
        }

    boundary_path = _resolve_within(boundaries_dir, filename)
    if boundary_path is None:
        return None, {
            "file": Path(filename).name or "invalid",
            "reason": f"invalid boundary path for '{study_id}' in boundary_metadata.json",
        }

    processed_dir = _resolve_within(processed_root, study_id)
    if processed_dir is None:
        return None, {
            "file": boundary_path.name,
            "reason": f"invalid processed directory path for '{study_id}'",
        }

    if not boundary_path.is_file():
        return None, {
            "file": boundary_path.name,
            "reason": f"boundary file missing for '{study_id}'",
        }

    try:
        st = boundary_path.stat()
    except OSError:
        return None, {
            "file": boundary_path.name,
            "reason": f"boundary file unreadable for '{study_id}'",
        }

    req_crs = str(entry["crs"]) if entry.get("crs") else None
    validated_boundary, boundary_err = _validate_boundary_cached(
        str(boundary_path), st.st_mtime_ns, st.st_size, req_crs
    )
    if validated_boundary is None:
        return None, {
            "file": boundary_path.name,
            "reason": f"{boundary_err} for '{study_id}'",
        }

    name = str(entry.get("name") or study_id)
    country = str(entry.get("country") or _extract_country(name))
    center_raw = entry.get("center")
    if (
        isinstance(center_raw, list)
        and len(center_raw) == 2
        and all(isinstance(v, (int, float)) for v in center_raw)
    ):
        center_lat_lng = [float(center_raw[1]), float(center_raw[0])]
    else:
        center_lat_lng = validated_boundary.rep_lat_lng

    terrain_dir = processed_dir / "terrain"
    hydro_dir = processed_dir / "hydrology"
    net_dir = processed_dir / "transport_network"
    fac_dir = processed_dir / "essential_facilities"
    susc_dir = processed_dir / "susceptibility_indicators"
    exp_dir = processed_dir / "road_exposure"
    res_dir = processed_dir / "network_resilience"
    acc_dir = processed_dir / "healthcare_accessibility"

    # Validate each domain's artifacts structurally
    dem_chk = _validate_geotiff_file(terrain_dir / "dem_30m.tif", "Terrain DEM raster")
    slope_chk = _validate_geotiff_file(terrain_dir / "slope_degrees.tif", "Terrain slope raster")

    waterways_chk = _validate_geojson_file(hydro_dir / "waterways.geojson", "Waterways layer")
    waterbodies_chk = _validate_geojson_file(hydro_dir / "waterbodies.geojson", "Waterbodies layer")
    hydro_sum_chk = _validate_json_file(hydro_dir / "hydrology_summary.json", "Hydrology summary")

    robustness_dir = processed_dir / "hydrology_robustness"
    flow_sensitive_10_chk = _validate_geojson_file(
        robustness_dir / "sensitive_10ha.geojson", "Conditioning-sensitive 10 ha flow corridors"
    )
    flow_stable_10_chk = _validate_geojson_file(
        robustness_dir / "stable_10ha.geojson", "Conditioning-stable 10 ha flow corridors"
    )
    flow_sensitive_100_chk = _validate_geojson_file(
        robustness_dir / "sensitive_100ha.geojson", "Conditioning-sensitive 100 ha flow corridors"
    )
    flow_stable_100_chk = _validate_geojson_file(
        robustness_dir / "stable_100ha.geojson", "Conditioning-stable 100 ha flow corridors"
    )
    roads_flow_sensitive_10_chk = _validate_geojson_file(
        robustness_dir / "transport_evidence" / "roads_sensitive_10ha.geojson",
        "Road intersections with conditioning-sensitive 10 ha flow corridors",
    )
    roads_flow_stable_10_chk = _validate_geojson_file(
        robustness_dir / "transport_evidence" / "roads_stable_10ha.geojson",
        "Road intersections with conditioning-stable 10 ha flow corridors",
    )

    roads_buffer_path = net_dir / f"{study_id}_roads_buffer_2km.geojson"
    if study_id == "savar":
        roads_layer_path = data_dir / "processed/transport_network/savar_roads_enriched.geojson"
    else:
        roads_layer_path = (
            roads_buffer_path
            if roads_buffer_path.is_file()
            else net_dir / f"{study_id}_roads.geojson"
        )
    roads_chk = _validate_geojson_file(
        roads_layer_path, "Road network used by the configured disruption scenario"
    )
    nodes_chk = _validate_geojson_file(
        net_dir / f"{study_id}_road_nodes.geojson", "Road nodes layer"
    )
    road_inv_chk = _validate_json_file(
        net_dir / f"{study_id}_road_inventory.json", "Road inventory summary"
    )

    fac_chk = _validate_geojson_file(
        fac_dir / f"{study_id}_healthcare_facilities.geojson", "Facilities layer"
    )

    susc_sum_chk = _validate_json_file(
        susc_dir / f"{study_id}_terrain_indicator_summary.json", "Terrain indicator summary"
    )
    susc_rel_chk = _validate_geotiff_file(
        susc_dir / "relative_elevation_proxy.tif", "Relative elevation proxy raster"
    )
    susc_slope_chk = _validate_geotiff_file(
        susc_dir / "slope_degrees.tif", "Susceptibility slope raster"
    )
    susc_water_chk = _validate_geotiff_file(
        susc_dir / "distance_to_mapped_water.tif", "Distance-to-water raster"
    )

    exp_sum_chk = _validate_json_file(
        exp_dir / f"{study_id}_road_exposure_summary.json", "Road exposure summary"
    )
    exp_rel_csv = _validate_csv_file(
        exp_dir / "relative_elevation_road_exposure.csv", "Relative elevation exposure CSV"
    )
    exp_slp_csv = _validate_csv_file(exp_dir / "slope_road_exposure.csv", "Slope exposure CSV")
    exp_wat_csv = _validate_csv_file(
        exp_dir / "distance_to_mapped_water_road_exposure.csv", "Water-distance exposure CSV"
    )

    res_sum_chk = _validate_json_file(
        res_dir / f"{study_id}_network_resilience_summary.json", "Network resilience summary"
    )
    res_csv_chk = _validate_csv_file(
        res_dir / f"{study_id}_network_scenario_results.csv", "Network scenario CSV"
    )

    acc_sum_chk = _validate_json_file(
        acc_dir / f"{study_id}_healthcare_accessibility_summary.json",
        "Healthcare accessibility summary",
    )
    acc_csv_chk = _validate_csv_file(
        acc_dir / f"{study_id}_healthcare_scenario_accessibility.csv",
        "Healthcare accessibility CSV",
    )

    checks_by_domain: dict[str, dict[str, _FileValidation]] = {
        "boundary": {boundary_path.name: _FileValidation(status="ok")},
        "terrain": {"dem_30m.tif": dem_chk, "slope_degrees.tif": slope_chk},
        "hydrology": {
            "waterways.geojson": waterways_chk,
            "waterbodies.geojson": waterbodies_chk,
            "hydrology_summary.json": hydro_sum_chk,
        },
        "transport_network": {
            f"{study_id}_roads.geojson": roads_chk,
            f"{study_id}_road_nodes.geojson": nodes_chk,
            f"{study_id}_road_inventory.json": road_inv_chk,
        },
        "essential_facilities": {
            f"{study_id}_healthcare_facilities.geojson": fac_chk,
        },
        "susceptibility_indicators": {
            f"{study_id}_terrain_indicator_summary.json": susc_sum_chk,
            "relative_elevation_proxy.tif": susc_rel_chk,
            "slope_degrees.tif": susc_slope_chk,
            "distance_to_mapped_water.tif": susc_water_chk,
        },
        "road_exposure": {
            f"{study_id}_road_exposure_summary.json": exp_sum_chk,
            "relative_elevation_road_exposure.csv": exp_rel_csv,
            "slope_road_exposure.csv": exp_slp_csv,
            "distance_to_mapped_water_road_exposure.csv": exp_wat_csv,
        },
        "network_resilience": {
            f"{study_id}_network_resilience_summary.json": res_sum_chk,
            f"{study_id}_network_scenario_results.csv": res_csv_chk,
        },
        "healthcare_accessibility": {
            f"{study_id}_healthcare_accessibility_summary.json": acc_sum_chk,
            f"{study_id}_healthcare_scenario_accessibility.csv": acc_csv_chk,
        },
    }

    domain_integrity: dict[str, str] = {}
    domain_availability: dict[str, bool] = {}
    file_integrity: dict[str, str] = {}
    integrity_errors: list[str] = []

    for dom in DOMAIN_NAMES:
        fchecks = checks_by_domain[dom]
        statuses = []
        for fname, fchk in fchecks.items():
            file_integrity[f"{dom}/{fname}"] = fchk.status
            statuses.append(fchk.status)
            if fchk.status == "malformed" and fchk.error:
                integrity_errors.append(f"{dom} ({fname}): {fchk.error}")
        dom_status = _aggregate_domain_status(statuses)
        domain_integrity[dom] = dom_status
        domain_availability[dom] = dom_status in ("ok", "empty")

    layer_candidates: dict[str, tuple[Path, _FileValidation, str]] = {
        "study-area": (
            boundary_path,
            _FileValidation(status="ok", feature_count=1),
            f"Boundary GeoJSON is missing for '{study_id}'.",
        ),
        "roads": (
            roads_layer_path,
            roads_chk,
            f"Transport network road edges have not been processed for '{study_id}' yet.",
        ),
        "intersections": (
            net_dir / f"{study_id}_road_nodes.geojson",
            nodes_chk,
            f"Transport network road nodes have not been processed for '{study_id}' yet.",
        ),
        "facilities": (
            fac_dir / f"{study_id}_healthcare_facilities.geojson",
            fac_chk,
            f"Essential healthcare facilities have not been processed for '{study_id}' yet.",
        ),
        "waterways": (
            hydro_dir / "waterways.geojson",
            waterways_chk,
            f"Hydrology waterways layer has not been processed for '{study_id}' yet.",
        ),
        "waterbodies": (
            hydro_dir / "waterbodies.geojson",
            waterbodies_chk,
            f"Hydrology waterbodies layer has not been processed for '{study_id}' yet.",
        ),
        "flow-sensitive-10ha": (
            robustness_dir / "sensitive_10ha.geojson",
            flow_sensitive_10_chk,
            "Conditioning-sensitive 10 ha flow-corridor screening is not available.",
        ),
        "flow-stable-10ha": (
            robustness_dir / "stable_10ha.geojson",
            flow_stable_10_chk,
            "Conditioning-stable 10 ha flow-corridor screening is not available.",
        ),
        "flow-sensitive-100ha": (
            robustness_dir / "sensitive_100ha.geojson",
            flow_sensitive_100_chk,
            "Conditioning-sensitive 100 ha flow-corridor screening is not available.",
        ),
        "flow-stable-100ha": (
            robustness_dir / "stable_100ha.geojson",
            flow_stable_100_chk,
            "Conditioning-stable 100 ha flow-corridor screening is not available.",
        ),
        "roads-flow-sensitive-10ha": (
            robustness_dir / "transport_evidence" / "roads_sensitive_10ha.geojson",
            roads_flow_sensitive_10_chk,
            "Road intersections with sensitive 10 ha flow corridors are not available.",
        ),
        "roads-flow-stable-10ha": (
            robustness_dir / "transport_evidence" / "roads_stable_10ha.geojson",
            roads_flow_stable_10_chk,
            "Road intersections with stable 10 ha flow corridors are not available.",
        ),
    }

    layer_paths: dict[str, Path] = {}
    layer_integrity: dict[str, str] = {}
    layer_feature_counts: dict[str, int] = {}
    unavailable_layers: dict[str, str] = {}
    malformed_layers: dict[str, str] = {}

    for layer_id, (lpath, lchk, missing_msg) in layer_candidates.items():
        layer_integrity[layer_id] = lchk.status
        if lchk.status in ("ok", "empty"):
            layer_paths[layer_id] = lpath
            if lchk.feature_count is not None:
                layer_feature_counts[layer_id] = lchk.feature_count
        elif lchk.status == "malformed":
            malformed_layers[layer_id] = lchk.error or f"Layer '{layer_id}' is malformed."
        else:
            unavailable_layers[layer_id] = missing_msg

    hydro_summary = hydro_sum_chk.data
    retrieved_utc = (
        str(hydro_summary["retrieved_or_processed_utc"])
        if hydro_summary and hydro_summary.get("retrieved_or_processed_utc")
        else None
    )

    warnings: list[str] = list(validated_boundary.warnings)
    if default_status != "approved":
        warnings.append(f"Boundary status: {default_status.replace('_', ' ')}.")
    missing_domains = [d for d, st_val in domain_integrity.items() if st_val == "missing"]
    if missing_domains:
        warnings.append(f"Not yet processed for {name}: {', '.join(missing_domains)}.")
    warnings.extend(integrity_errors)

    if integrity_errors:
        integrity_status = "malformed"
    elif missing_domains:
        integrity_status = "partial"
    else:
        integrity_status = "ok"

    ctx = _StudyContext(
        study_id=study_id,
        name=name,
        country=country,
        metric_crs=validated_boundary.metric_crs,
        center_lat_lng=center_lat_lng,
        bbox_wsen=validated_boundary.bbox_wsen,
        study_area_km2=validated_boundary.area_km2,
        boundary_status=default_status,
        boundary_path=boundary_path,
        processed_dir=processed_dir,
        domain_availability=domain_availability,
        domain_integrity=domain_integrity,
        file_integrity=file_integrity,
        layer_paths=layer_paths,
        layer_integrity=layer_integrity,
        layer_feature_counts=layer_feature_counts,
        unavailable_layers=unavailable_layers,
        malformed_layers=malformed_layers,
        integrity_errors=integrity_errors,
        retrieved_utc=retrieved_utc,
        integrity_status=integrity_status,
        warnings=warnings,
    )
    return ctx, None


def _read_metadata(
    data_dir: Path,
) -> tuple[dict[str, Any] | None, list[dict[str, str]], str | None]:
    boundaries_dir = Path(data_dir) / "boundaries"
    meta_path = boundaries_dir / "boundary_metadata.json"
    if not meta_path.is_file():
        return (
            None,
            [],
            "Boundary metadata file (boundary_metadata.json) was not found.",
        )
    meta_check = _validate_json_file(meta_path, "boundary_metadata.json")
    if meta_check.status != "ok" or meta_check.data is None:
        return (
            None,
            [{"file": "boundary_metadata.json", "reason": meta_check.error or "invalid JSON"}],
            "boundary_metadata.json could not be parsed.",
        )
    studies = meta_check.data.get("studies")
    if not isinstance(studies, list) or not studies:
        return None, [], "No studies are registered in boundary_metadata.json."
    return meta_check.data, [], None


def _scan_contexts(
    data_dir: Path = DEFAULT_DATA_DIR,
) -> tuple[dict[str, _StudyContext], list[dict[str, str]], str | None]:
    meta, skipped, early_hint = _read_metadata(data_dir)
    if meta is None:
        return {}, skipped, early_hint

    boundaries_dir = Path(data_dir) / "boundaries"
    processed_root = Path(data_dir) / "processed"
    default_status = str(meta.get("status") or "candidate_pending_validation_and_visual_review")
    contexts: dict[str, _StudyContext] = {}

    for entry in meta["studies"]:
        if not isinstance(entry, dict):
            skipped.append({"file": "boundary_metadata.json", "reason": "invalid study entry"})
            continue
        ctx, skip_info = _evaluate_study_context(
            entry,
            boundaries_dir=boundaries_dir,
            processed_root=processed_root,
            default_status=default_status,
        )
        if skip_info is not None:
            skipped.append(skip_info)
        elif ctx is not None:
            contexts[ctx.study_id] = ctx

    hint: str | None = None
    if not contexts:
        hint = "No valid study areas were discovered in boundary metadata."
    return contexts, skipped, hint


def _require_context(
    study_id: str,
    data_dir: Path = DEFAULT_DATA_DIR,
    run_id: str | None = None,
) -> _StudyContext:
    if not _ID_RE.match(study_id):
        raise StudyNotFoundError(f"Study area '{study_id}' was not found.")
    if run_id is not None and run_id != LOCAL_RUN_ID:
        raise StudyNotFoundError(f"Run '{run_id}' was not found for study area '{study_id}'.")

    meta, _, _ = _read_metadata(data_dir)
    if meta is None:
        raise StudyNotFoundError(f"Study area '{study_id}' was not found.")

    boundaries_dir = Path(data_dir) / "boundaries"
    processed_root = Path(data_dir) / "processed"
    default_status = str(meta.get("status") or "candidate_pending_validation_and_visual_review")

    for entry in meta["studies"]:
        if isinstance(entry, dict) and str(entry.get("id") or "").strip() == study_id:
            ctx, _ = _evaluate_study_context(
                entry,
                boundaries_dir=boundaries_dir,
                processed_root=processed_root,
                default_status=default_status,
            )
            if ctx is None:
                raise StudyNotFoundError(f"Study area '{study_id}' has no valid boundary.")
            return ctx

    raise StudyNotFoundError(f"Study area '{study_id}' was not found.")


def discover_datasets(data_dir: Path = DEFAULT_DATA_DIR) -> dict[str, Any]:
    """Discover all registered study areas and their local domain/layer integrity."""
    contexts, skipped, hint = _scan_contexts(data_dir)
    datasets: list[dict[str, Any]] = []

    for ctx in contexts.values():
        datasets.append(
            {
                "study_id": ctx.study_id,
                "candidate_id": ctx.study_id,
                "name": ctx.name,
                "country": ctx.country,
                "run_id": LOCAL_RUN_ID,
                "run_ids": [LOCAL_RUN_ID],
                "data_origin": DataOrigin.DERIVED.value,
                "retrieved_utc": ctx.retrieved_utc or "",
                "study_area_km2": ctx.study_area_km2,
                "metric_crs": ctx.metric_crs,
                "center_lat_lng": ctx.center_lat_lng,
                "bbox_wsen": ctx.bbox_wsen,
                "boundary_status": ctx.boundary_status,
                "integrity": ctx.integrity_status,
                "integrity_errors": ctx.integrity_errors,
                "domain_availability": ctx.domain_availability,
                "domain_integrity": ctx.domain_integrity,
                "file_integrity": ctx.file_integrity,
                "available_layers": list(ctx.layer_paths.keys()),
                "layer_integrity": ctx.layer_integrity,
                "layer_feature_counts": ctx.layer_feature_counts,
                "unavailable_layers": ctx.unavailable_layers,
                "malformed_layers": ctx.malformed_layers,
            }
        )

    return {
        "datasets": datasets,
        "skipped_manifests": skipped,
        "hint": hint,
    }


def _facility_category_counts(facilities_path: Path) -> dict[str, int] | None:
    check = _validate_geojson_file(facilities_path, "Facilities layer")
    if check.status not in ("ok", "empty") or check.data is None:
        return None
    counts: dict[str, int] = {}
    for feat in check.data["features"]:
        props = feat.get("properties")
        if not isinstance(props, dict):
            continue
        cat = str(props.get("facility_category") or props.get("category") or "other")
        counts[cat] = counts.get(cat, 0) + 1
    return counts


def get_dataset_summary(
    study_id: str,
    data_dir: Path = DEFAULT_DATA_DIR,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Return real processed summary metrics, domain integrity, and limitations."""
    ctx = _require_context(study_id, data_dir=data_dir, run_id=run_id)
    pdir = ctx.processed_dir

    hydro = _validate_json_file(
        pdir / "hydrology" / "hydrology_summary.json", "Hydrology summary"
    ).data
    road_inv = _validate_json_file(
        pdir / "transport_network" / f"{study_id}_road_inventory.json", "Road inventory summary"
    ).data
    net_res = _validate_json_file(
        pdir / "network_resilience" / f"{study_id}_network_resilience_summary.json",
        "Network resilience summary",
    ).data
    health_acc = _validate_json_file(
        pdir / "healthcare_accessibility" / f"{study_id}_healthcare_accessibility_summary.json",
        "Healthcare accessibility summary",
    ).data

    fac_path = pdir / "essential_facilities" / f"{study_id}_healthcare_facilities.geojson"
    fac_counts = _facility_category_counts(fac_path) if fac_path.is_file() else None

    baseline_conn = (
        net_res.get("scenarios", {}).get("baseline", {}).get("undirected_connectivity", {})
        if net_res
        else {}
    )
    largest_share_pct = baseline_conn.get("largest_component_share_percent")
    largest_share = (
        round(float(largest_share_pct) / 100.0, 5)
        if isinstance(largest_share_pct, (int, float))
        else None
    )

    facilities_total: int | None = None
    if health_acc and isinstance(health_acc.get("facility_count"), int):
        facilities_total = health_acc["facility_count"]
    elif fac_counts is not None:
        facilities_total = sum(fac_counts.values())

    study_counts: dict[str, Any] = {
        "road_segments": road_inv.get("road_edges_intersecting_boundary") if road_inv else None,
        "total_road_length_km": (
            round(float(road_inv["total_road_length_inside_boundary_km"]), 3)
            if road_inv
            and isinstance(road_inv.get("total_road_length_inside_boundary_km"), (int, float))
            else None
        ),
        "intersections": road_inv.get("road_nodes_inside_boundary") if road_inv else None,
        "facilities_total": facilities_total,
        "facilities": fac_counts,
        "connected_components": baseline_conn.get("components") if baseline_conn else None,
        "largest_component_share": largest_share,
        "waterways_count": hydro.get("clipped_waterway_feature_count") if hydro else None,
        "waterbodies_count": hydro.get("clipped_waterbody_feature_count") if hydro else None,
        "waterway_length_km": hydro.get("total_clipped_waterway_length_km") if hydro else None,
    }

    limitations: list[str] = []
    for doc in (road_inv, hydro, net_res, health_acc):
        if doc and isinstance(doc.get("limitations"), list):
            for item in doc["limitations"]:
                text = str(item).strip()
                if text and text not in limitations:
                    limitations.append(text)

    layers_meta: dict[str, dict[str, str]] = {}
    for layer_id in ctx.layer_paths:
        spec = LAYER_SPECS[layer_id]
        layers_meta[layer_id] = {
            "label": spec["label"],
            "note": spec["note"],
            "data_kind": spec["data_kind"],
            "evidence_class": spec["evidence_class"],
        }

    banner: str | None = None
    if ctx.integrity_errors:
        banner = (
            f"Data integrity errors detected for {ctx.name}: "
            "one or more processed files are malformed."
        )
    elif not ctx.domain_availability["transport_network"]:
        banner = (
            f"Partial local dataset for {ctx.name}: boundary, terrain, and hydrology are "
            "processed; road network, facilities, and resilience outputs are not processed yet."
        )
    elif ctx.boundary_status != "approved":
        banner = (
            f"Boundary status for {ctx.name}: {ctx.boundary_status.replace('_', ' ')}. "
            "No observed flood extent is loaded."
        )

    evidence = {
        "flood": (
            "No observed flood extent (e.g. Copernicus GFM / Sentinel-1) is loaded. "
            "Terrain indicators are environmental susceptibility proxies, and any network "
            "closure results on disk are hypothetical stress tests, not observed flood events."
        ),
    }

    return {
        "study_id": ctx.study_id,
        "candidate_id": ctx.study_id,
        "name": ctx.name,
        "country": ctx.country,
        "run_id": LOCAL_RUN_ID,
        "data_origin": DataOrigin.DERIVED.value,
        "boundary_status": ctx.boundary_status,
        "banner": banner,
        "acquisition": {
            "retrieved_utc": ctx.retrieved_utc,
            "osm_source": road_inv.get("source")
            if road_inv
            else (hydro.get("source") if hydro else None),
            "osm_license": (
                road_inv.get("license")
                if road_inv
                else (hydro.get("source_license") if hydro else None)
            ),
        },
        "coverage": {
            "study_area_km2": ctx.study_area_km2,
            "study_bbox_wsen": ctx.bbox_wsen,
            "center_lat_lng": ctx.center_lat_lng,
            "metric_crs": ctx.metric_crs,
        },
        "domain_availability": ctx.domain_availability,
        "domain_integrity": ctx.domain_integrity,
        "file_integrity": ctx.file_integrity,
        "available_layers": list(ctx.layer_paths.keys()),
        "layer_integrity": ctx.layer_integrity,
        "layer_feature_counts": ctx.layer_feature_counts,
        "unavailable_layers": ctx.unavailable_layers,
        "malformed_layers": ctx.malformed_layers,
        "integrity_errors": ctx.integrity_errors,
        "counts": {
            "study_area": study_counts,
        },
        "verification": {
            "status": (
                "error"
                if ctx.integrity_status == "malformed"
                else ("match" if ctx.integrity_status == "ok" else "partial")
            ),
        },
        "integrity": {
            "status": ctx.integrity_status,
        },
        "evidence": evidence,
        "layers": layers_meta,
        "warnings": ctx.warnings,
        "limitations": limitations,
    }


def get_dataset_layer(
    study_id: str,
    layer_id: str,
    data_dir: Path = DEFAULT_DATA_DIR,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Load and return a validated GeoJSON FeatureCollection for an available study layer."""
    ctx = _require_context(study_id, data_dir=data_dir, run_id=run_id)
    if layer_id not in LAYER_SPECS:
        raise LayerNotFoundError(
            f"Unknown layer '{layer_id}'. Supported layers: {sorted(LAYER_SPECS)}."
        )
    if layer_id in ctx.malformed_layers:
        raise LayerMalformedError(ctx.malformed_layers[layer_id])
    path = ctx.layer_paths.get(layer_id)
    if path is None:
        reason = ctx.unavailable_layers.get(
            layer_id, f"Layer '{layer_id}' is not available for '{study_id}'."
        )
        raise LayerUnavailableError(reason)

    geo_check = _validate_geojson_file(path, LAYER_SPECS[layer_id]["label"])
    if geo_check.status == "missing":
        raise LayerUnavailableError(f"Layer '{layer_id}' is not available for '{study_id}'.")
    if geo_check.status == "malformed" or geo_check.data is None:
        raise LayerMalformedError(geo_check.error or f"Layer '{layer_id}' is malformed.")
    return geo_check.data
