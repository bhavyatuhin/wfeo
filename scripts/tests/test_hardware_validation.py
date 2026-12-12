from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audit_hardware_validation import audit_observations  # noqa: E402

FIELDS = [
    "observation_id",
    "test_id",
    "device_id",
    "component_model",
    "hardware_revision",
    "firmware_commit",
    "observed_at_utc",
    "test_type",
    "operating_mode",
    "trial_number",
    "reference_distance_cm",
    "measured_distance_cm",
    "supply_voltage_v",
    "supply_current_ma",
    "daily_mode_duration_seconds",
    "radio_distance_m",
    "packets_sent",
    "packets_received",
    "rssi_db",
    "snr_db",
    "expected_system_state",
    "observed_system_state",
    "trigger_condition",
    "acceptance_limit",
    "acceptance_limit_unit",
    "acceptance_limit_source",
    "calibration_reference_id",
    "ambient_temperature_c",
    "relative_humidity_pct",
    "operator",
    "raw_evidence_path",
    "notes",
]


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def make_row(**values: str) -> dict[str, str]:
    base = {field: "" for field in FIELDS}
    base.update(
        {
            "observation_id": "obs-1",
            "test_id": "test-1",
            "device_id": "node-1",
            "component_model": "prototype",
            "hardware_revision": "rev-a",
            "observed_at_utc": "2026-12-12T08:00:00Z",
            "operator": "operator-1",
            "raw_evidence_path": "evidence/obs-1.jpg",
        }
    )
    base.update(values)
    return base


def test_missing_observations_remain_pending(tmp_path: Path):
    result = audit_observations(tmp_path / "not-collected.csv")
    assert result["status"] == "pending"
    assert result["observation_count"] == 0


def test_sensor_error_is_compared_to_predeclared_limit(tmp_path: Path):
    path = tmp_path / "observations.csv"
    write_rows(
        path,
        [
            make_row(
                test_type="sensor_calibration",
                reference_distance_cm="100",
                measured_distance_cm="101.2",
                acceptance_limit="1",
                acceptance_limit_unit="cm",
                acceptance_limit_source="component datasheet",
                calibration_reference_id="staff-gauge-01",
            )
        ],
    )
    result = audit_observations(path)
    assert result["status"] == "fail"
    assert round(result["records"][0]["absolute_error_cm"], 6) == 1.2


def test_power_energy_uses_measured_voltage_current_and_daily_duration(tmp_path: Path):
    path = tmp_path / "observations.csv"
    write_rows(
        path,
        [
            make_row(
                test_type="power_mode",
                operating_mode="sleep",
                supply_voltage_v="3.3",
                supply_current_ma="10",
                daily_mode_duration_seconds="86400",
            )
        ],
    )
    result = audit_observations(path)
    assert result["records"][0]["estimated_daily_energy_wh"] == 0.792
    assert result["status"] == "incomplete"


def test_radio_packet_loss_and_fail_safe_state_are_checked(tmp_path: Path):
    path = tmp_path / "observations.csv"
    write_rows(
        path,
        [
            make_row(
                test_type="radio_link",
                radio_distance_m="100",
                packets_sent="100",
                packets_received="90",
                acceptance_limit="5",
                acceptance_limit_unit="%",
                acceptance_limit_source="pilot requirement",
            ),
            make_row(
                observation_id="obs-2",
                test_type="fail_safe",
                expected_system_state="UNKNOWN",
                observed_system_state="WARNING",
                trigger_condition="feed_outage",
            ),
        ],
    )
    result = audit_observations(path)
    assert result["status"] == "fail"
    assert any("packet loss" in error for error in result["errors"])
    assert any("differs from expected" in error for error in result["errors"])


def test_utc_timestamp_and_duplicate_ids_are_enforced(tmp_path: Path):
    path = tmp_path / "observations.csv"
    write_rows(
        path,
        [
            make_row(observed_at_utc="2026-12-12T08:00:00+06:00"),
            make_row(observation_id="obs-1", observed_at_utc="2026-12-12T08:00:00Z"),
        ],
    )
    result = audit_observations(path)
    assert result["status"] == "fail"
    assert any("duplicate observation_id" in error for error in result["errors"])
    assert any("UTC timezone" in error for error in result["errors"])


def test_complete_bench_dataset_reports_aggregate_metrics(tmp_path: Path):
    path = tmp_path / "observations.csv"
    rows = []
    for index in range(30):
        reference = (50, 100, 150)[index % 3]
        rows.append(
            make_row(
                observation_id=f"sensor-{index}",
                test_id="sensor-calibration",
                test_type="sensor_calibration",
                reference_distance_cm=str(reference),
                measured_distance_cm=str(reference + 0.5),
                acceptance_limit="1",
                acceptance_limit_unit="cm",
                acceptance_limit_source="predeclared component requirement",
                calibration_reference_id="reference-01",
            )
        )
    for mode in ("sleep", "measure", "transmit", "receive"):
        rows.append(
            make_row(
                observation_id=f"power-{mode}",
                test_id=f"power-{mode}",
                test_type="power_mode",
                operating_mode=mode,
                supply_voltage_v="3.3",
                supply_current_ma="10",
                daily_mode_duration_seconds="21600",
            )
        )
    for distance in (50, 100, 150):
        rows.append(
            make_row(
                observation_id=f"radio-{distance}",
                test_id=f"radio-{distance}",
                test_type="radio_link",
                radio_distance_m=str(distance),
                packets_sent="100",
                packets_received="98",
                acceptance_limit="5",
                acceptance_limit_unit="%",
                acceptance_limit_source="predeclared pilot requirement",
            )
        )
    for trigger in ("stale_reading", "feed_outage", "corrupt_payload"):
        rows.append(
            make_row(
                observation_id=f"failsafe-{trigger}",
                test_id=f"failsafe-{trigger}",
                test_type="fail_safe",
                expected_system_state="UNKNOWN",
                observed_system_state="UNKNOWN",
                trigger_condition=trigger,
            )
        )

    write_rows(path, rows)
    result = audit_observations(path)

    assert result["status"] == "pass"
    sensor = result["metrics"]["sensor_calibration"]
    assert sensor["observation_count"] == 30
    assert sensor["bias_cm"] == 0.5
    assert sensor["mae_cm"] == 0.5
    assert sensor["rmse_cm"] == 0.5
    assert sensor["p95_absolute_error_cm"] == 0.5
    assert sensor["maximum_absolute_error_cm"] == 0.5
    assert round(result["metrics"]["power_budget"]["estimated_total_daily_energy_wh"], 6) == 0.792
    assert len(result["metrics"]["radio_link"]["by_distance_m"]) == 3
    assert result["metrics"]["fail_safe"]["passed_count"] == 3
