#!/usr/bin/env python3
"""
Bhayli (Vadodara, Gujarat) - IIT Madras IDF portal data organiser and validator.

WFEO 2027 Challenge 4 - preliminary stormwater drainage and transport
resilience study.

WHAT THIS SCRIPT DOES AND DOES NOT DO
-------------------------------------
Investigation of https://www.idf-iitmadras.in/ (reviewed 2026-12-05) found:

  * The public pages (Home, FAQ, Terms of Use, Contact Us) contain no IDF
    values and document no API, bulk download or export function.
  * The "Login" link hands over to an external OAuth identity provider
    (bniitm.kinde.com). The interactive map, IDF curves and tables that the
    FAQ describes are therefore behind an interactive sign-in.
  * No data endpoints are documented anywhere that could be found, so none are
    used here. This script does NOT guess endpoints, does NOT scrape, and does
    NOT attempt to authenticate to the portal.

So the retrieval step is MANUAL: a person signs in, selects the point on the
map, and transcribes/copies the displayed tables into a CSV that follows the
schema printed by --print-schema. This script then:

  1. optionally probes the public portal URLs (plain GET, no login) and logs
     the result as evidence of the access method,
  2. validates the CSV strictly (numeric intensities, explicit units,
     duration x return-period grid, dataset/scenario/period labelling,
     monotonicity, no sub-hourly or derived values),
  3. writes a NEW versioned output directory (never overwrites), with
     provenance, limitations and a download log.

It never computes, interpolates, scales or converts any rainfall value.
Daily rainfall is never converted to sub-hourly IDF values.

RUN (PowerShell, from the project root)
---------------------------------------
    cd C:\\Users\\User\\Downloads\\wfeo2027-challenge4

    # 1. See exactly what is needed (probes public pages, writes nothing)
    python .\\scripts\\download_bhayli_idf_data.py

    # 2. Print the required CSV schema (writes nothing)
    python .\\scripts\\download_bhayli_idf_data.py --print-schema

    # 3. After manually extracting the tables from the signed-in portal
    python .\\scripts\\download_bhayli_idf_data.py `
        --input .\\path\\to\\your_manual_extract.csv `
        --portal-access-date 2026-12-05 `
        --portal-lat <lat shown by portal> --portal-lon <lon shown by portal> `
        --portal-note "Clicked map point; table titled ... " `
        --attach .\\path\\to\\screenshot1.png

Python 3.8+, standard library only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

# --------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------

SCRIPT_NAME = "download_bhayli_idf_data.py"
SCRIPT_VERSION = "1.0.0"

STUDY_NAME = "Bhayli, Vadodara, Gujarat, India"
STUDY_LAT = 22.29052
STUDY_LON = 73.12697

PORTAL_NAME = "IDF-IITM (IIT Madras IDF portal)"
PORTAL_HOST = "www.idf-iitmadras.in"
PORTAL_URLS = {
    "home": "https://www.idf-iitmadras.in/Home/Index",
    "faq": "https://www.idf-iitmadras.in/Account/FAQ",
    "terms_of_use": "https://www.idf-iitmadras.in/Account/TermsOfUse",
    "contact_us": "https://www.idf-iitmadras.in/Account/ContactUs",
    "login": "https://www.idf-iitmadras.in/auth/login",
}
PROBE_KEYS = ("home", "faq", "login")
PORTAL_CONTACTS = ("nbalaji@civil.iitm.ac.in", "yaswanthpulipati@gmail.com")
METHOD_PAPER = (
    "Pulipati, Y., Narasimhan, B., & Balaji, C. (2026). A Framework to Develop "
    "High-Resolution Intensity-Duration-Frequency Curves: Historical Analysis "
    "and Scaling Relationships Integrating Gauge and Gridded Rainfall Products. "
    "International Journal of Climatology. https://doi.org/10.1002/joc.70504"
)

INVESTIGATION_DATE = "2026-12-05"
OBSERVED_OAUTH_HOST = "bniitm.kinde.com"

# Facts stated by the portal FAQ (as read on INVESTIGATION_DATE). These are the
# portal's own statements, NOT verified against the data behind the login.
FAQ_DURATION_MIN_H = 1
FAQ_DURATION_MAX_H = 72
FAQ_RETURN_PERIODS = (2, 5, 10, 25, 50, 100)
FAQ_SCENARIOS = ("SSP2-4.5", "SSP5-8.5")
FAQ_STATEMENTS = {
    "coverage": "High-resolution rainfall IDF estimates across India via an "
                "interactive map; click a location to see the IDF curve and "
                "intensity table.",
    "durations": "1 to 72 hours, written in the FAQ as '1, 3, ..., 72 hours'. "
                 "The exact list of durations is not given on public pages.",
    "return_periods_years": list(FAQ_RETURN_PERIODS),
    "historical": "Rain-gauge observations plus multiple gridded rainfall "
                  "products, extreme-value analysis and rainfall "
                  "scale-invariance relationships.",
    "climate_projections": "Climate-change IDF projections for different future "
                           "periods under SSP2-4.5 and SSP5-8.5 (periods are "
                           "not listed on public pages).",
    "climate_models": "Ensemble of eight CMIP6 GCMs, bias-adjusted with "
                      "Quantile Delta Mapping (QDM).",
    "confidence_intervals": "Sampling uncertainty from the finite record used "
                            "for extreme-value estimation; generally larger at "
                            "longer return periods.",
    "design_use": "For final design of critical infrastructure, evaluate "
                  "alongside site-specific observations, applicable design "
                  "standards, catchment characteristics and safety "
                  "requirements.",
    "terms_of_use": "Tool provided without warranties of any kind.",
}

DATASET_TYPES = ("historical", "climate_projection")
SCENARIO_ALIASES = {
    "historical": "historical",
    "ssp2-4.5": "SSP2-4.5",
    "ssp245": "SSP2-4.5",
    "ssp2_4.5": "SSP2-4.5",
    "ssp5-8.5": "SSP5-8.5",
    "ssp585": "SSP5-8.5",
    "ssp5_8.5": "SSP5-8.5",
}
UNIT_ALIASES = {
    "mm/h": "mm/h",
    "mm/hr": "mm/h",
    "mm/hour": "mm/h",
    "mm h-1": "mm/h",
    "mm h^-1": "mm/h",
    "mm per hour": "mm/h",
}

REQUIRED_COLUMNS = (
    "dataset_type",        # historical | climate_projection
    "scenario",            # historical | SSP2-4.5 | SSP5-8.5
    "baseline_period",     # label as shown by portal, or 'not_stated'
    "projection_period",   # label as shown by portal (blank for historical)
    "duration_h",          # hours, as shown by portal
    "return_period_years", # years, as shown by portal
    "intensity",           # numeric, exactly as shown by portal
    "intensity_unit",      # explicit unit as shown by portal, e.g. mm/h
)
OPTIONAL_COLUMNS = (
    "statistic",           # e.g. ensemble statistic label shown by portal
    "ci_lower",            # confidence limit as shown, same unit
    "ci_upper",
)

OUTPUT_CSV_COLUMNS = (
    "dataset_type", "scenario", "baseline_period", "projection_period",
    "statistic", "duration_h", "return_period_years", "intensity",
    "intensity_unit", "ci_lower", "ci_upper", "study_lat", "study_lon",
    "portal_point_lat", "portal_point_lon", "portal_access_date",
    "source_input_row",
)

EXIT_OK = 0
EXIT_NO_INPUT = 2
EXIT_BAD_ARGS = 2
EXIT_OUTPUT_EXISTS = 3
EXIT_VALIDATION = 4
EXIT_WRITE_FAILED = 5

LIMITATIONS = [
    "PRELIMINARY DESIGN INPUT ONLY. These values are portal estimates, not "
    "verified local storm measurements. They must not be described as "
    "street-level rainfall for Bhayli.",
    "The portal returns a spatially continuous, gridded/modelled estimate for "
    "the point selected on its map. The public pages do not state the grid "
    "resolution or how the clicked point maps to a cell or interpolation, so "
    "no claim is made that the value represents rainfall at street level or "
    "at any particular drain, junction or road in Bhayli. The point the portal "
    "actually used is recorded as portal_point_lat/lon when supplied.",
    "Retrieval was manual (sign-in required; no documented API or export). "
    "Transcription errors are possible. The validator catches non-numeric "
    "values, unit problems, duplicates, gaps and non-monotonic tables, but it "
    "cannot detect a consistent mis-transcription. A second person should "
    "compare idf_values.csv against the portal view.",
    "Durations are limited to the portal's range (documented as 1 to 72 "
    "hours). No sub-hourly IDF values are provided, and none were derived: "
    "daily rainfall was NOT converted to sub-hourly intensities. Small urban "
    "drainage catchments with short times of concentration may need "
    "sub-hourly design rainfall from another, separately justified source.",
    "Confidence intervals, where present, describe sampling uncertainty of the "
    "extreme-value fit only (portal FAQ). They do not capture structural, "
    "gridded-product, bias-adjustment or climate-model uncertainty.",
    "Climate-projection values come from an eight-model CMIP6 ensemble "
    "(bias-adjusted by QDM) under SSP2-4.5 and SSP5-8.5 according to the "
    "portal FAQ. The ensemble statistic, baseline and projection periods are "
    "recorded only as labelled by the portal. Scenario outcomes are not "
    "forecasts and carry no probability of occurrence.",
    "Historical values reflect the portal's historical analysis period "
    "(recorded in baseline_period) and do not include future change.",
    "The portal's Terms of Use state the tool is provided without "
    "warranties. Its FAQ advises that final design of critical infrastructure "
    "should consider site-specific observations, applicable design standards "
    "and catchment characteristics.",
    "The method paper (doi:10.1002/joc.70504) was not reviewed as part of "
    "building this dataset; method statements here come from the portal FAQ.",
    "Portal content may change. Values are valid only as of the recorded "
    "portal access date.",
]


# --------------------------------------------------------------------------
# Logging
# --------------------------------------------------------------------------

class RunLog:
    def __init__(self):
        self.lines = []

    def add(self, message, echo=True):
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for part in str(message).split("\n"):
            self.lines.append("%s %s" % (stamp, part))
        if echo:
            print(message)


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(str(path), "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_number(text):
    """Return a finite float or None. Rejects blanks, nan/inf, underscores."""
    s = (text or "").strip()
    if not s or "_" in s or "," in s:
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def normalise_scenario(text):
    key = "".join((text or "").lower().split())
    return SCENARIO_ALIASES.get(key)


def normalise_unit(text):
    key = " ".join((text or "").strip().lower().split())
    return UNIT_ALIASES.get(key)


def fmt_num(v):
    return ("%g" % v)


# --------------------------------------------------------------------------
# Portal probe (public pages only; no authentication attempted)
# --------------------------------------------------------------------------

def probe_url(url, timeout):
    headers = {
        "User-Agent": "wfeo2027-bhayli-idf-probe/1.0 "
                      "(single GET; no authentication attempted)",
        "Accept": "text/html,*/*",
    }
    result = {"url": url, "status": None, "final_url": None,
              "content_type": None, "error": None,
              "redirected_to_other_host": False}
    try:
        req = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read(65536)
            result["status"] = resp.status
            result["final_url"] = resp.geturl()
            result["content_type"] = resp.headers.get("Content-Type")
    except urllib.error.HTTPError as exc:
        result["status"] = exc.code
        result["final_url"] = exc.geturl()
        result["content_type"] = (exc.headers.get("Content-Type")
                                  if exc.headers else None)
        result["error"] = "HTTPError %s" % exc.code
    except (urllib.error.URLError, OSError, ValueError) as exc:
        result["error"] = "%s: %s" % (type(exc).__name__, exc)
    final = result["final_url"]
    if final:
        host = urllib.parse.urlparse(final).hostname
        result["redirected_to_other_host"] = bool(host and host != PORTAL_HOST)
        result["final_host"] = host
    return result


def run_probe(log, timeout):
    log.add("Probing public portal pages (plain GET, no login attempted).")
    results = []
    for key in PROBE_KEYS:
        url = PORTAL_URLS[key]
        r = probe_url(url, timeout)
        r["page"] = key
        results.append(r)
        log.add("  probe[%s] %s -> status=%s final_url=%s error=%s"
                % (key, url, r["status"], r["final_url"], r["error"]))
    login = [r for r in results if r["page"] == "login"][0]
    if login["redirected_to_other_host"]:
        log.add("  login redirects to external identity provider: %s "
                "(sign-in required)" % login.get("final_host"))
    return results


# --------------------------------------------------------------------------
# User-facing instructions
# --------------------------------------------------------------------------

def schema_text():
    lines = []
    lines.append("Required CSV columns (header row, UTF-8, comma separated):")
    lines.append("  " + ",".join(REQUIRED_COLUMNS + OPTIONAL_COLUMNS))
    lines.append("")
    lines.append("One row per (dataset, scenario, period, duration, return period).")
    lines.append("Copy values exactly as the portal displays them; do not round, "
                 "convert or fill gaps.")
    lines.append("")
    lines.append("  dataset_type        historical | climate_projection")
    lines.append("  scenario            historical (for historical rows), "
                 "SSP2-4.5 or SSP5-8.5 (for climate_projection rows)")
    lines.append("  baseline_period     period label as shown by the portal, "
                 "or the literal text not_stated if the portal shows none")
    lines.append("  projection_period   future period label as shown by the portal "
                 "(required for climate_projection, blank for historical)")
    lines.append("  duration_h          rainfall duration in HOURS, %d to %d; "
                 "sub-hourly is rejected" % (FAQ_DURATION_MIN_H, FAQ_DURATION_MAX_H))
    lines.append("  return_period_years one of %s"
                 % ", ".join(str(x) for x in FAQ_RETURN_PERIODS))
    lines.append("  intensity           positive number, absolute rainfall intensity")
    lines.append("  intensity_unit      explicit unit as displayed; accepted: mm/h "
                 "(aliases: mm/hr, mm/hour). Percentage changes or rainfall "
                 "depths are rejected: they are different quantities.")
    lines.append("  statistic           optional: ensemble statistic label shown by "
                 "the portal (blank if none shown)")
    lines.append("  ci_lower, ci_upper  optional: confidence limits in the same unit")
    lines.append("")
    lines.append("Every (dataset, scenario, baseline, projection, statistic) group "
                 "must contain the full duration x return-period grid.")
    return "\n".join(lines)


def access_requirements_text():
    lines = []
    lines.append("")
    lines.append("=" * 72)
    lines.append("NO --input SUPPLIED: nothing was written, and no data were fabricated.")
    lines.append("=" * 72)
    lines.append("")
    lines.append("What the investigation found (%s):" % INVESTIGATION_DATE)
    lines.append("  - Public pages (Home, FAQ, Terms, Contact) hold no IDF values and "
                 "document no API or bulk download.")
    lines.append("  - The Login link redirects to an external OAuth provider (%s). "
                 "The interactive map and tables are behind that sign-in."
                 % OBSERVED_OAUTH_HOST)
    lines.append("  - No data endpoints are documented, so none are used here. "
                 "This script will not guess endpoints or script a login.")
    lines.append("")
    lines.append("What is needed from you:")
    lines.append("  1. Sign in at %s (Login button). Whether registration is free "
                 "or restricted was not determinable from public pages." % PORTAL_URLS["home"])
    lines.append("  2. On the map, select the point nearest %s, %s. Record the "
                 "latitude/longitude the portal reports for the selection."
                 % (STUDY_LAT, STUDY_LON))
    lines.append("  3. For the historical view and for each climate view "
                 "(SSP2-4.5 and SSP5-8.5, every future period offered), copy the "
                 "displayed intensity table into one CSV (see --print-schema). "
                 "Keep the unit, baseline and projection period labels exactly as "
                 "displayed. Save screenshots/exports if the portal offers them.")
    lines.append("  4. Re-run with --input, --portal-access-date and, ideally, "
                 "--portal-lat/--portal-lon and --attach for the screenshots.")
    lines.append("")
    lines.append("If you need bulk/API access, the portal's Contact page lists: "
                 + ", ".join(PORTAL_CONTACTS) + ".")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Input reading and validation
# --------------------------------------------------------------------------

def read_input_rows(path):
    """Return (header, rows) where rows is a list of (line_no, dict)."""
    with open(str(path), "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("input file is empty (no header row)")
        reader.fieldnames = [h.strip() for h in reader.fieldnames]
        rows = []
        for row in reader:
            if all((v or "").strip() == "" for k, v in row.items() if k):
                continue
            rows.append((reader.line_num, row))
        return list(reader.fieldnames), rows


def validate(header, rows, allow_undocumented_axes, monotonic_warn_only):
    errors = []
    warnings = []

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing_cols:
        errors.append("Missing required column(s): %s" % ", ".join(missing_cols))
        return [], errors, warnings
    known = set(REQUIRED_COLUMNS) | set(OPTIONAL_COLUMNS)
    extra = [c for c in header if c and c not in known]
    if extra:
        warnings.append("Ignored extra column(s) in idf_values.csv (kept in the "
                        "raw input copy): %s" % ", ".join(extra))
    if not rows:
        errors.append("Input has a header but no data rows.")
        return [], errors, warnings

    records = []
    for line_no, row in rows:
        def cell(name):
            return (row.get(name) or "").strip()

        tag = "row %d" % line_no
        row_errors = []

        dtype = cell("dataset_type").lower()
        if dtype not in DATASET_TYPES:
            row_errors.append("%s: dataset_type %r not in %s"
                              % (tag, cell("dataset_type"), DATASET_TYPES))

        scenario = normalise_scenario(cell("scenario"))
        if scenario is None:
            row_errors.append("%s: scenario %r not recognised (use historical, "
                              "SSP2-4.5 or SSP5-8.5)" % (tag, cell("scenario")))

        baseline = cell("baseline_period")
        projection = cell("projection_period")
        if not baseline:
            row_errors.append("%s: baseline_period is empty (use the portal label "
                              "or the literal text not_stated)" % tag)

        if dtype == "historical":
            if scenario not in (None, "historical"):
                row_errors.append("%s: historical rows must have scenario "
                                  "'historical', got %r" % (tag, scenario))
            if projection:
                row_errors.append("%s: historical rows must have an empty "
                                  "projection_period, got %r" % (tag, projection))
        elif dtype == "climate_projection":
            if scenario not in (None, "SSP2-4.5", "SSP5-8.5"):
                row_errors.append("%s: climate_projection rows must have scenario "
                                  "SSP2-4.5 or SSP5-8.5, got %r" % (tag, scenario))
            if not projection:
                row_errors.append("%s: climate_projection rows need a "
                                  "projection_period" % tag)

        dur = parse_number(cell("duration_h"))
        if dur is None:
            row_errors.append("%s: duration_h %r is not a finite number"
                              % (tag, cell("duration_h")))
        elif dur < FAQ_DURATION_MIN_H:
            row_errors.append("%s: duration_h=%s is sub-hourly or non-positive. "
                              "The portal documents %d-%d h and this script never "
                              "derives sub-hourly values."
                              % (tag, fmt_num(dur), FAQ_DURATION_MIN_H,
                                 FAQ_DURATION_MAX_H))
        elif dur > FAQ_DURATION_MAX_H:
            msg = ("%s: duration_h=%s is above the documented maximum of %d h"
                   % (tag, fmt_num(dur), FAQ_DURATION_MAX_H))
            if allow_undocumented_axes:
                warnings.append(msg + " (accepted via --allow-undocumented-axes)")
            else:
                row_errors.append(msg)

        rp = parse_number(cell("return_period_years"))
        rp_int = None
        if rp is None or rp != int(rp) or rp <= 0:
            row_errors.append("%s: return_period_years %r must be a positive "
                              "whole number" % (tag, cell("return_period_years")))
        else:
            rp_int = int(rp)
            if rp_int not in FAQ_RETURN_PERIODS:
                msg = ("%s: return period %d y is not one of the portal's "
                       "documented values %s"
                       % (tag, rp_int, list(FAQ_RETURN_PERIODS)))
                if allow_undocumented_axes:
                    warnings.append(msg + " (accepted via --allow-undocumented-axes)")
                else:
                    row_errors.append(msg)

        inten = parse_number(cell("intensity"))
        if inten is None or inten <= 0:
            row_errors.append("%s: intensity %r must be a positive finite number"
                              % (tag, cell("intensity")))

        unit_raw = cell("intensity_unit")
        unit = normalise_unit(unit_raw)
        if not unit_raw:
            row_errors.append("%s: intensity_unit is empty; units must be explicit"
                              % tag)
        elif unit is None:
            row_errors.append("%s: intensity_unit %r not accepted. Only absolute "
                              "rainfall intensity in mm/h is supported; if the "
                              "portal shows depth (mm) or %% change, keep those "
                              "separate and do not mix them into this table."
                              % (tag, unit_raw))

        ci_lo_t, ci_hi_t = cell("ci_lower"), cell("ci_upper")
        ci_lo = ci_hi = None
        if ci_lo_t or ci_hi_t:
            ci_lo, ci_hi = parse_number(ci_lo_t), parse_number(ci_hi_t)
            if ci_lo is None or ci_hi is None:
                row_errors.append("%s: ci_lower and ci_upper must both be numeric "
                                  "if either is given" % tag)
            elif inten is not None and not (ci_lo <= inten <= ci_hi):
                row_errors.append("%s: expected ci_lower <= intensity <= ci_upper "
                                  "(got %s, %s, %s)"
                                  % (tag, ci_lo_t, cell("intensity"), ci_hi_t))

        if row_errors:
            errors.extend(row_errors)
            continue

        records.append({
            "dataset_type": dtype,
            "scenario": scenario,
            "baseline_period": baseline,
            "projection_period": projection,
            "statistic": cell("statistic"),
            "duration_h": dur,
            "duration_text": cell("duration_h"),
            "return_period_years": rp_int,
            "intensity": inten,
            "intensity_text": cell("intensity"),
            "intensity_unit": unit,
            "ci_lower_text": ci_lo_t,
            "ci_upper_text": ci_hi_t,
            "source_row": line_no,
        })

    if errors:
        return records, errors, warnings  # group checks would be noise

    def gkey(r):
        return (r["dataset_type"], r["scenario"], r["baseline_period"],
                r["projection_period"], r["statistic"])

    groups = defaultdict(list)
    for r in records:
        groups[gkey(r)].append(r)

    # duplicates
    seen = Counter((gkey(r), r["duration_h"], r["return_period_years"])
                   for r in records)
    for (g, d, rp), n in sorted(seen.items(), key=lambda kv: str(kv[0])):
        if n > 1:
            errors.append("Duplicate rows (%d) for group %s, duration %s h, "
                          "return period %d y" % (n, g, fmt_num(d), rp))

    # completeness of duration x return-period grid per group
    for g, rs in groups.items():
        durs = sorted({r["duration_h"] for r in rs})
        rps = sorted({r["return_period_years"] for r in rs})
        have = {(r["duration_h"], r["return_period_years"]) for r in rs}
        missing = [(d, rp) for d in durs for rp in rps if (d, rp) not in have]
        if missing:
            errors.append("Incomplete grid in group %s: missing (duration h, "
                          "return period y) = %s"
                          % (g, [(fmt_num(d), rp) for d, rp in missing]))
        if set(rps) != set(FAQ_RETURN_PERIODS):
            warnings.append("Group %s has return periods %s; the portal documents "
                            "%s" % (g, rps, list(FAQ_RETURN_PERIODS)))

    # monotonicity
    mono_msgs = []
    for g, rs in groups.items():
        by_dur = defaultdict(list)
        by_rp = defaultdict(list)
        for r in rs:
            by_dur[r["duration_h"]].append((r["return_period_years"], r["intensity"]))
            by_rp[r["return_period_years"]].append((r["duration_h"], r["intensity"]))
        for d, pts in by_dur.items():
            pts.sort()
            for (rp_a, a), (rp_b, b) in zip(pts, pts[1:]):
                if b < a:
                    mono_msgs.append(
                        "Group %s, duration %s h: intensity falls from %s (%d y) "
                        "to %s (%d y); it must not decrease with return period"
                        % (g, fmt_num(d), fmt_num(a), rp_a, fmt_num(b), rp_b))
        for rp, pts in by_rp.items():
            pts.sort()
            for (d_a, a), (d_b, b) in zip(pts, pts[1:]):
                if b > a:
                    mono_msgs.append(
                        "Group %s, return period %d y: intensity rises from %s "
                        "(%s h) to %s (%s h); it must not increase with duration"
                        % (g, rp, fmt_num(a), fmt_num(d_a), fmt_num(b), fmt_num(d_b)))
    (warnings if monotonic_warn_only else errors).extend(mono_msgs)

    # cross-group consistency
    dur_sets = {g: tuple(sorted({r["duration_h"] for r in rs}))
                for g, rs in groups.items()}
    if len(set(dur_sets.values())) > 1:
        warnings.append("Duration sets differ between groups: %s"
                        % {str(g): [fmt_num(x) for x in v]
                           for g, v in dur_sets.items()})

    present = {r["dataset_type"] for r in records}
    for dt in DATASET_TYPES:
        if dt not in present:
            warnings.append("No %s rows supplied. The portal FAQ says both "
                            "historical and climate-projection data exist; "
                            "this version does not contain %s data." % (dt, dt))
    scen_present = {r["scenario"] for r in records if r["dataset_type"] == "climate_projection"}
    for sc in FAQ_SCENARIOS:
        if "climate_projection" in present and sc not in scen_present:
            warnings.append("No climate_projection rows for %s." % sc)

    return records, errors, warnings


def summarise(records):
    groups = defaultdict(list)
    for r in records:
        groups[(r["dataset_type"], r["scenario"], r["baseline_period"],
                r["projection_period"], r["statistic"])].append(r)
    out = []
    for g in sorted(groups):
        rs = groups[g]
        out.append({
            "dataset_type": g[0],
            "scenario": g[1],
            "baseline_period": g[2],
            "projection_period": g[3] or None,
            "statistic": g[4] or None,
            "n_rows": len(rs),
            "durations_h": [fmt_num(x) for x in sorted({r["duration_h"] for r in rs})],
            "return_periods_years": sorted({r["return_period_years"] for r in rs}),
            "intensity_unit": sorted({r["intensity_unit"] for r in rs}),
            "has_confidence_limits": any(r["ci_lower_text"] for r in rs),
        })
    return out


# --------------------------------------------------------------------------
# Output builders
# --------------------------------------------------------------------------

def write_values_csv(path, records, args):
    ordered = sorted(records, key=lambda r: (
        r["dataset_type"], r["scenario"], r["baseline_period"],
        r["projection_period"], r["statistic"], r["duration_h"],
        r["return_period_years"]))
    with open(str(path), "x", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(OUTPUT_CSV_COLUMNS)
        for r in ordered:
            w.writerow([
                r["dataset_type"], r["scenario"], r["baseline_period"],
                r["projection_period"], r["statistic"], r["duration_text"],
                r["return_period_years"], r["intensity_text"],
                r["intensity_unit"], r["ci_lower_text"], r["ci_upper_text"],
                STUDY_LAT, STUDY_LON,
                "" if args.portal_lat is None else args.portal_lat,
                "" if args.portal_lon is None else args.portal_lon,
                args.portal_access_date, r["source_row"],
            ])
    return len(ordered)


def build_metadata(args, run_ts, out_dir, summary, n_rows, input_info,
                   attachments, probe, warnings, file_hashes):
    return {
        "schema_version": "1.0",
        "dataset_status": "PRELIMINARY design input - not verified local storm "
                          "measurements; not street-level rainfall",
        "created_utc": run_ts,
        "script": {"name": SCRIPT_NAME, "version": SCRIPT_VERSION,
                   "python": platform.python_version(),
                   "platform": platform.platform()},
        "output_directory": str(out_dir),
        "study_location": {"name": STUDY_NAME, "latitude": STUDY_LAT,
                           "longitude": STUDY_LON,
                           "coordinate_note": "Requested study point. The portal's "
                           "own selected point/grid cell may differ; see "
                           "portal_selected_point."},
        "portal_selected_point": {
            "latitude": args.portal_lat, "longitude": args.portal_lon,
            "note": args.portal_note or None,
            "recorded": args.portal_lat is not None and args.portal_lon is not None},
        "source": {
            "name": PORTAL_NAME, "urls": PORTAL_URLS,
            "method_paper": METHOD_PAPER,
            "contacts_listed_on_portal": list(PORTAL_CONTACTS),
        },
        "retrieval": {
            "method": "manual transcription from a signed-in portal session; "
                      "no automated extraction, no API, no scraping",
            "portal_access_date": args.portal_access_date,
            "operator": args.operator or None,
            "script_run_utc": run_ts,
            "input_file": input_info,
            "attached_source_files": attachments,
        },
        "access_investigation": {
            "date": INVESTIGATION_DATE,
            "findings": [
                "Public pages (Home, FAQ, Terms of Use, Contact Us) contain no "
                "IDF values and document no API, bulk download or export.",
                "The Login link redirects to an external OAuth identity "
                "provider (%s); the interactive map and tables are behind "
                "sign-in." % OBSERVED_OAUTH_HOST,
                "No data endpoints were documented or found, so none are used.",
                "The signed-in map, its table layout, units, exact duration "
                "list and baseline/projection period labels were not inspected "
                "by the investigation and are not assumed; they come from the "
                "supplied input only.",
            ],
            "probe_this_run": probe,
        },
        "portal_faq_statements": {"read_on": INVESTIGATION_DATE,
                                  "source_url": PORTAL_URLS["faq"],
                                  "statements": FAQ_STATEMENTS,
                                  "note": "Portal's own statements; not "
                                          "independently verified."},
        "dataset_contents": {
            "n_rows": n_rows,
            "groups": summary,
            "intensity_unit_policy": "absolute rainfall intensity in mm/h only",
            "values_modified_by_script": False,
            "derived_or_converted_values": "none (no daily-to-sub-hourly "
                                           "conversion, no interpolation)",
        },
        "validation": {
            "checks": [
                "required columns present",
                "dataset_type / scenario / period labelling consistent",
                "duration_h numeric, within documented %d-%d h, no sub-hourly"
                % (FAQ_DURATION_MIN_H, FAQ_DURATION_MAX_H),
                "return_period_years whole number in documented set %s"
                % list(FAQ_RETURN_PERIODS),
                "intensity finite and positive; unit explicit and mm/h",
                "no duplicate (group, duration, return period)",
                "complete duration x return-period grid per group",
                "intensity non-decreasing with return period and "
                "non-increasing with duration",
                "confidence limits bracket the intensity when present",
            ],
            "result": "passed",
            "warnings": warnings,
            "monotonic_checks_downgraded_to_warnings": bool(args.monotonic_warn_only),
            "undocumented_axes_allowed": bool(args.allow_undocumented_axes),
        },
        "limitations": LIMITATIONS,
        "file_sha256": file_hashes,
    }


def build_source_notes(args, run_ts, summary, n_rows, warnings, attachments,
                       input_info):
    L = []
    L.append("# IDF source notes - Bhayli, Vadodara (v%s)" % args.version)
    L.append("")
    L.append("**Status: PRELIMINARY design input.** Not verified local storm "
             "measurements. Not street-level rainfall for Bhayli.")
    L.append("")
    L.append("## Source")
    L.append("- Portal: %s - %s" % (PORTAL_NAME, PORTAL_URLS["home"]))
    L.append("- Method paper: %s" % METHOD_PAPER)
    L.append("- Study point requested: %s, %s (%s)" % (STUDY_LAT, STUDY_LON, STUDY_NAME))
    if args.portal_lat is not None and args.portal_lon is not None:
        L.append("- Point selected on the portal map (as reported by portal): "
                 "%s, %s" % (args.portal_lat, args.portal_lon))
    else:
        L.append("- Point selected on the portal map: NOT RECORDED. Add "
                 "--portal-lat/--portal-lon in a new version if it can be "
                 "confirmed.")
    if args.portal_note:
        L.append("- Operator note: %s" % args.portal_note)
    L.append("- Portal access date (when values were read): %s" % args.portal_access_date)
    L.append("- Script run (UTC): %s" % run_ts)
    L.append("")
    L.append("## Method")
    L.append("Manual transcription from a signed-in portal session into a CSV, "
             "then validated and organised by `%s`. No API, scraping or scripted "
             "login was used." % SCRIPT_NAME)
    L.append("")
    L.append("Why manual: on %s the public pages held no data and documented no "
             "API or export, and the Login link redirects to an external OAuth "
             "provider (%s). The portal's internal data endpoints are "
             "undocumented and were not used or guessed."
             % (INVESTIGATION_DATE, OBSERVED_OAUTH_HOST))
    L.append("")
    L.append("Input file: `%s` (sha256 `%s`). The unmodified copy is preserved "
             "as `idf_source_input_as_provided.csv`." % (input_info["name"], input_info["sha256"]))
    if attachments:
        L.append("")
        L.append("Attached source files (in `source_files/`):")
        for a in attachments:
            L.append("- `%s` (sha256 `%s`)" % (a["name"], a["sha256"]))
    L.append("")
    L.append("## Contents of this version")
    L.append("%d rows in `idf_values.csv`. Intensity unit: mm/h (absolute rainfall "
             "intensity only)." % n_rows)
    L.append("")
    L.append("| dataset | scenario | baseline | projection | statistic | rows | durations (h) | return periods (y) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for g in summary:
        L.append("| %s | %s | %s | %s | %s | %d | %s | %s |" % (
            g["dataset_type"], g["scenario"], g["baseline_period"],
            g["projection_period"] or "-", g["statistic"] or "-", g["n_rows"],
            ", ".join(g["durations_h"]),
            ", ".join(str(x) for x in g["return_periods_years"])))
    L.append("")
    L.append("## What the portal FAQ states (not independently verified)")
    L.append("- Durations 1 to 72 h; return periods 2, 5, 10, 25, 50, 100 y.")
    L.append("- Historical IDF from gauges plus gridded products, extreme-value "
             "analysis and scale-invariance relationships.")
    L.append("- Climate IDF: eight CMIP6 GCMs, bias-adjusted by Quantile Delta "
             "Mapping, scenarios SSP2-4.5 and SSP5-8.5, several future periods.")
    L.append("- Confidence intervals show sampling uncertainty only.")
    L.append("- Final design of critical infrastructure should also use "
             "site-specific observations and applicable standards.")
    L.append("")
    L.append("## Validation")
    L.append("Passed: numeric positive intensities, explicit mm/h units, documented "
             "duration/return-period axes, no sub-hourly durations, no duplicates, "
             "complete grids, monotonic in return period and duration, consistent "
             "dataset/scenario/period labels.")
    if warnings:
        L.append("")
        L.append("Warnings:")
        for w in warnings:
            L.append("- %s" % w)
    L.append("")
    L.append("## Limitations")
    for i, lim in enumerate(LIMITATIONS, 1):
        L.append("%d. %s" % (i, lim))
    L.append("")
    L.append("## Not in this dataset")
    L.append("- No sub-hourly IDF values and no conversion from daily rainfall.")
    L.append("- No local gauge verification, no street-level or catchment-specific "
             "adjustment, no areal reduction.")
    L.append("- Nothing from outside the portal.")
    L.append("")
    L.append("## Contacts listed on the portal")
    for c in PORTAL_CONTACTS:
        L.append("- %s" % c)
    L.append("")
    return "\n".join(L)


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(
        description="Validate and organise manually extracted IIT Madras IDF "
                    "portal data for Bhayli into a new versioned directory. "
                    "Does not log in to, scrape or guess endpoints on the portal.")
    p.add_argument("--input", type=Path, help="CSV of manually extracted portal "
                   "tables (see --print-schema)")
    p.add_argument("--portal-access-date", help="Date (YYYY-MM-DD) the values "
                   "were read from the signed-in portal")
    p.add_argument("--portal-lat", type=float, help="Latitude the portal "
                   "reports for the selected point")
    p.add_argument("--portal-lon", type=float, help="Longitude the portal "
                   "reports for the selected point")
    p.add_argument("--portal-note", default="", help="Free-text note on what "
                   "was clicked/selected and the table titles shown")
    p.add_argument("--operator", default="", help="Name/initials of the person "
                   "who read the portal")
    p.add_argument("--attach", nargs="*", type=Path, default=[],
                   help="Screenshots/exports to preserve in source_files/")
    p.add_argument("--version", type=int, default=1, help="Output version "
                   "number (default 1 -> idf_design_rainfall_v1)")
    p.add_argument("--project-root", type=Path, help="Project root (default: "
                   "parent of the scripts folder holding this file)")
    p.add_argument("--no-probe", action="store_true", help="Skip the public "
                   "page probe (no network access)")
    p.add_argument("--probe-timeout", type=float, default=20.0)
    p.add_argument("--allow-undocumented-axes", action="store_true",
                   help="Downgrade durations/return periods outside the FAQ's "
                   "documented values from errors to warnings")
    p.add_argument("--monotonic-warn-only", action="store_true",
                   help="Downgrade monotonicity failures to warnings")
    p.add_argument("--print-schema", action="store_true",
                   help="Print the required input CSV schema and exit")
    return p


def resolve_root(args):
    if args.project_root:
        return args.project_root.resolve()
    here = Path(__file__).resolve().parent
    if here.name.lower() != "scripts":
        raise SystemExit("Cannot infer project root: this script is not in a "
                         "'scripts' folder. Pass --project-root.")
    return here.parent


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.print_schema:
        print(schema_text())
        return EXIT_OK
    if args.version < 1:
        print("--version must be >= 1")
        return EXIT_BAD_ARGS

    root = resolve_root(args)
    log = RunLog()
    run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    log.add("%s v%s started. project_root=%s python=%s"
            % (SCRIPT_NAME, SCRIPT_VERSION, root, platform.python_version()))

    # ---- no input: report what is needed, write nothing -----------------
    if args.input is None:
        if not args.no_probe:
            run_probe(log, args.probe_timeout)
        print(access_requirements_text())
        return EXIT_NO_INPUT

    # ---- argument checks ---------------------------------------------------
    if not args.portal_access_date:
        print("--portal-access-date (YYYY-MM-DD) is required with --input: the "
              "retrieval date must be the day the portal was read.")
        return EXIT_BAD_ARGS
    try:
        access_date = date.fromisoformat(args.portal_access_date)
    except ValueError:
        print("--portal-access-date must be YYYY-MM-DD.")
        return EXIT_BAD_ARGS
    if access_date > datetime.now(timezone.utc).date():
        print("--portal-access-date is in the future.")
        return EXIT_BAD_ARGS
    for name, val, lo, hi in (("--portal-lat", args.portal_lat, -90, 90),
                              ("--portal-lon", args.portal_lon, -180, 180)):
        if val is not None and not (lo <= val <= hi):
            print("%s out of range." % name)
            return EXIT_BAD_ARGS
    if (args.portal_lat is None) != (args.portal_lon is None):
        print("Give both --portal-lat and --portal-lon, or neither.")
        return EXIT_BAD_ARGS
    if not args.input.is_file():
        print("Input file not found: %s" % args.input)
        return EXIT_BAD_ARGS
    att_names = [a.name for a in args.attach]
    if len(set(att_names)) != len(att_names):
        print("--attach files must have unique file names.")
        return EXIT_BAD_ARGS
    for a in args.attach:
        if not a.is_file():
            print("Attachment not found: %s" % a)
            return EXIT_BAD_ARGS

    # ---- never overwrite ---------------------------------------------------
    out_dir = (root / "data" / "processed" / "bhayli" / "engineering"
               / ("idf_design_rainfall_v%d" % args.version))
    if out_dir.exists():
        print("STOP: output directory already exists and will not be modified:\n"
              "  %s\n"
              "Re-run with --version %d to create a new versioned directory."
              % (out_dir, args.version + 1))
        return EXIT_OUTPUT_EXISTS

    if args.portal_lat is None:
        log.add("WARNING: portal-selected point not recorded (--portal-lat/--portal-lon).")

    # ---- probe -----------------------------------------------------------
    probe = None
    if args.no_probe:
        log.add("Portal probe skipped (--no-probe).")
    else:
        probe = run_probe(log, args.probe_timeout)

    # ---- read + validate -------------------------------------------------
    input_bytes = args.input.read_bytes()
    input_info = {"name": args.input.name, "path_as_given": str(args.input),
                  "sha256": sha256_bytes(input_bytes), "bytes": len(input_bytes)}
    log.add("Input: %s sha256=%s" % (args.input, input_info["sha256"]))
    try:
        header, rows = read_input_rows(args.input)
    except (ValueError, csv.Error, UnicodeDecodeError) as exc:
        log.add("STOP: cannot read input: %s" % exc)
        return EXIT_BAD_ARGS
    log.add("Read %d data rows." % len(rows))

    records, errors, warnings = validate(
        header, rows, args.allow_undocumented_axes, args.monotonic_warn_only)
    for w in warnings:
        log.add("WARNING: %s" % w)
    if errors:
        log.add("VALIDATION FAILED (%d problem(s)). Nothing was written." % len(errors))
        for e in errors:
            log.add("  ERROR: %s" % e)
        return EXIT_VALIDATION
    log.add("Validation passed: %d rows." % len(records))

    summary = summarise(records)
    for g in summary:
        log.add("  group: %s | %s | baseline=%s | projection=%s | statistic=%s | "
                "rows=%d" % (g["dataset_type"], g["scenario"], g["baseline_period"],
                             g["projection_period"], g["statistic"], g["n_rows"]))

    # ---- write (new directory only, exclusive-create files) ----------------
    try:
        out_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        print("STOP: output directory appeared during the run: %s" % out_dir)
        return EXIT_OUTPUT_EXISTS
    except OSError as exc:
        print("STOP: cannot create output directory: %s" % exc)
        return EXIT_WRITE_FAILED

    try:
        hashes = {}
        csv_path = out_dir / "idf_values.csv"
        n_rows = write_values_csv(csv_path, records, args)
        hashes["idf_values.csv"] = sha256_file(csv_path)
        log.add("Wrote idf_values.csv (%d rows)" % n_rows)

        raw_path = out_dir / "idf_source_input_as_provided.csv"
        with open(str(raw_path), "xb") as fh:
            fh.write(input_bytes)
        hashes[raw_path.name] = sha256_file(raw_path)
        log.add("Preserved unmodified input as %s" % raw_path.name)

        attachments = []
        if args.attach:
            att_dir = out_dir / "source_files"
            att_dir.mkdir(exist_ok=False)
            for a in args.attach:
                dest = att_dir / a.name
                with open(str(a), "rb") as src, open(str(dest), "xb") as dst:
                    shutil.copyfileobj(src, dst)
                h = sha256_file(dest)
                attachments.append({"name": a.name, "sha256": h,
                                    "path_as_given": str(a)})
                hashes["source_files/" + a.name] = h
                log.add("Preserved attachment source_files/%s" % a.name)

        notes = build_source_notes(args, run_ts, summary, n_rows, warnings,
                                   attachments, input_info)
        notes_path = out_dir / "idf_source_notes.md"
        with open(str(notes_path), "x", encoding="utf-8", newline="\n") as fh:
            fh.write(notes)
        hashes["idf_source_notes.md"] = sha256_file(notes_path)
        log.add("Wrote idf_source_notes.md")

        meta = build_metadata(args, run_ts, out_dir, summary, n_rows,
                              input_info, attachments, probe, warnings, hashes)
        meta_path = out_dir / "idf_metadata.json"
        with open(str(meta_path), "x", encoding="utf-8", newline="\n") as fh:
            json.dump(meta, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        hashes["idf_metadata.json"] = sha256_file(meta_path)
        log.add("Wrote idf_metadata.json")

        log.add("SHA-256 of written files:")
        for k, v in sorted(hashes.items()):
            log.add("  %s  %s" % (v, k))
        log.add("DONE. Output directory: %s" % out_dir)
        log.add("Reminder: preliminary design input; not verified local storm "
                "measurements; not street-level rainfall.")
        with open(str(out_dir / "download_log.txt"), "x", encoding="utf-8",
                  newline="\n") as fh:
            fh.write("\n".join(log.lines) + "\n")
    except (OSError, FileExistsError) as exc:
        print("WRITE FAILED: %s\nThe directory %s may be partially written; do "
              "not use it. Re-run with --version %d."
              % (exc, out_dir, args.version + 1))
        return EXIT_WRITE_FAILED

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
