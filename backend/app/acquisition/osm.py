"""Reproducible OpenStreetMap acquisition for one study polygon (Phase 1, P1-T1).

Acquires, via OSMnx / the public Overpass API:
  * the drivable road network (directed multigraph, simplified, disconnected fragments retained),
  * road intersections (derived from graph nodes),
  * essential facilities (hospital, clinic, school, fire station, police + configurable extras),
and writes road network (GraphML), facilities (GeoJSON), intersections (GeoJSON), a one-row
screening summary (CSV) and a JSON manifest with provenance and SHA-256 hashes.

Rules enforced here (see CLAUDE.md):
  * Real data only. Tests inject a synthetic fetcher; such runs are labelled SYNTHETIC in the
    manifest and are refused if they would write inside the repository's ``data/`` directory.
  * Metric calculations use the study area's locally selected UTM CRS; exchange files use EPSG:4326.
  * Failures are reported, never papered over: no partial manifest is written on failure.

Command line (run from ``backend/``)::

    python -m app.acquisition.osm --polygon area.geojson --candidate-id my_area --buffer-m 500
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import hashlib
import json
import logging
from multiprocessing.synchronize import RLock
import platform
import re
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any, Protocol
import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox
import requests
import shapely
from pyproj import Transformer
from shapely.geometry import Polygon, mapping, shape

from app.core.config import get_settings
from app.core.evidence import DataOrigin, EvidenceClass, Provenance
from app.core.geometry import (
    STORAGE_CRS,
    TARGET_AREA_KM2,
    check_study_area,
    metric_crs_for_geometry,
)
from app.network.metrics import compute_graph_metrics, street_counts, subgraph_within

log = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
REPO_DATA_DIR = REPO_ROOT / "data"
DEFAULT_OUTPUT_ROOT = REPO_DATA_DIR / "raw" / "osm"
DEFAULT_MANIFEST_DIR = REPO_DATA_DIR / "manifests"

MANIFEST_VERSION = 1
SOURCE = {
    "name": "OpenStreetMap",
    "access_route": "Overpass API via OSMnx",
    "licence": "Open Database Licence (ODbL) 1.0",
    "licence_url": "https://www.openstreetmap.org/copyright",
    "attribution": "\u00a9 OpenStreetMap contributors",
}
LIMITATIONS = [
    "OpenStreetMap is crowd-sourced; completeness and tagging vary between areas and over time. "
    "Facility counts are counts of what is MAPPED, not of what exists.",
    "Network type 'drive' excludes service roads, tracks, paths and footways; narrow lanes used "
    "by rickshaws or pedestrians may be missing, so road density can be under-stated.",
    "Result depends on the moment of retrieval; OSM changes continuously. OSMnx does not record "
    "the Overpass data timestamp, so 'retrieved_utc' is the only temporal marker. Responses "
    "may have been served from the local OSMnx cache (see query.cache).",
    "No intersection consolidation is applied; dual carriageways and complex junctions can "
    "inflate intersection counts. Simplification settings are recorded in the manifest.",
    "Connected-component metrics inside the study polygon can over-count fragments that are "
    "joined by roads outside it; buffered_* columns show the same measure with the buffer.",
    "maxspeed percentages measure tag availability only, not correctness.",
    "Flood exposure is NOT assessed here. Screening criteria do not demonstrate that any area "
    "floods (see SCIENTIFIC_METHOD.md section 2).",
]

# --------------------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------------------


class AcquisitionError(Exception):
    """Base class for acquisition failures."""


class InvalidStudyAreaError(AcquisitionError):
    """The study polygon is unreadable, invalid or not a single Polygon."""


class OverpassUnavailableError(AcquisitionError):
    """The Overpass/Nominatim service could not be reached or kept failing."""


class NoDataError(AcquisitionError):
    """The service answered but returned no usable data."""


class SyntheticDataGuardError(AcquisitionError):
    """Synthetic (test) data may never be written into the repository's data/ directory."""


# --------------------------------------------------------------------------------------
# Facility categories
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FacilityCategory:
    """A facility class defined by OSM tag rules: tag key -> accepted values."""

    name: str
    tags: Mapping[str, tuple[str, ...]]

    def matches(self, row: Mapping[str, Any]) -> bool:
        for key, accepted in self.tags.items():
            value = row.get(key)
            if not isinstance(value, str):
                continue
            if any(part.strip() in accepted for part in value.split(";")):
                return True
        return False


