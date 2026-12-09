from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/rainfall/gujarat_sw_gw"
OUT = ROOT / "data/processed/bhayli/engineering/rainfall_station_qa_v2"
LAT0, LON0 = 22.29052, 73.12697
RADIUS_KM = 100
EXTREME_REVIEW_MM = 100.0
FILES = (
    RAW / "rainfall_tel_hr_gujarat-sw-gw_gj_1991_2020.csv",
    RAW / "rainfall_tel_hr_gujarat_sw_gw_gj_2021_2025.csv",
)
REQUIRED = (
    "Station", "District", "Latitude", "Longitude",
    "Data Acquisition Time", "Telemetry Hourly Rainfall (mm)",
)


def haversine_km(lat: float, lon: float) -> float:
    p1, p2 = math.radians(LAT0), math.radians(lat)
    dp, dl = math.radians(lat - LAT0), math.radians(lon - LON0)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(a))


def _safe_float(value: Any) -> float | None:
    parsed = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    return float(parsed) if pd.notna(parsed) else None


def audit_station_group(group: pd.DataFrame) -> dict[str, Any]:
    """Audit raw station records without deduplicating or summing rainfall."""
    timestamps = pd.to_datetime(group["Data Acquisition Time"], format="%d-%m-%Y %H:%M",
                                errors="coerce")
    rainfall = pd.to_numeric(group["Telemetry Hourly Rainfall (mm)"], errors="coerce")
    valid_times = timestamps.dropna()
    valid_rain = rainfall.dropna()
    duplicate_mask = valid_times.duplicated(keep=False)
    duplicate_timestamp_rows = int(duplicate_mask.sum())

    duplicate_conflicts = 0
    if duplicate_timestamp_rows:
        paired = pd.DataFrame({"timestamp": timestamps, "rainfall": rainfall}).dropna(
            subset=["timestamp"]
        )
        distinct_per_timestamp = paired.groupby("timestamp")["rainfall"].nunique(
            dropna=False
        )
        duplicate_conflicts = int(
            ((distinct_per_timestamp.index.isin(
                paired["timestamp"].value_counts().loc[lambda s: s > 1].index
            )) & (distinct_per_timestamp > 1)).sum()
        )

    unique_times = pd.DatetimeIndex(valid_times.unique()).sort_values()
    deltas = pd.Series(unique_times).diff().dropna()
    positive_deltas = deltas[deltas > pd.Timedelta(0)]
    median_interval_minutes = (
        float(positive_deltas.median().total_seconds() / 60)
        if not positive_deltas.empty else None
    )
    one_hour_interval_share = (
        float(((positive_deltas >= pd.Timedelta(minutes=45)) &
               (positive_deltas <= pd.Timedelta(minutes=75))).mean())
        if not positive_deltas.empty else None
    )
    interval_counts = {
        "under_15m": int((positive_deltas < pd.Timedelta(minutes=15)).sum()),
        "15m_to_under_45m": int(((positive_deltas >= pd.Timedelta(minutes=15)) &
                                 (positive_deltas < pd.Timedelta(minutes=45))).sum()),
        "45m_to_75m": int(((positive_deltas >= pd.Timedelta(minutes=45)) &
                           (positive_deltas <= pd.Timedelta(minutes=75))).sum()),
        "over_75m": int((positive_deltas > pd.Timedelta(minutes=75)).sum()),
    }

    negative_count = int((valid_rain < 0).sum())
    extreme_count = int((valid_rain > EXTREME_REVIEW_MM).sum())
    missing_count = int(rainfall.isna().sum())
    invalid_timestamp_count = int(timestamps.isna().sum())
    start = valid_times.min() if not valid_times.empty else pd.NaT
    end = valid_times.max() if not valid_times.empty else pd.NaT
    expected_hourly_slots = (
        int((end - start).total_seconds() // 3600) + 1
        if pd.notna(start) and pd.notna(end) else 0
    )
    unique_timestamp_count = int(len(unique_times))
    hourly_slot_coverage_pct = (
        round(unique_timestamp_count / expected_hourly_slots * 100, 2)
        if expected_hourly_slots and one_hour_interval_share is not None
        and one_hour_interval_share >= 0.90 else None
    )

    blockers = []
    if invalid_timestamp_count:
        blockers.append("unparsed_timestamps")
    if duplicate_timestamp_rows:
        blockers.append("duplicate_timestamps")
    if duplicate_conflicts:
        blockers.append("conflicting_duplicate_values")
    if negative_count:
        blockers.append("negative_rainfall_values")
    if missing_count:
        blockers.append("missing_rainfall_values")
    if extreme_count:
        blockers.append("extreme_values_require_provider_review")
    if one_hour_interval_share is None or one_hour_interval_share < 0.90:
        blockers.append("record_cadence_not_verified_as_hourly")

    return {
        "record_count": int(len(group)),
        "valid_timestamp_count": int(valid_times.size),
        "unique_timestamp_count": unique_timestamp_count,
        "invalid_timestamp_count": invalid_timestamp_count,
        "duplicate_timestamp_rows": duplicate_timestamp_rows,
        "duplicate_timestamp_groups_with_conflicts": duplicate_conflicts,
        "missing_rainfall_values": missing_count,
        "negative_rainfall_values": negative_count,
        "records_over_100mm_review_threshold": extreme_count,
        "maximum_recorded_value_mm": float(valid_rain.max()) if not valid_rain.empty else None,
        "median_recorded_value_mm": float(valid_rain.median()) if not valid_rain.empty else None,
        "first_timestamp_as_supplied": str(start) if pd.notna(start) else None,
        "last_timestamp_as_supplied": str(end) if pd.notna(end) else None,
        "expected_hourly_slots_for_coverage_only": expected_hourly_slots,
        "unique_timestamp_hourly_slot_coverage_pct": hourly_slot_coverage_pct,
        "hourly_coverage_status": (
            "descriptive_only_cadence_screen_passed"
            if hourly_slot_coverage_pct is not None
            else "not_calculated_cadence_not_verified"
        ),
        "median_observed_timestamp_interval_minutes": (
            round(median_interval_minutes, 2) if median_interval_minutes is not None else None
        ),
        "share_of_intervals_45_to_75_minutes": (
            round(one_hour_interval_share, 4) if one_hour_interval_share is not None else None
        ),
        "timestamp_interval_counts": interval_counts,
        "timezone_status": "unknown_provider_confirmation_required",
        "accumulation_semantics_status": "unknown_provider_confirmation_required",
        "station_qa_status": "blocked_pending_provider_and_station_review" if blockers
                              else "provisional_technical_screen_only",
        "blockers": blockers,
    }


def load_nearby_records(files: tuple[Path, ...], radius_km: float = RADIUS_KM) -> pd.DataFrame:
    frames = []
    for path in files:
        if not path.exists():
            raise FileNotFoundError(path)
        for chunk in pd.read_csv(path, chunksize=200_000):
            missing = [column for column in REQUIRED if column not in chunk.columns]
            if missing:
                raise ValueError(f"Missing columns in {path.name}: {missing}")
            chunk["Latitude"] = pd.to_numeric(chunk["Latitude"], errors="coerce")
            chunk["Longitude"] = pd.to_numeric(chunk["Longitude"], errors="coerce")
            chunk = chunk.dropna(subset=["Latitude", "Longitude"]).copy()
            chunk["distance_km"] = [
                haversine_km(float(lat), float(lon))
                for lat, lon in zip(chunk["Latitude"], chunk["Longitude"])
            ]
            chunk = chunk.loc[chunk["distance_km"] <= radius_km].copy()
            if not chunk.empty:
                chunk["source_file"] = path.name
                frames.append(chunk)
    if not frames:
        raise RuntimeError(f"No records found within {radius_km:g} km.")
    return pd.concat(frames, ignore_index=True)


def build_station_audit(data: pd.DataFrame) -> pd.DataFrame:
    # Group across source-file boundaries so duplicate timestamps split between
    # the two downloads are still detected.
    keys = ["Station", "District", "Latitude", "Longitude"]
    rows = []
    for identity, group in data.groupby(keys, dropna=False):
        station, district, latitude, longitude = identity
        result = audit_station_group(group)
        result.update({
            "station": str(station),
            "district": str(district),
            "latitude": float(latitude),
            "longitude": float(longitude),
            "distance_from_bhayli_km": round(
                haversine_km(float(latitude), float(longitude)), 3
            ),
            "source_files": sorted(group["source_file"].astype(str).unique().tolist()),
        })
        rows.append(result)
    return pd.DataFrame(rows).sort_values(
        ["distance_from_bhayli_km", "station"]
    ).reset_index(drop=True)


def build_station_identity_review(data: pd.DataFrame) -> pd.DataFrame:
    """Flag station labels associated with multiple rounded coordinate pairs.

    This is a reconciliation queue only: location variants remain separate in
    the station-level audit until the provider confirms identity or relocation.
    """
    columns = [
        "station", "district", "location_variant_count",
        "coordinate_variants", "source_files",
    ]
    work = data.copy()
    work["_station_key"] = (
        work["Station"].fillna("").astype(str).str.strip().str.casefold()
    )
    work["_district_key"] = (
        work["District"].fillna("").astype(str).str.strip().str.casefold()
    )
    work = work.loc[
        work["_station_key"].ne("")
        & work["_district_key"].ne("")
        & work["Latitude"].notna()
        & work["Longitude"].notna()
    ].copy()
    work["_latitude_key"] = work["Latitude"].astype(float).round(6)
    work["_longitude_key"] = work["Longitude"].astype(float).round(6)

    rows = []
    for _, group in work.groupby(["_station_key", "_district_key"], sort=True):
        locations = (
            group[["_latitude_key", "_longitude_key"]]
            .drop_duplicates()
            .sort_values(["_latitude_key", "_longitude_key"])
        )
        if len(locations) <= 1:
            continue
        coordinates = [
            {
                "latitude": float(latitude),
                "longitude": float(longitude),
            }
            for latitude, longitude in locations.itertuples(index=False, name=None)
        ]
        station_labels = [
            str(value).strip() for value in group["Station"].dropna()
        ]
        district_labels = [
            str(value).strip() for value in group["District"].dropna()
        ]
        station_labels.sort(key=str.casefold)
        district_labels.sort(key=str.casefold)
        rows.append(
            {
                "station": station_labels[0],
                "district": district_labels[0],
                "location_variant_count": len(coordinates),
                "coordinate_variants": json.dumps(coordinates, sort_keys=True),
                "source_files": json.dumps(
                    sorted(
                        group["source_file"]
                        .dropna()
                        .astype(str)
                        .unique()
                        .tolist()
                    )
                ),
            }
        )
    return pd.DataFrame(rows, columns=columns).sort_values(
        ["district", "station"]
    ).reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Conservative station-level QA for Gujarat hourly rainfall telemetry."
    )
    parser.add_argument("--radius-km", type=float, default=RADIUS_KM)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise FileExistsError(
            f"Output already exists; refusing to overwrite: {args.output_dir}"
        )
    data = load_nearby_records(FILES, args.radius_km)
    audit = build_station_audit(data)
    identity_review = build_station_identity_review(data)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    audit.to_csv(args.output_dir / "station_qa.csv", index=False)
    identity_review.to_csv(
        args.output_dir / "station_identity_review.csv", index=False
    )

    summary = {
        "study_area": "bhayli",
        "study_centre": {"latitude": LAT0, "longitude": LON0},
        "screening_radius_km": args.radius_km,
        "source_files": [path.name for path in FILES],
        "station_location_count": int(len(audit)),
        "station_labels_with_multiple_locations": int(len(identity_review)),
        "station_identity_review_policy": (
            "Coordinate variants are reported for provider reconciliation only. "
            "They are not merged or interpreted as confirmed relocations."
        ),
        "total_raw_records_screened": int(audit["record_count"].sum()),
        "stations_with_duplicate_timestamps": int(
            (audit["duplicate_timestamp_rows"] > 0).sum()
        ),
        "stations_with_conflicting_duplicate_values": int(
            (audit["duplicate_timestamp_groups_with_conflicts"] > 0).sum()
        ),
        "negative_rainfall_records": int(audit["negative_rainfall_values"].sum()),
        "missing_rainfall_records": int(audit["missing_rainfall_values"].sum()),
        "records_over_100mm_review_threshold": int(
            audit["records_over_100mm_review_threshold"].sum()
        ),
        "stations_with_unverified_hourly_cadence": int(
            (audit["share_of_intervals_45_to_75_minutes"].fillna(0) < 0.90).sum()
        ),
        "forcing_candidates": 0,
        "forcing_candidate_policy": (
            "No station is promoted to event forcing by this inventory audit. "
            "Provider-confirmed units, accumulation semantics, timezone, station "
            "metadata, calibration/maintenance history, and event-specific QA are "
            "required before a separate event-series review."
        ),
        "important_limitations": [
            "Raw timestamps are retained as supplied; timezone is not inferred.",
            "No duplicate values are averaged, median-reduced, or discarded.",
            "No rainfall records are summed or temporally disaggregated.",
            "The 100 mm per-record threshold is a review flag, not a physical impossibility limit.",
            "Hourly-slot coverage is descriptive only and does not establish sensor uptime.",
            "Station proximity does not establish spatial representativeness.",
            "No output is a validated event hyetograph or accepted model forcing.",
        ],
    }
    (args.output_dir / "audit_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
