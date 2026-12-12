#!/usr/bin/env python3
"""Audit measured hardware bench-test records; never fabricate missing observations."""

from __future__ import annotations

import argparse
import csv
import json
import math
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data/validation/hardware_validation_observations.csv"
REQUIRED_COLUMNS = {
    "observation_id",
    "test_id",
    "device_id",
    "component_model",
    "hardware_revision",
    "observed_at_utc",
    "test_type",
    "operating_mode",
    "reference_distance_cm",
    "measured_distance_cm",
    "supply_voltage_v",
    "supply_current_ma",
    "daily_mode_duration_seconds",
    "radio_distance_m",
    "packets_sent",
    "packets_received",
    "expected_system_state",
    "observed_system_state",
    "trigger_condition",
    "acceptance_limit",
    "acceptance_limit_unit",
    "acceptance_limit_source",
    "calibration_reference_id",
    "operator",
    "raw_evidence_path",
}
TEST_TYPES = {"sensor_calibration", "power_mode", "radio_link", "fail_safe"}
POWER_MODES = {"sleep", "measure", "transmit", "receive"}
FAIL_SAFE_TRIGGERS = {"stale_reading", "feed_outage", "corrupt_payload"}


def number(row: dict[str, str], field: str, positive: bool = False) -> float:
    try:
        value = float(row.get(field, ""))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"{field} must be finite" + (" and > 0" if positive else ""))
    return value


def parse_utc(value: str) -> None:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    offset = parsed.utcoffset()
    if offset is None or offset.total_seconds() != 0:
        raise ValueError("observed_at_utc must include a UTC timezone")