# Order = priority: a feature matching several categories is assigned to the first.
DEFAULT_CATEGORIES: tuple[FacilityCategory, ...] = (
    FacilityCategory("hospital", {"amenity": ("hospital",), "healthcare": ("hospital",)}),
    FacilityCategory("clinic", {"amenity": ("clinic",), "healthcare": ("clinic",)}),
    FacilityCategory("fire_station", {"amenity": ("fire_station",)}),
    FacilityCategory("police", {"amenity": ("police",)}),
    FacilityCategory("school", {"amenity": ("school",)}),
)

# Built-in optional categories; enable with --extra-categories or a JSON file.
OPTIONAL_CATEGORIES: dict[str, FacilityCategory] = {
    c.name: c
    for c in (
        FacilityCategory("pharmacy", {"amenity": ("pharmacy",), "healthcare": ("pharmacy",)}),
        FacilityCategory("doctors", {"amenity": ("doctors",), "healthcare": ("doctor",)}),
        FacilityCategory("ambulance_station", {"emergency": ("ambulance_station",)}),
        FacilityCategory("kindergarten", {"amenity": ("kindergarten",)}),
        FacilityCategory("college", {"amenity": ("college",)}),
        FacilityCategory("university", {"amenity": ("university",)}),
    )
}


def build_categories(
    extra: Sequence[str] = (), custom: Mapping[str, Mapping[str, Sequence[str]]] | None = None
) -> tuple[FacilityCategory, ...]:
    """Default categories + named optional ones + custom ``{name: {tag: [values]}}`` definitions."""
    cats = list(DEFAULT_CATEGORIES)
    for name in extra:
        if name not in OPTIONAL_CATEGORIES:
            raise ValueError(
                f"unknown optional facility category {name!r}; "
                f"available: {sorted(OPTIONAL_CATEGORIES)} (or define it in a JSON file)"
            )
        cats.append(OPTIONAL_CATEGORIES[name])
    for name, tags in (custom or {}).items():
        cats.append(FacilityCategory(name, {k: tuple(v) for k, v in tags.items()}))
    names = [c.name for c in cats]
    if len(set(names)) != len(names):
        raise ValueError(f"duplicate facility category names: {names}")
    return tuple(cats)


def overpass_tag_filter(categories: Sequence[FacilityCategory]) -> dict[str, list[str]]:
    """Merged OSMnx ``tags`` filter (values for the same key are OR-ed in one request)."""
    merged: dict[str, set[str]] = {}
    for cat in categories:
        for key, values in cat.tags.items():
            merged.setdefault(key, set()).update(values)
    return {k: sorted(v) for k, v in sorted(merged.items())}


# Attributes preserved on facilities when present; absent tags become null.
FACILITY_ATTRIBUTES = (
    "name",
    "name:en",
    "name:bn",
    "amenity",
    "healthcare",
    "emergency",
    "operator",
    "operator:type",
    "beds",
    "building",
    "opening_hours",
    "addr:full",
    "addr:street",
    "addr:city",
    "phone",
    "website",
    "wikidata",
)

# Way tags kept on road edges (OSMnx defaults plus tags relevant to flood-related access).
EXTRA_WAY_TAGS = ("surface", "layer", "embankment", "cutting", "bridge:structure")


# --------------------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------------------



def _apply(transformer: Transformer, geom: shapely.Geometry) -> shapely.Geometry:
    def fn(coords: np.ndarray) -> np.ndarray:
        x, y = transformer.transform(coords[:, 0], coords[:, 1])
        return np.column_stack([x, y])

    return shapely.transform(geom, fn)


def to_metric(
    geom: shapely.Geometry, metric_crs: str | None = None
) -> shapely.Geometry:
    """Project WGS84 geometry using an explicit or locally selected UTM CRS."""
    if metric_crs is None:
        metric_crs = metric_crs_for_geometry(geom)
    transformer = Transformer.from_crs(STORAGE_CRS, metric_crs, always_xy=True)
    return _apply(transformer, geom)


def to_wgs84(geom: shapely.Geometry, metric_crs: str) -> shapely.Geometry:
    transformer = Transformer.from_crs(metric_crs, STORAGE_CRS, always_xy=True)
    return _apply(transformer, geom)


def buffered_polygon(
    study_wgs84: Polygon, buffer_m: float, metric_crs: str | None = None
) -> Polygon:
    """Buffer by metres in the study area's selected local UTM CRS."""
    if buffer_m < 0:
        raise ValueError("buffer_m must be >= 0")
    if buffer_m == 0:
        return study_wgs84
    if metric_crs is None:
        metric_crs = metric_crs_for_geometry(study_wgs84)
    buffered = to_metric(study_wgs84, metric_crs).buffer(buffer_m, quad_segs=16)
    return to_wgs84(buffered, metric_crs)  # type: ignore[return-value]


