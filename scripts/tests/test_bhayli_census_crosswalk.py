from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_bhayli_census_crosswalk import EXPECTED, FIELDS, validate_crosswalk  # noqa: E402


def row(**updates):
    result = {field: "" for field in FIELDS}
    result.update(EXPECTED)
    result.update({
        "producer": "Office of the Registrar General and Census Commissioner India",
        "workbook_name": "DDW_PCA2419_2011_MDDS with UI.xlsx",
        "workbook_archived": "false",
        "project_circle_spatial_match": "pending",
        "benchmark_status": "pending_official_workbook_extraction",
    })
    result.update(updates)
    return result


def test_catalog_crosswalk_is_valid_without_invented_population():
    result = validate_crosswalk([row()])
    assert result["status"] == "valid"
    assert result["population_values_present"] is False
    assert result["spatial_match_status"] == "pending"


def test_rejects_wrong_location_code_and_duplicate_rows():
    result = validate_crosswalk([row(full_census_location_code="wrong"), row()])
    assert result["status"] == "invalid"
    assert any("full_census_location_code" in error for error in result["errors"])
    assert any("exactly one" in error for error in result["errors"])


def test_population_requires_archived_source_checksum_and_verified_status():
    result = validate_crosswalk([row(population_total="8750")])
    assert result["status"] == "invalid"
    assert any("workbook_archived=true" in error for error in result["errors"])
    assert any("SHA-256" in error for error in result["errors"])
    assert any("verified_official_workbook_extraction" in error for error in result["errors"])


def test_verified_population_requires_consistent_sex_totals():
    result = validate_crosswalk([row(
        households="1929", population_total="8750", population_male="4400",
        population_female="4300", workbook_archived="true",
        workbook_sha256="a" * 64,
        benchmark_status="verified_official_workbook_extraction",
    )])
    assert result["status"] == "valid"
    invalid = validate_crosswalk([row(
        population_total="8750", population_male="4400", population_female="4301",
        workbook_archived="true", workbook_sha256="a" * 64,
        benchmark_status="verified_official_workbook_extraction",
    )])
    assert invalid["status"] == "invalid"
    assert any("must equal" in error for error in invalid["errors"])


def test_rejects_non_integer_and_negative_population_values():
    for value in ("-1", "12.5", "unknown"):
        result = validate_crosswalk([row(population_total=value)])
        assert result["status"] == "invalid"
