
from pathlib import Path
import json
import math

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/rainfall/gujarat_sw_gw"
OUT = ROOT / "data/processed/bhayli/engineering/rainfall_temporal_quality_audit_v1"

LAT0, LON0 = 22.29052, 73.12697
RADIUS_KM = 100

FILES = [
    RAW / "rainfall_tel_hr_gujarat-sw-gw_gj_1991_2020.csv",
    RAW / "rainfall_tel_hr_gujarat_sw_gw_gj_2021_2025.csv",
]

REQUIRED = [
    "Station", "District", "Latitude", "Longitude",
    "Data Acquisition Time", "Telemetry Hourly Rainfall (mm)"
]


def haversine_km(lat, lon):
    p1 = math.radians(LAT0)
    p2 = math.radians(lat)
    dp = math.radians(lat - LAT0)
    dl = math.radians(lon - LON0)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(a))


def main():
    if OUT.exists():
        raise FileExistsError(
            f"Output already exists; refusing to overwrite: {OUT}"
        )

    frames = []

    for path in FILES:
        if not path.exists():
            raise FileNotFoundError(path)

        print(f"Reading {path.name} ...")
        for chunk in pd.read_csv(path, chunksize=200_000):
            missing = [c for c in REQUIRED if c not in chunk.columns]
            if missing:
                raise ValueError(f"Missing columns in {path.name}: {missing}")

            chunk["Latitude"] = pd.to_numeric(chunk["Latitude"], errors="coerce")
            chunk["Longitude"] = pd.to_numeric(chunk["Longitude"], errors="coerce")

            valid_coords = chunk["Latitude"].notna() & chunk["Longitude"].notna()
            chunk = chunk.loc[valid_coords].copy()

            chunk["distance_km"] = [
                haversine_km(lat, lon)
                for lat, lon in zip(chunk["Latitude"], chunk["Longitude"])
            ]
            chunk = chunk.loc[chunk["distance_km"] <= RADIUS_KM].copy()

            if chunk.empty:
                continue

            chunk["period_file"] = path.name
            chunk["timestamp"] = pd.to_datetime(
                chunk["Data Acquisition Time"],
                format="%d-%m-%Y %H:%M",
                errors="coerce"
            )
            chunk["rain_mm"] = pd.to_numeric(
                chunk["Telemetry Hourly Rainfall (mm)"],
                errors="coerce"
            )
            frames.append(chunk)

    if not frames:
        raise RuntimeError("No records found within 100 km.")

    data = pd.concat(frames, ignore_index=True)
    data = data.loc[data["timestamp"].notna()].copy()

    results = []
    event_results = []

    group_cols = ["period_file", "Station", "District", "Latitude", "Longitude"]

    for keys, group in data.groupby(group_cols, dropna=False):
        period_file, station, district, lat, lon = keys
        group = group.sort_values("timestamp")

        timestamps = group["timestamp"]
        rainfall = group["rain_mm"]

        valid_rain = rainfall.dropna()
        negative_count = int((valid_rain < 0).sum())

        # Duplicate timestamps are retained in the audit count.
        duplicate_rows = int(timestamps.duplicated(keep=False).sum())
        unique = group.groupby("timestamp")["rain_mm"].median().sort_index()

        start = unique.index.min()
        end = unique.index.max()
        expected = int((end - start).total_seconds() // 3600) + 1
        observed = int(len(unique))
        missing_hours = max(0, expected - observed)
        coverage = observed / expected if expected else None

        diffs = unique.index.to_series().diff().dropna()
        gaps = diffs[diffs > pd.Timedelta(hours=1)]
        max_gap = (
            diffs.max().total_seconds() / 3600
            if len(diffs) else 0
        )

        # Only complete, consecutive hourly windows count.
        hourly = unique.asfreq("h")
        rolling_max = {}
        for window in (3, 6, 24):
            sums = hourly.rolling(window=window, min_periods=window).sum()
            rolling_max[f"max_{window}h_mm"] = (
                float(sums.max()) if sums.notna().any() else None
            )

        distance = haversine_km(float(lat), float(lon))

        row = {
            "period_file": period_file,
            "station": station,
            "district": district,
            "latitude": float(lat),
            "longitude": float(lon),
            "distance_km": round(distance, 3),
            "record_count": int(len(group)),
            "unique_timestamps": observed,
            "duplicate_rows": duplicate_rows,
            "start": str(start),
            "end": str(end),
            "expected_hourly_slots": expected,
            "missing_hour_slots": missing_hours,
            "hourly_slot_coverage_pct": round(coverage * 100, 2),
            "gaps_over_1h": int(len(gaps)),
            "longest_timestamp_gap_hours": round(max_gap, 2),
            "missing_rainfall_values": int(rainfall.isna().sum()),
            "negative_rainfall_values": negative_count,
            "maximum_recorded_1h_mm": (
                float(valid_rain.max()) if len(valid_rain) else None
            ),
            "median_recorded_rainfall_mm": (
                float(valid_rain.median()) if len(valid_rain) else None
            ),
            **rolling_max,
        }
        results.append(row)

        event_results.append({
            "period_file": period_file,
            "station": station,
            "district": district,
            "distance_km": round(distance, 3),
            "max_1h_mm": row["maximum_recorded_1h_mm"],
            **rolling_max,
        })

    audit = pd.DataFrame(results).sort_values(
        ["distance_km", "period_file", "station"]
    )
    events = pd.DataFrame(event_results).sort_values(
        "distance_km"
    )

    OUT.mkdir(parents=True, exist_ok=False)
    audit.to_csv(OUT / "station_temporal_quality.csv", index=False)
    events.to_csv(OUT / "station_observed_rainfall_extremes.csv", index=False)

    summary = {
        "study_centre": {"latitude": LAT0, "longitude": LON0},
        "screening_radius_km": RADIUS_KM,
        "station_period_entries": len(audit),
        "unique_station_names": int(audit["station"].nunique()),
        "source_files": [p.name for p in FILES],
        "duplicate_timestamp_rows_total": int(audit["duplicate_rows"].sum()),
        "negative_rainfall_records_total": int(
            audit["negative_rainfall_values"].sum()
        ),
        "important_interpretation": [
            "Coverage is observed unique timestamps divided by elapsed hourly slots.",
            "This is not proof of instrument uptime or complete rainfall capture.",
            "Duplicate timestamp rainfall values are reduced using the median for rolling calculations.",
            "Rolling totals require consecutive hourly timestamps.",
            "Telemetry extremes are observed records, not design-storm IDF estimates.",
            "Station proximity alone does not establish spatial representativeness."
        ]
    }

    (OUT / "audit_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

    print("\n=== AUDIT SUMMARY ===")
    print(json.dumps(summary, indent=2))

    print("\n=== NEAREST STATION-PERIOD RESULTS ===")
    columns = [
        "station", "period_file", "distance_km",
        "record_count", "hourly_slot_coverage_pct",
        "duplicate_rows", "maximum_recorded_1h_mm",
        "max_3h_mm", "max_6h_mm", "max_24h_mm"
    ]
    print(audit[columns].head(25).to_string(index=False))

    print(f"\nSaved outputs: {OUT}")


if __name__ == "__main__":
    main()