def read_geojson_polygon(path: Path) -> dict:
    """Read a GeoJSON Geometry / Feature / single-feature FeatureCollection (UTF-8)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InvalidStudyAreaError(f"cannot read GeoJSON {path}: {exc}") from exc
    if data.get("type") == "FeatureCollection":
        feats = data.get("features", [])
        if len(feats) != 1:
            raise InvalidStudyAreaError("FeatureCollection must contain exactly one feature")
        data = feats[0]
    if data.get("type") == "Feature":
        data = data.get("geometry") or {}
    return data


# --------------------------------------------------------------------------------------
# Fetcher (the only code that talks to the network)
# --------------------------------------------------------------------------------------


class OSMFetcher(Protocol):
    """Source of OSM data. The real implementation is OsmnxFetcher; tests inject synthetic ones."""

    is_real: bool
    name: str

    def fetch_graph(
        self,
        polygon: Polygon,
        *,
        network_type: str,
        simplify: bool,
        retain_all: bool,
        truncate_by_edge: bool,
    ) -> nx.MultiDiGraph: ...

    def fetch_features(
        self, polygon: Polygon, tags: Mapping[str, list[str]]
    ) -> gpd.GeoDataFrame: ...

    def fetch_boundary(self, spec: Mapping[str, Any]) -> gpd.GeoDataFrame: ...

    def describe(self) -> dict[str, Any]: ...


_TRANSIENT_HTTP = {429, 502, 503, 504}
def _guard_overpass_response(
    response: requests.Response,
    *args: Any,
    **kwargs: Any,
) -> requests.Response:
    """Stop OSMnx's unbounded recursive retry on transient Overpass errors."""
    request_url = response.url.split("?", 1)[0].rstrip("/")

    if (
        request_url.endswith("/interpreter")
        and response.status_code in _TRANSIENT_HTTP
    ):
        raise ox._errors.ResponseStatusCodeError(
            f"Overpass returned HTTP status code {response.status_code}"
        )

    return response


def _http_status_from(exc: Exception) -> int | None:
    match = re.search(r"\b([45]\d\d)\b", str(exc))
    return int(match.group(1)) if match else None