def audit_observations(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "schema_version": 1,
            "audit_type": "hardware_bench_validation",
            "status": "pending",
            "observation_count": 0,
            "records": [],
            "errors": [],
            "limitations": [
                "No measured hardware observations have been supplied.",
                (
                    "A software audit cannot establish sensor accuracy, power autonomy, "
                    "radio coverage, or weather resistance."
                ),
            ],
        }

    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames or []))
        rows = list(reader)
    errors: list[str] = []
    if missing:
        errors.append("missing columns: " + ", ".join(missing))
    ids = [row.get("observation_id", "").strip() for row in rows]
    if any(not value for value in ids):
        errors.append("every row requires an observation_id")
    duplicates = sorted({value for value in ids if value and ids.count(value) > 1})
    if duplicates:
        errors.append("duplicate observation_id values: " + ", ".join(duplicates))

    records: list[dict[str, Any]] = []
    sensor_signed_errors: list[float] = []
    power_by_mode: dict[str, list[dict[str, float]]] = {}
    radio_by_distance: dict[float, list[float]] = {}
    for line, row in enumerate(rows, start=2):
        prefix = f"line {line} ({row.get('observation_id') or 'no id'})"
        record_errors: list[str] = []
        try:
            parse_utc(row.get("observed_at_utc", "").strip())
        except ValueError as exc:
            record_errors.append(str(exc))
        for field in (
            "test_id",
            "device_id",
            "component_model",
            "hardware_revision",
            "operator",
            "raw_evidence_path",
        ):
            if not row.get(field, "").strip():
                record_errors.append(f"{field} is required")

        kind = row.get("test_type", "").strip()
        if kind not in TEST_TYPES:
            record_errors.append(f"unsupported test_type {kind!r}")
        result: dict[str, Any] = {
            "observation_id": row.get("observation_id", ""),
            "test_id": row.get("test_id", ""),
            "device_id": row.get("device_id", ""),
            "test_type": kind,
            "status": "invalid" if record_errors else "recorded",
            "errors": record_errors,
        }
        try:
            if kind == "sensor_calibration":
                reference = number(row, "reference_distance_cm", positive=True)
                measured = number(row, "measured_distance_cm", positive=True)
                limit = number(row, "acceptance_limit")
                if limit <= 0 or row.get("acceptance_limit_unit", "").strip() != "cm":
                    raise ValueError("sensor acceptance limit must be positive and expressed in cm")
                if not row.get("acceptance_limit_source", "").strip():
                    raise ValueError("sensor acceptance_limit_source is required")
                if not row.get("calibration_reference_id", "").strip():
                    raise ValueError("calibration_reference_id is required")
                signed_error = measured - reference
                error = abs(signed_error)
                sensor_signed_errors.append(signed_error)
                result.update(
                    {
                        "reference_distance_cm": reference,
                        "measured_distance_cm": measured,
                        "signed_error_cm": signed_error,
                        "absolute_error_cm": error,
                        "acceptance_limit_cm": limit,
                    }
                )
                result["status"] = "pass" if error <= limit else "fail"
                if error > limit:
                    record_errors.append(
                        f"absolute sensor error {error:.3f} cm exceeds {limit:.3f} cm"
                    )
            elif kind == "power_mode":
                voltage = number(row, "supply_voltage_v", positive=True)
                current = number(row, "supply_current_ma", positive=True)
                seconds = number(row, "daily_mode_duration_seconds")
                if not 0 <= seconds <= 86400:
                    raise ValueError("daily mode duration must be between 0 and 86400 seconds")
                mode = row.get("operating_mode", "").strip().lower()
                if mode not in POWER_MODES:
                    raise ValueError(f"operating_mode must be one of {sorted(POWER_MODES)}")
                energy = voltage * current / 1000 * seconds / 3600
                power_by_mode.setdefault(mode, []).append(
                    {
                        "voltage_v": voltage,
                        "current_ma": current,
                        "daily_mode_duration_seconds": seconds,
                        "energy_wh": energy,
                    }
                )
                result.update({"operating_mode": mode, "estimated_daily_energy_wh": energy})
                result["status"] = "measured"
            elif kind == "radio_link":
                sent = int(number(row, "packets_sent", positive=True))
                received = int(number(row, "packets_received"))
                limit = number(row, "acceptance_limit")
                if not 0 <= received <= sent:
                    raise ValueError("packets received must be between zero and packets sent")
                distance = number(row, "radio_distance_m", positive=True)
                if not 0 <= limit <= 100 or row.get("acceptance_limit_unit", "").strip() != "%":
                    raise ValueError("radio acceptance limit must be between 0 and 100 percent")
                if not row.get("acceptance_limit_source", "").strip():
                    raise ValueError("radio acceptance_limit_source is required")
                loss = 100 * (sent - received) / sent
                radio_by_distance.setdefault(distance, []).append(loss)
                result.update(
                    {
                        "radio_distance_m": distance,
                        "packet_loss_percent": loss,
                        "acceptance_limit_percent": limit,
                    }
                )
                result["status"] = "pass" if loss <= limit else "fail"
                if loss > limit:
                    record_errors.append(f"packet loss {loss:.2f}% exceeds {limit:.2f}%")
            elif kind == "fail_safe":
                expected = row.get("expected_system_state", "").strip().upper()
                observed = row.get("observed_system_state", "").strip().upper()
                trigger = row.get("trigger_condition", "").strip().lower()
                if trigger not in FAIL_SAFE_TRIGGERS:
                    raise ValueError(f"trigger must be one of {sorted(FAIL_SAFE_TRIGGERS)}")
                if not expected or not observed:
                    raise ValueError("expected and observed system states are required")
                if expected != "UNKNOWN":
                    raise ValueError("stale, outage and corrupt-input tests must expect UNKNOWN")
                result.update(
                    {
                        "trigger_condition": trigger,
                        "expected_system_state": expected,
                        "observed_system_state": observed,
                    }
                )
                result["status"] = "pass" if expected == observed else "fail"
                if expected != observed:
                    record_errors.append(
                        f"observed state {observed!r} differs from expected {expected!r}"
                    )
        except (ValueError, OverflowError) as exc:
            record_errors.append(str(exc))
            result["status"] = "invalid"
        result["errors"] = record_errors
        errors.extend(f"{prefix}: {message}" for message in record_errors)
        records.append(result)

    present = {r["test_type"] for r in records if r["status"] != "invalid"}
    missing_types = sorted(TEST_TYPES - present)
    sensor = [
        r for r in records if r["test_type"] == "sensor_calibration" and r["status"] != "invalid"
    ]
    radio = [r for r in records if r["test_type"] == "radio_link" and r["status"] != "invalid"]
    power_modes = {r.get("operating_mode") for r in records if r["test_type"] == "power_mode"}
    triggers = {r.get("trigger_condition") for r in records if r["test_type"] == "fail_safe"}
    gaps = []
    if len(sensor) < 30:
        gaps.append(f"sensor calibration requires 30 paired observations; found {len(sensor)}")
    if len({r.get("reference_distance_cm") for r in sensor}) < 3:
        gaps.append("sensor calibration must cover at least three distinct reference distances")
    if len({r.get("radio_distance_m") for r in radio}) < 3:
        gaps.append("radio testing requires at least three distinct distance records")
    if not POWER_MODES.issubset(power_modes):
        gaps.append("power tests must cover sleep, measure, transmit and receive")
    if not FAIL_SAFE_TRIGGERS.issubset(triggers):
        gaps.append("fail-safe tests must cover stale reading, feed outage and corrupt payload")
    if missing_types:
        gaps.append("missing test types: " + ", ".join(missing_types))

    failed = any(r["status"] == "fail" for r in records)
    invalid = any(r["status"] == "invalid" for r in records)
    status = "fail" if failed or invalid or errors else ("incomplete" if gaps else "pass")

    absolute_errors = sorted(abs(value) for value in sensor_signed_errors)
    sensor_metrics = None
    if sensor_signed_errors:
        count = len(sensor_signed_errors)
        sensor_metrics = {
            "observation_count": count,
            "bias_cm": mean(sensor_signed_errors),
            "mae_cm": mean(absolute_errors),
            "rmse_cm": math.sqrt(mean(value * value for value in sensor_signed_errors)),
            "p95_absolute_error_cm": absolute_errors[math.ceil(0.95 * count) - 1],
            "maximum_absolute_error_cm": max(absolute_errors),
        }

    power_metrics = {}
    for mode, measurements in sorted(power_by_mode.items()):
        power_metrics[mode] = {
            "replicate_count": len(measurements),
            "mean_voltage_v": mean(item["voltage_v"] for item in measurements),
            "mean_current_ma": mean(item["current_ma"] for item in measurements),
            "mean_daily_energy_wh": mean(item["energy_wh"] for item in measurements),
        }
    total_daily_energy = (
        sum(item["mean_daily_energy_wh"] for item in power_metrics.values())
        if power_metrics
        else None
    )

    radio_metrics = {
        str(distance): {
            "test_count": len(losses),
            "mean_packet_loss_percent": mean(losses),
            "maximum_packet_loss_percent": max(losses),
        }
        for distance, losses in sorted(radio_by_distance.items())
    }
    fail_safe_records = [r for r in records if r["test_type"] == "fail_safe"]
    fail_safe_metrics = {
        "scenario_count": len(fail_safe_records),
        "passed_count": sum(r["status"] == "pass" for r in fail_safe_records),
        "failed_count": sum(r["status"] == "fail" for r in fail_safe_records),
    }
    return {
        "schema_version": 1,
        "audit_type": "hardware_bench_validation",
        "status": status,
        "input": str(path),
        "observation_count": len(rows),
        "test_type_counts": {
            kind: sum(row.get("test_type") == kind for row in rows) for kind in sorted(TEST_TYPES)
        },
        "completeness_gaps": gaps,
        "metrics": {
            "sensor_calibration": sensor_metrics,
            "power_budget": {
                "by_mode": power_metrics,
                "estimated_total_daily_energy_wh": total_daily_energy,
            },
            "radio_link": {"by_distance_m": radio_metrics},
            "fail_safe": fail_safe_metrics,
        },
        "records": records,
        "errors": errors,
        "limitations": [
            (
                "A passing audit validates only submitted bench records against "
                "declared acceptance limits."
            ),
            (
                "It does not certify installation safety, ingress protection, radio "
                "regulatory compliance or field reliability."
            ),
            (
                "Acceptance limits must be justified before testing from the exact "
                "component revision and pilot requirements."
            ),
            "Bench results are not evidence of performance during real floods.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path, default=DEFAULT_INPUT)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "reports/hardware_validation_audit/hardware_validation_audit.json",
    )
    args = parser.parse_args()
    report = audit_observations(args.observations)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "status": report["status"],
                "observation_count": report["observation_count"],
                "completeness_gaps": report.get("completeness_gaps", []),
                "errors": report["errors"],
            },
            indent=2,
        )
    )
    if report["status"] == "fail":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
