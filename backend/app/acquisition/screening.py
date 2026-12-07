"""Candidate-area screening (Phase 1, P1-T1).

Reads ``configs/candidates.json``, resolves each candidate's REAL boundary (an OSM administrative
boundary via Nominatim/OSM relation id, or a human-approved GeoJSON file), runs the OSM acquisition
for each candidate separately, and writes a comparison table.

This module never selects a study area. It only reports numbers for human review.

Command line (run from ``backend/``)::

    python -m app.acquisition.screening --buffer-m 500
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
from shapely.geometry import MultiPolygon, Polygon, mapping

from app.acquisition.osm import (
    DEFAULT_CATEGORIES,
    DEFAULT_MANIFEST_DIR,
    DEFAULT_OUTPUT_ROOT,
    REPO_ROOT,
    AcquisitionError,
    FacilityCategory,
    OSMFetcher,
    OsmnxFetcher,
    acquire_osm,
    build_categories,
    read_geojson_polygon,
    to_metric,
    write_summary_csv,
)
from app.core.config import get_settings
from app.core.geometry import TARGET_AREA_KM2, metric_crs_for_geometry
from app.network.metrics import METRIC_DEFINITIONS

log = logging.getLogger(__name__)

DEFAULT_CANDIDATES_FILE = REPO_ROOT / "configs" / "candidates.json"
DEFAULT_COMPARISON_DIR = REPO_ROOT / "data" / "processed" / "screening"
BOUNDARY_TYPES = ("nominatim", "osm_relation", "geojson_file")
PUBLISHED_AREA_TOLERANCE = 0.25  # warn if OSM-derived area differs from a published area by >25%


class BoundaryError(AcquisitionError):
    """A candidate boundary could not be resolved to a single usable polygon."""


@dataclass(frozen=True)
class CandidateSpec:
    id: str
    name: str
    boundary: Mapping[str, Any]
    selection_basis: str = ""
    published_area_km2: tuple[Mapping[str, Any], ...] = ()
    notes: str = ""


@dataclass
class ScreeningOutcome:
    candidate_id: str
    name: str
    status: str  # "ok" | "failed"
    summary: dict[str, Any] | None = None
    error: str | None = None
    manifest_path: Path | None = None
    warnings: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------------------
# Candidate configuration
# --------------------------------------------------------------------------------------


def load_candidates(path: Path = DEFAULT_CANDIDATES_FILE) -> list[CandidateSpec]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    specs: list[CandidateSpec] = []
    for raw in data.get("candidates", []):
        boundary = raw.get("boundary", {})
        if boundary.get("type") not in BOUNDARY_TYPES:
            raise ValueError(
                f"candidate {raw.get('id')!r}: boundary.type must be one of {BOUNDARY_TYPES}"
            )
        if "coordinates" in json.dumps(boundary):
            raise ValueError(
                f"candidate {raw.get('id')!r}: inline coordinates are not allowed; "
                "use a named OSM boundary or a reviewed geojson_file"
            )
        specs.append(
            CandidateSpec(
                id=raw["id"],
                name=raw.get("name", raw["id"]),
                boundary=boundary,
                selection_basis=raw.get("selection_basis", ""),
                published_area_km2=tuple(raw.get("published_area_km2", [])),
                notes=raw.get("notes", ""),
            )
        )
    ids = [s.id for s in specs]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate candidate ids: {ids}")
    return specs


# --------------------------------------------------------------------------------------
# Boundary resolution
# --------------------------------------------------------------------------------------


def collapse_multipolygon(
    geom: Polygon | MultiPolygon, min_share: float = 0.01
) -> tuple[Polygon, list[str]]:
    """Reduce a MultiPolygon to its main polygon, dropping only negligible fragments (recorded).

    Raises BoundaryError if more than one part is significant: that needs a human decision.
    """
    if isinstance(geom, Polygon):
        return geom, []
    metric_crs = metric_crs_for_geometry(geom)
    parts = sorted(
        geom.geoms,
        key=lambda g: to_metric(g, metric_crs).area,
        reverse=True,
    )
    areas = [to_metric(g, metric_crs).area for g in parts]
    total = sum(areas)
    significant = [a for a in areas if a / total >= min_share]
    if len(significant) > 1:
        raise BoundaryError(
            f"boundary has {len(significant)} significant separate parts "
            f"({[round(a / 1e6, 2) for a in significant]} km2); needs a human decision"
        )
    dropped_km2 = sum(areas[1:]) / 1e6
    return parts[0], [
        f"boundary was a MultiPolygon: kept the main part, dropped {len(parts) - 1} fragment(s) "
        f"totalling {dropped_km2:.4f} km2"
    ]


def resolve_boundary(
    spec: CandidateSpec, fetcher: OSMFetcher, repo_root: Path = REPO_ROOT
) -> tuple[dict, dict[str, Any]]:
    """Return ``(geojson_polygon, boundary_info)`` for a candidate. Never invents geometry."""
    kind = spec.boundary["type"]
    info: dict[str, Any] = {"type": kind, "warnings": []}

    if kind == "geojson_file":
        path = Path(spec.boundary["path"])
        path = path if path.is_absolute() else repo_root / path
        geom = read_geojson_polygon(path)
        info.update(path=Path(spec.boundary["path"]).as_posix(), basis="human-supplied file")
        return geom, info

    gdf: gpd.GeoDataFrame = fetcher.fetch_boundary(spec.boundary)
    if gdf is None or len(gdf) == 0:
        raise BoundaryError(f"no boundary found for {spec.boundary}")
    row = gdf.iloc[0]
    geom = row.geometry
    if not isinstance(geom, (Polygon, MultiPolygon)):
        raise BoundaryError(f"geocoder returned a {geom.geom_type}, not an area boundary")
    polygon, notes = collapse_multipolygon(geom)
    info["warnings"].extend(notes)
    info["query"] = dict(spec.boundary)
    for key in ("osm_type", "osm_id", "display_name", "class", "type", "addresstype", "place_rank"):
        if key in gdf.columns and row.get(key) is not None:
            val = row[key]
            info[f"geocoder_{key}"] = val.item() if hasattr(val, "item") else val
    if info.get("geocoder_class") not in (None, "boundary"):
        info["warnings"].append(
            f"geocoder result class is {info.get('geocoder_class')!r}, not an administrative "
            "'boundary'; confirm it is the intended area"
        )
    metric_crs = metric_crs_for_geometry(polygon)
    area_km2 = to_metric(polygon, metric_crs).area / 1e6
    for pub in spec.published_area_km2:
        diff = abs(area_km2 - pub["value"]) / pub["value"]
        if diff > PUBLISHED_AREA_TOLERANCE:
            info["warnings"].append(
                f"OSM-derived area {area_km2:.2f} km2 differs by {diff:.0%} from published "
                f"{pub['value']} km2 ({pub.get('source', 'source not given')})"
            )
    return mapping(polygon), info


# --------------------------------------------------------------------------------------
# Screening run + comparison
# --------------------------------------------------------------------------------------


def run_screening(
    candidates: Sequence[CandidateSpec],
    *,
    fetcher: OSMFetcher,
    buffer_m: float = 500.0,
    categories: Sequence[FacilityCategory] = DEFAULT_CATEGORIES,
    output_root: Path = DEFAULT_OUTPUT_ROOT,
    manifest_dir: Path = DEFAULT_MANIFEST_DIR,
    pause_s: float = 5.0,
    sleep: Callable[[float], None] = time.sleep,
) -> list[ScreeningOutcome]:
    """Acquire each candidate separately. A failure on one candidate does not stop the others."""
    outcomes: list[ScreeningOutcome] = []
    for i, spec in enumerate(candidates):
        if i:
            sleep(pause_s)  # be polite to the public services between candidates
        log.info("candidate %s: resolving boundary", spec.id)
        try:
            geom, info = resolve_boundary(spec, fetcher)
            result = acquire_osm(
                geom,
                candidate_id=spec.id,
                candidate_name=spec.name,
                boundary_info=info,
                buffer_m=buffer_m,
                categories=categories,
                output_root=output_root,
                manifest_dir=manifest_dir,
                fetcher=fetcher,
            )
            outcomes.append(
                ScreeningOutcome(
                    spec.id,
                    spec.name,
                    "ok",
                    result.summary,
                    None,
                    result.manifest_path,
                    result.warnings,
                )
            )
        except AcquisitionError as exc:
            log.error("candidate %s failed: %s", spec.id, exc)
            outcomes.append(ScreeningOutcome(spec.id, spec.name, "failed", error=str(exc)))
    return outcomes


TABLE_COLUMNS = (
    ("candidate_name", "Candidate"),
    ("study_area_km2", "Area km2"),
    ("within_target_range", "In 5-15 km2?"),
    ("total_road_length_km", "Road length km"),
    ("intersections", "Intersections"),
    ("connected_components", "Components"),
    ("largest_component_share", "Largest comp. share"),
    ("pct_edges_with_maxspeed", "% edges maxspeed"),
)


def _fmt(v: Any) -> str:
    if v is None or v == "":
        return "-"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def comparison_markdown(
    outcomes: Sequence[ScreeningOutcome], categories: Sequence[FacilityCategory], buffer_m: float
) -> str:
    cat_names = [c.name for c in categories]
    header = [h for _, h in TABLE_COLUMNS] + [f"n {n}" for n in cat_names]
    lines = [
        "# Candidate-area screening: OSM comparison",
        "",
        f"Generated {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}. Data (c) OpenStreetMap "
        "contributors (ODbL 1.0). Acquisition buffer: "
        f"{buffer_m:g} m. Target area range: {TARGET_AREA_KM2[0]:g}-{TARGET_AREA_KM2[1]:g} km2.",
        "",
        "**No study area has been selected.** These figures describe what is mapped in OSM; they "
        "do not show that any area floods.",
        "",
        "| " + " | ".join(header) + " |",
        "|" + "|".join("---" for _ in header) + "|",
    ]
    for o in outcomes:
        if o.status != "ok" or o.summary is None:
            err = (o.error or "").replace("|", "/").replace("\n", " ")
            err = err if len(err) <= 200 else err[:200] + "... (full text in the CSV)"
            lines.append(f"| {o.name} | FAILED: {err} |" + " |" * (len(header) - 2))
            continue
        row = [_fmt(o.summary.get(k)) for k, _ in TABLE_COLUMNS]
        row += [_fmt(o.summary.get(f"facilities_{n}")) for n in cat_names]
        lines.append("| " + " | ".join(row) + " |")
    warn_lines = [f"- **{o.name}**: {w}" for o in outcomes for w in o.warnings]
    if warn_lines:
        lines += ["", "## Warnings", *warn_lines]
    lines += ["", "## Metric definitions", ""]
    lines += [f"- **{k}**: {v}" for k, v in METRIC_DEFINITIONS.items()]
    return "\n".join(lines) + "\n"


def write_comparison(
    outcomes: Sequence[ScreeningOutcome],
    categories: Sequence[FacilityCategory],
    buffer_m: float,
    out_dir: Path = DEFAULT_COMPARISON_DIR,
    stamp: str | None = None,
) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = stamp or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    rows: list[dict[str, Any]] = []
    for o in outcomes:
        if o.status == "ok" and o.summary is not None:
            rows.append({"status": "ok", **o.summary})
        else:
            rows.append(
                {
                    "status": "failed",
                    "candidate_id": o.candidate_id,
                    "candidate_name": o.name,
                    "warnings": o.error,
                }
            )
    csv_path = out_dir / f"osm_candidate_comparison_{stamp}.csv"
    md_path = out_dir / f"osm_candidate_comparison_{stamp}.md"
    write_summary_csv(rows, csv_path)
    md_path.write_bytes(comparison_markdown(outcomes, categories, buffer_m).encode("utf-8"))
    return csv_path, md_path


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m app.acquisition.screening",
        description="Acquire real OSM data for each candidate and write a comparison table.",
    )
    p.add_argument("--candidates", type=Path, default=DEFAULT_CANDIDATES_FILE)
    p.add_argument("--only", default="", help="comma list of candidate ids to run")
    p.add_argument("--buffer-m", type=float, default=500.0)
    p.add_argument("--extra-categories", default="", help="comma list of optional categories")
    p.add_argument("--facility-config", type=Path, default=None)
    p.add_argument("--pause-s", type=float, default=5.0, help="pause between candidates")
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    p.add_argument("--manifest-dir", type=Path, default=DEFAULT_MANIFEST_DIR)
    p.add_argument("--comparison-dir", type=Path, default=DEFAULT_COMPARISON_DIR)
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        candidates = load_candidates(args.candidates)
        only = {c.strip() for c in args.only.split(",") if c.strip()}
        if only:
            unknown = only - {c.id for c in candidates}
            if unknown:
                raise ValueError(f"unknown candidate ids: {sorted(unknown)}")
            candidates = [c for c in candidates if c.id in only]
        custom = (
            json.loads(args.facility_config.read_text(encoding="utf-8"))
            if args.facility_config
            else None
        )
        extra = [c.strip() for c in args.extra_categories.split(",") if c.strip()]
        categories = build_categories(extra, custom)
    except (OSError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    s = get_settings()
    fetcher = OsmnxFetcher(
        overpass_url=s.overpass_url, contact=s.osm_contact, use_cache=not args.no_cache
    )
    outcomes = run_screening(
        candidates,
        fetcher=fetcher,
        buffer_m=args.buffer_m,
        categories=categories,
        output_root=args.output_root,
        manifest_dir=args.manifest_dir,
        pause_s=args.pause_s,
    )
    csv_path, md_path = write_comparison(outcomes, categories, args.buffer_m, args.comparison_dir)
    for o in outcomes:
        print(f"{o.status.upper():7s} {o.candidate_id}" + (f"  - {o.error}" if o.error else ""))
    print(f"comparison: {csv_path}\n            {md_path}")
    return 0 if all(o.status == "ok" for o in outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