class OsmnxFetcher:
    """Real OSM access through OSMnx, with polite settings, retries and clear errors."""

    is_real = True
    name = "osmnx-overpass"

    def __init__(
        self,
        *,
        overpass_url: str | None = None,
        contact: str | None = None,
        cache_folder: Path | None = None,
        use_cache: bool = True,
        timeout_s: int = 180,
        snapshot_date: str | None = None,
        max_attempts: int = 3,
        retry_delay_s: float = 30.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.overpass_url = overpass_url
        self.cache_folder = (
            Path(cache_folder) if cache_folder else DEFAULT_OUTPUT_ROOT.parent / "_osmnx_cache"
        )
        self.use_cache = use_cache
        self.timeout_s = timeout_s
        self.snapshot_date = snapshot_date
        self.max_attempts = max_attempts
        self.retry_delay_s = retry_delay_s
        self._sleep = sleep
        self.user_agent = (
            f"wfeo2027-challenge4-research/0.0.1 (+OSMnx; contact: {contact})"
            if contact
            else "wfeo2027-challenge4-research/0.0.1 (+OSMnx; set OSM_CONTACT to identify yourself)"
        )
        self.attempt_log: list[dict[str, Any]] = []

    # -- configuration -------------------------------------------------------------
    def overpass_settings_string(self) -> str:
        """OSMnx 'overpass_settings'; optional [date:...] pins a historical snapshot."""
        date = f'[date:"{self.snapshot_date}"]' if self.snapshot_date else ""
        return "[out:json][timeout:{timeout}]" + date + "{maxsize}"

    
    @contextlib.contextmanager
    def configured(self) -> Iterator[None]:
        s = ox.settings
        names = (
            "overpass_url",
            "requests_timeout",
            "overpass_rate_limit",
            "use_cache",
            "cache_folder",
            "http_user_agent",
            "http_referer",
            "useful_tags_way",
            "overpass_settings",
            "log_console",
            "requests_kwargs",
        )
        saved = {n: getattr(s, n) for n in names}

        try:
            if self.overpass_url:
                s.overpass_url = self.overpass_url

            s.requests_timeout = self.timeout_s
            s.overpass_rate_limit = True
            s.use_cache = self.use_cache

            self.cache_folder.mkdir(parents=True, exist_ok=True)
            s.cache_folder = str(self.cache_folder)

            s.http_user_agent = self.user_agent
            s.http_referer = self.user_agent

            s.useful_tags_way = sorted(
                set(saved["useful_tags_way"]) | set(EXTRA_WAY_TAGS)
            )

            s.overpass_settings = self.overpass_settings_string()

            request_kwargs = dict(s.requests_kwargs or {})
            hooks = dict(request_kwargs.get("hooks", {}))

            response_hooks = hooks.get("response", [])
            if not isinstance(response_hooks, list):
                response_hooks = [response_hooks]

            hooks["response"] = [
                *response_hooks,
                _guard_overpass_response,
            ]

            request_kwargs["hooks"] = hooks
            s.requests_kwargs = request_kwargs

            s.log_console = False
            yield

        finally:
            for n, v in saved.items():
                setattr(s, n, v)

    def _cache_file_count(self) -> int:
        return (
            sum(1 for _ in self.cache_folder.rglob("*.json")) if self.cache_folder.exists() else 0
        )

    # -- retry + error translation -------------------------------------------------
    def _call(self, label: str, fn: Callable[[], Any], *, service_url: str | None = None) -> Any:
        url = service_url or self.overpass_url or ox.settings.overpass_url
        for attempt in range(1, self.max_attempts + 1):
            started = datetime.now(UTC).isoformat()
            try:
                result = fn()
            except ox._errors.InsufficientResponseError as exc:
                self.attempt_log.append({"call": label, "attempt": attempt, "outcome": "no_data"})
                raise NoDataError(
                    f"{label}: the service returned no matching data ({exc})"
                ) from exc
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
                transient, reason = True, f"{type(exc).__name__}: {exc}"
            except ox._errors.ResponseStatusCodeError as exc:
                status = _http_status_from(exc)
                transient, reason = status in _TRANSIENT_HTTP, f"HTTP {status}: {exc}"
            except AcquisitionError:
                raise
            except Exception as exc:  # unknown: surface with context, never swallow
                raise AcquisitionError(f"{label}: unexpected {type(exc).__name__}: {exc}") from exc
            else:
                self.attempt_log.append(
                    {"call": label, "attempt": attempt, "outcome": "ok", "started_utc": started}
                )
                return result

            self.attempt_log.append(
                {"call": label, "attempt": attempt, "outcome": "failed", "reason": reason}
            )
            if not transient or attempt == self.max_attempts:
                raise OverpassUnavailableError(
                    f"{label} failed after {attempt} attempt(s) against {url}: {reason}. "
                    "Check internet/proxy/firewall access to the service. Public OSM services "
                    "throttle heavy use, so retry later; for Overpass you can set OVERPASS_URL "
                    "to another public instance. Nothing was written."
                )
            delay = self.retry_delay_s * (2 ** (attempt - 1))
            log.warning(
                "%s: %s; retrying in %.0fs (%d/%d)",
                label,
                reason,
                delay,
                attempt,
                self.max_attempts,
            )
            self._sleep(delay)
        raise AssertionError("unreachable")  # pragma: no cover

        # -- OSMFetcher interface ------------------------------------------------------
   
    def fetch_graph(
        self,
        polygon,
        *,
        network_type,
        simplify,
        retain_all,
        truncate_by_edge,
    ):
        with self.configured():
            return self._call(
                "drivable network",
                lambda: ox.graph_from_polygon(
                    polygon,
                    network_type=network_type,
                    simplify=simplify,
                    retain_all=retain_all,
                    truncate_by_edge=truncate_by_edge,
                ),
            )

    def fetch_features(self, polygon, tags):
        with self.configured():
            try:
                return self._call(
                    "facilities",
                    lambda: ox.features_from_polygon(polygon, tags),
                )
            except NoDataError:
                return gpd.GeoDataFrame(geometry=[], crs=STORAGE_CRS)


    def fetch_boundary(self, spec):
        kind = spec.get("type")
        with self.configured():
            if kind == "nominatim":
                return self._call(
                    f"geocoding {spec['query']!r}",
                    lambda: ox.geocode_to_gdf(spec["query"]),
                    service_url=ox.settings.nominatim_url,
                )
            if kind == "osm_relation":
                return self._call(
                    f"geocoding relation {spec['id']}",
                    lambda: ox.geocode_to_gdf(f"R{int(spec['id'])}", by_osmid=True),
                    service_url=ox.settings.nominatim_url,
                )
        raise InvalidStudyAreaError(f"fetcher cannot resolve boundary type {kind!r}")

    def describe(self) -> dict[str, Any]:
        return {
            "fetcher": self.name,
            "overpass_url": self.overpass_url or ox.settings.overpass_url,
            "nominatim_url": ox.settings.nominatim_url,
            "user_agent": self.user_agent,
            "timeout_s": self.timeout_s,
            "overpass_rate_limit": True,
            "max_attempts": self.max_attempts,
            "snapshot_date": self.snapshot_date,
            "attempt_log": self.attempt_log,
        }


# --------------------------------------------------------------------------------------
# Facilities
# --------------------------------------------------------------------------------------

_FACILITY_COLUMNS = (
    "osm_type",
    "osm_id",
    "category",
    *FACILITY_ATTRIBUTES,
    "osm_geometry_type",
    "in_study_area",
    "geometry",
)


def classify_facilities(
    features: gpd.GeoDataFrame,
    categories: Sequence[FacilityCategory],
    study_metric: Polygon,
    metric_crs: str,
) -> tuple[gpd.GeoDataFrame, int]:
    """Assign each OSM feature one category, reduce it to a representative point, flag study-area
    membership, keep whitelisted attributes (missing -> null).

    Returns ``(facilities, n_unclassified_dropped)``.
    """
    empty = gpd.GeoDataFrame(columns=list(_FACILITY_COLUMNS), geometry="geometry", crs=STORAGE_CRS)
    if features is None or len(features) == 0:
        return empty, 0

    df = features.reset_index()
    if features.crs is not None and str(features.crs) != STORAGE_CRS:
        df = df.to_crs(STORAGE_CRS)
    elem_col = next((c for c in ("element", "element_type") if c in df.columns), None)
    id_col = next((c for c in ("id", "osmid") if c in df.columns), None)
    df["osm_type"] = df[elem_col] if elem_col else None
    df["osm_id"] = df[id_col] if id_col else None

    cats: list[str | None] = []
    for _, row in df.iterrows():
        cats.append(next((c.name for c in categories if c.matches(row)), None))
    df["category"] = cats
    dropped = int(df["category"].isna().sum())
    df = df[df["category"].notna()].copy()
    if df.empty:
        return empty, dropped

    df["osm_geometry_type"] = df.geometry.geom_type
    metric_geoms = [to_metric(g, metric_crs) for g in df.geometry]
    points_metric = [g.representative_point() for g in metric_geoms]
    df["in_study_area"] = shapely.contains_xy(
        study_metric, [p.x for p in points_metric], [p.y for p in points_metric]
    )
    df["geometry"] = [to_wgs84(p, metric_crs) for p in points_metric]

    for col in FACILITY_ATTRIBUTES:
        if col not in df.columns:
            df[col] = None
    out = gpd.GeoDataFrame(df[list(_FACILITY_COLUMNS)], geometry="geometry", crs=STORAGE_CRS)
    out = out.drop_duplicates(subset=["osm_type", "osm_id"])
    out = out.sort_values(["category", "osm_type", "osm_id"]).reset_index(drop=True)
    out = out.astype({c: object for c in FACILITY_ATTRIBUTES}).where(out.notna(), None)
    return gpd.GeoDataFrame(out, geometry="geometry", crs=STORAGE_CRS), dropped


# --------------------------------------------------------------------------------------
# Output helpers
# --------------------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_text(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8"))  # explicit UTF-8, LF line endings on every OS


def _geojson_text(gdf: gpd.GeoDataFrame) -> str:
    return gdf.to_json(na="null", drop_id=True, ensure_ascii=False, show_bbox=False) + "\n"


def library_versions() -> dict[str, str]:
    pkgs = [
        "osmnx",
        "networkx",
        "geopandas",
        "shapely",
        "pyproj",
        "pandas",
        "numpy",
        "pyogrio",
        "requests",
    ]
    out = {"python": sys.version.split()[0], "platform": platform.platform()}
    for p in pkgs:
        try:
            out[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            out[p] = "not installed"
    return out


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


# --------------------------------------------------------------------------------------
# Main acquisition
# --------------------------------------------------------------------------------------


@dataclass
class AcquisitionResult:
    run_id: str
    run_dir: Path
    manifest_path: Path
    summary: dict[str, Any]
    files: dict[str, Path]
    warnings: list[str] = field(default_factory=list)


_ID_RE = re.compile(r"^[a-z0-9_]+$")


def acquire_osm(
    study_geojson: dict,
    *,
    candidate_id: str,
    candidate_name: str | None = None,
    boundary_info: Mapping[str, Any] | None = None,
    buffer_m: float = 0.0,
    categories: Sequence[FacilityCategory] = DEFAULT_CATEGORIES,
    network_type: str = "drive",
    simplify: bool = True,
    retain_all: bool = True,
    truncate_by_edge: bool = False,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
    manifest_dir: Path = DEFAULT_MANIFEST_DIR,
    fetcher: OSMFetcher | None = None,
    run_id: str | None = None,
) -> AcquisitionResult:
    """Acquire, analyse and save OSM data for one study polygon (GeoJSON, ``[lon, lat]``)."""
    if not _ID_RE.match(candidate_id):
        raise ValueError("candidate_id must match [a-z0-9_]+")

    # 1. validate the polygon ----------------------------------------------------------
    check = check_study_area(study_geojson)
    if not check.is_valid:
        raise InvalidStudyAreaError("; ".join(check.errors))
    warnings = list(check.warnings) + list((boundary_info or {}).get("warnings", []))
    if not check.within_target_range:
        warnings.append(
            f"study area {check.area_km2:.2f} km2 is outside the {TARGET_AREA_KM2[0]:g}-"
            f"{TARGET_AREA_KM2[1]:g} km2 target range (kept for screening; needs approval)"
        )
    metric_crs = check.metric_crs
    if not metric_crs or metric_crs == "unknown":
        raise InvalidStudyAreaError("study area has no valid metric CRS")

    study = shape(study_geojson)
    acq_poly = buffered_polygon(study, buffer_m, metric_crs)
    study_metric = to_metric(study, metric_crs)
    acq_area_km2 = to_metric(acq_poly, metric_crs).area / 1e6

    # 2. synthetic-data guard ------------------------------------------------------------
    real = fetcher is None or getattr(fetcher, "is_real", False)
    fetcher = fetcher or _default_fetcher()
    run_id = run_id or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir = Path(output_root) / candidate_id / run_id
    manifest_dir = Path(manifest_dir)
    if not real and (_inside(run_dir, REPO_DATA_DIR) or _inside(manifest_dir, REPO_DATA_DIR)):
        raise SyntheticDataGuardError(
            "refusing to write synthetic data inside the repository data/ directory"
        )
    if run_dir.exists():
        raise AcquisitionError(f"run directory already exists: {run_dir}")

    # 3. fetch (the only network step; nothing is written until both succeed) -------------
    tags = overpass_tag_filter(categories)
    cache_before = getattr(fetcher, "_cache_file_count", lambda: None)()
    started = datetime.now(UTC)
    G = fetcher.fetch_graph(
        acq_poly,
        network_type=network_type,
        simplify=simplify,
        retain_all=retain_all,
        truncate_by_edge=truncate_by_edge,
    )
    if G.number_of_nodes() == 0 or G.number_of_edges() == 0:
        raise NoDataError("no drivable roads were returned for the acquisition polygon")

    features = fetcher.fetch_features(acq_poly, tags)
    finished = datetime.now(UTC)
    cache_after = getattr(fetcher, "_cache_file_count", lambda: None)()
    # 4. analysis in EPSG:32646 -----------------------------------------------------------
    if "street_count" not in next(iter(G.nodes(data=True)))[1]:
        nx.set_node_attributes(G, ox.stats.count_streets_per_node(G), "street_count")
    G_utm = ox.projection.project_graph(G, to_crs=metric_crs)
    counts = street_counts(G_utm)
    G_study = subgraph_within(G_utm, study_metric)
    metrics = compute_graph_metrics(
        G_study,
        area_km2=check.area_km2,
        street_count=counts,
        edge_source_graph=G_utm,
        edge_clip_polygon=study_metric,
    )  # type: ignore[arg-type]
    metrics_buf = compute_graph_metrics(G_utm, area_km2=acq_area_km2, street_count=counts)  # type: ignore[arg-type]

    in_study = set(G_study.nodes)
    G_out = G.copy()
    nx.set_node_attributes(G_out, {n: int(n in in_study) for n in G_out.nodes}, "in_study_area")

    nodes_gdf = ox.convert.graph_to_gdfs(G_out, edges=False)
    for col in ("street_count", "highway", "in_study_area"):
        if col not in nodes_gdf.columns:
            nodes_gdf[col] = None
    inter = nodes_gdf[nodes_gdf["street_count"].astype(float) >= 3].copy()
    inter = inter.reset_index().rename(columns={"osmid": "osm_id"})
    inter = gpd.GeoDataFrame(
        inter[["osm_id", "street_count", "highway", "in_study_area", "geometry"]],
        geometry="geometry",
        crs=STORAGE_CRS,
    ).sort_values("osm_id")

    facilities, n_dropped = classify_facilities(features, categories, study_metric, metric_crs)
    if len(facilities) == 0:
        warnings.append(
            "no facilities of the configured categories were returned (may be unmapped)"
        )
    if n_dropped:
        warnings.append(
            f"{n_dropped} returned feature(s) matched no facility category and were dropped"
        )

    # 5. summary row ------------------------------------------------------------------------
    names = [c.name for c in categories]
    fac_in = facilities[facilities["in_study_area"].astype(bool)] if len(facilities) else facilities
    summary: dict[str, Any] = {
        "candidate_id": candidate_id,
        "candidate_name": candidate_name or candidate_id,
        "run_id": run_id,
        "retrieved_utc": finished.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_origin": DataOrigin.REAL_OBSERVATION.value if real else DataOrigin.SYNTHETIC.value,
        "study_area_km2": check.area_km2,
        "within_target_range": check.within_target_range,
        "buffer_m": buffer_m,
        "acquisition_area_km2": acq_area_km2,
        **metrics,
        "buffered_total_road_length_km": metrics_buf["total_road_length_km"],
        "buffered_connected_components": metrics_buf["connected_components"],
        "buffered_largest_component_share": metrics_buf["largest_component_share"],
        "facilities_total": int(len(fac_in)),
    }
    for n in names:
        summary[f"facilities_{n}"] = int((fac_in["category"] == n).sum()) if len(fac_in) else 0
    for n in names:
        summary[f"facilities_{n}_incl_buffer"] = (
            int((facilities["category"] == n).sum()) if len(facilities) else 0
        )
    summary["warnings"] = " | ".join(warnings)

    # 6. write files ------------------------------------------------------------------------
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "study_area": run_dir / "study_area.geojson",
        "road_network": run_dir / "road_network.graphml",
        "intersections": run_dir / "intersections.geojson",
        "facilities": run_dir / "facilities.geojson",
        "screening_summary": run_dir / "screening_summary.csv",
    }
    study_gdf = gpd.GeoDataFrame(
        {"candidate_id": [candidate_id]}, geometry=[study], crs=STORAGE_CRS
    )
    _write_text(files["study_area"], _geojson_text(study_gdf))
    ox.save_graphml(G_out, files["road_network"])
    _write_text(files["intersections"], _geojson_text(inter))
    _write_text(files["facilities"], _geojson_text(facilities))
    write_summary_csv([summary], files["screening_summary"])

    # 7. manifest (written last; contains hashes of everything above) -----------------------
    retrieved = finished
    origin = DataOrigin.REAL_OBSERVATION if real else DataOrigin.SYNTHETIC
    prov_kwargs: dict[str, Any] = {"evidence_class": EvidenceClass.CONTEXT, "origin": origin}
    if real:
        prov_kwargs.update(
            source=f"{SOURCE['name']} via {SOURCE['access_route']}",
            retrieved_at=retrieved,
            licence=SOURCE["licence"],
            spatial_resolution="vector (OSM geometry)",
        )
    provenance = {
        "road_network": Provenance(dataset_id=f"osm_roads_{candidate_id}_{run_id}", **prov_kwargs),
        "facilities": Provenance(
            dataset_id=f"osm_facilities_{candidate_id}_{run_id}", **prov_kwargs
        ),
        "screening_summary": Provenance(
            dataset_id=f"osm_screening_{candidate_id}_{run_id}",
            evidence_class=EvidenceClass.CONTEXT,
            origin=DataOrigin.DERIVED if real else DataOrigin.SYNTHETIC,
            method="app.network.metrics.compute_graph_metrics on the acquired OSM graph",
            inputs=(
                f"osm_roads_{candidate_id}_{run_id}",
                f"osm_facilities_{candidate_id}_{run_id}",
            ),
        ),
    }
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "run_id": run_id,
        "data_origin": origin.value,
        "synthetic_warning": None if real else "SYNTHETIC test data - not OpenStreetMap",
        "candidate": {
            "id": candidate_id,
            "name": candidate_name or candidate_id,
            "boundary": dict(boundary_info) if boundary_info else {"type": "supplied_polygon"},
        },
        "source": SOURCE,
        "retrieval": {
            "started_utc": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "finished_utc": finished.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "service": fetcher.describe(),
        },
        "query": {
            "network_type": network_type,
            "buffer_m": buffer_m,
            "facility_tag_filter": tags,
            "facility_categories": {
                c.name: {k: list(v) for k, v in c.tags.items()} for c in categories
            },
            "extra_way_tags_kept": list(EXTRA_WAY_TAGS),
            "cache": {
                "cache_files_before": cache_before,
                "cache_files_after": cache_after,
                "note": "equal counts suggest responses came from the local cache, not the server",
            },
        },
        "simplification": {
            "simplify": simplify,
            "retain_all": retain_all,
            "truncate_by_edge": truncate_by_edge,
            "intersection_consolidation": None,
            "note": "retain_all=True keeps disconnected fragments so connectivity can be measured",
        },
        "study_polygon": {
            "crs": STORAGE_CRS,
            "geojson": mapping(study),
            "area_km2": check.area_km2,
            "metric_crs": metric_crs,
            "within_target_range": check.within_target_range,
            "target_range_km2": list(TARGET_AREA_KM2),
        },
        "acquisition_polygon": {
            "crs": STORAGE_CRS,
            "buffer_m": buffer_m,
            "area_km2": acq_area_km2,
            "geojson": mapping(acq_poly),
        },
        "versions": library_versions(),
        "files": [
            {
                "role": role,
                "path": _rel(path),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
                "provenance": provenance[role].model_dump(mode="json")
                if role in provenance
                else None,
            }
            for role, path in files.items()
        ],
        "summary": summary,
        "warnings": warnings,
        "limitations": LIMITATIONS,
    }
    manifest_path = manifest_dir / f"osm_{candidate_id}_{run_id}.json"
    _write_text(
        manifest_path, json.dumps(manifest, indent=2, ensure_ascii=False, default=str) + "\n"
    )
    return AcquisitionResult(run_id, run_dir, manifest_path, summary, files, warnings)


def _default_fetcher() -> OsmnxFetcher:
    s = get_settings()
    return OsmnxFetcher(overpass_url=s.overpass_url, contact=s.osm_contact)


def write_summary_csv(rows: Sequence[Mapping[str, Any]], path: Path) -> None:
    """Write summary rows as UTF-8 CSV with a union of columns (stable order, LF endings)."""
    columns: list[str] = []
    for r in rows:
        columns += [c for c in r if c not in columns]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: _csv_value(r.get(k)) for k in columns})


def _csv_value(v: Any) -> Any:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    if isinstance(v, (float, np.floating)):
        return f"{float(v):.4f}"
    return v


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m app.acquisition.osm",
        description="Acquire real OSM roads and facilities for one study polygon.",
    )
    p.add_argument("--polygon", required=True, type=Path, help="GeoJSON polygon file ([lon, lat])")
    p.add_argument("--candidate-id", required=True, help="lowercase id, e.g. savar_municipality")
    p.add_argument("--name", default=None)
    p.add_argument("--buffer-m", type=float, default=500.0, help="acquisition buffer in metres")
    p.add_argument("--network-type", default="drive")
    p.add_argument("--extra-categories", default="", help="comma list of optional categories")
    p.add_argument(
        "--facility-config", type=Path, default=None, help="JSON {name: {tag: [values]}}"
    )
    p.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    p.add_argument("--manifest-dir", type=Path, default=DEFAULT_MANIFEST_DIR)
    p.add_argument("--no-cache", action="store_true", help="ignore the local OSMnx response cache")
    p.add_argument(
        "--snapshot-date", default=None, help="UTC ISO date, e.g. 2026-01-01T00:00:00Z (untested)"
    )
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        custom = (
            json.loads(args.facility_config.read_text(encoding="utf-8"))
            if args.facility_config
            else None
        )
        extra = [c.strip() for c in args.extra_categories.split(",") if c.strip()]
        cats = build_categories(extra, custom)
        s = get_settings()
        fetcher = OsmnxFetcher(
            overpass_url=s.overpass_url,
            contact=s.osm_contact,
            use_cache=not args.no_cache,
            snapshot_date=args.snapshot_date,
        )
        result = acquire_osm(
            read_geojson_polygon(args.polygon),
            candidate_id=args.candidate_id,
            candidate_name=args.name,
            buffer_m=args.buffer_m,
            categories=cats,
            network_type=args.network_type,
            output_root=args.output_root,
            manifest_dir=args.manifest_dir,
            fetcher=fetcher,
        )
    except (AcquisitionError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"OK  run {result.run_id}")
    print(f"    data     : {result.run_dir}")
    print(f"    manifest : {result.manifest_path}")
    for w in result.warnings:
        print(f"    warning  : {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
