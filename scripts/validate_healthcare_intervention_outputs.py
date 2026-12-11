from __future__ import annotations

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/processed/healthcare_intervention_optimisation_v1"


def validate_study(study_id: str) -> dict:
    summary_path = OUTPUT / f"{study_id}_intervention_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["study_id"] == study_id
    assert summary["analysis_version"] == "healthcare-intervention-optimisation-v1"
    assert summary["baseline_access"]["population_with_directed_healthcare_route"] > 0
    assert summary["candidate_connector_count"] >= 0
    assert summary["intervention_count"] == len(summary["interventions"])
    scenarios = summary["interventions"]
    ranks = [row["cost_independent_priority_rank"] for row in scenarios]
    assert sorted(ranks) == list(range(1, len(scenarios) + 1))
    for row in scenarios:
        baseline_distribution = row["baseline_route_distribution"]
        intervention_distribution = row["intervention_route_distribution"]
        baseline_total = sum(
            baseline_distribution["population_weight_by_route_class"].values()
        )
        intervention_total = sum(
            intervention_distribution["population_weight_by_route_class"].values()
        )
        graph_population = summary["baseline_access"]["population_weight_on_graph_nodes"]
        assert math.isclose(baseline_total, graph_population, rel_tol=1e-6)
        assert math.isclose(intervention_total, graph_population, rel_tol=1e-6)
        assert (
            intervention_distribution["single_route_population_weight"]
            <= baseline_distribution["single_route_population_weight"] + 1e-6
        )
        assert (
            intervention_distribution["two_or_more_route_population_weight"]
            >= baseline_distribution["two_or_more_route_population_weight"] - 1e-6
        )
        assert (
            intervention_distribution["no_directed_route_population_weight"]
            <= baseline_distribution["no_directed_route_population_weight"] + 1e-6
        )
        benefits = row["benefits"]
        assert benefits["population_weight_newly_reachable"] <= (
            baseline_distribution["no_directed_route_population_weight"] + 1e-6
        )
        assert benefits["population_weight_upgraded_from_one_to_two_or_more_routes"] <= (
            baseline_distribution["single_route_population_weight"] + 1e-6
        )
        assert (
            benefits["population_weighted_time_saved_person_minutes_comparable_reachable_origins"]
            >= -1e-6
        )
        assert row["hypothetical"] is True
        assert row["feasibility_status"].startswith("Not assessed")
        assert row["screened_critical_links_tested"] > 0
        assert row["benefits"]["population_weight_newly_reachable"] >= 0
        assert row["intervention_route_distribution"]["single_route_population_weight"] >= 0
        assert row["intervention_route_distribution"]["two_or_more_route_population_weight"] >= 0
        for value in row["benefits"].values():
            if isinstance(value, (int, float)):
                assert math.isfinite(value)
    with (OUTPUT / f"{study_id}_intervention_scenarios.csv").open(encoding="utf-8") as stream:
        scenario_rows = list(csv.DictReader(stream))
    assert len(scenario_rows) == len(scenarios)
    assert len({row["scenario_id"] for row in scenario_rows}) == len(scenario_rows)
    summary_by_id = {row["scenario_id"]: row for row in scenarios}
    for row in scenario_rows:
        source = summary_by_id[row["scenario_id"]]
        assert row["benefit_status"] == source["benefit_status"]
        assert math.isclose(
            float(row["intervention_single_route_population_weight"]),
            source["intervention_route_distribution"]["single_route_population_weight"],
            rel_tol=1e-6,
        )
        assert math.isclose(
            float(row["intervention_three_or_more_route_population_weight"]),
            source["intervention_route_distribution"]["three_or_more_route_population_weight"],
            rel_tol=1e-6,
        )
    with (OUTPUT / f"{study_id}_intervention_origin_benefits.csv").open(encoding="utf-8") as stream:
        origin_rows = list(csv.DictReader(stream))
    assert len(origin_rows) == len(scenarios) * sum(
        int(value)
        for value in summary["baseline_route_distribution"]["origin_node_counts"].values()
    )
    disruption_path = OUTPUT / f"{study_id}_intervention_disruption_comparison.csv"
    with disruption_path.open(encoding="utf-8") as stream:
        disruption_rows = list(csv.DictReader(stream))
    expected_disruptions = (
        len(scenarios) * scenarios[0]["screened_critical_links_tested"]
        if scenarios else 0
    )
    assert len(disruption_rows) == expected_disruptions
    for filename in (
        f"{study_id}_intervention_priorities.geojson",
        f"{study_id}_modelled_alternative_routes.geojson",
        f"{study_id}_intervention_benefit_origins.geojson",
    ):
        geo = json.loads((OUTPUT / filename).read_text(encoding="utf-8"))
        assert geo["type"] == "FeatureCollection"
        for feature in geo["features"]:
            assert feature["type"] == "Feature"
            assert feature["geometry"] is not None
            geometry_type = feature["geometry"]["type"]
            if filename.endswith("_intervention_priorities.geojson"):
                assert geometry_type == "LineString"
                assert feature["properties"]["hypothetical"] is True
                if (
                    feature["properties"]["intervention_type"]
                    == "hypothetical_bidirectional_connector"
                ):
                    assert (
                        feature["properties"]["origin_node"]
                        != feature["properties"]["anchor_node"]
                    )
            if filename.endswith("_modelled_alternative_routes.geojson"):
                assert geometry_type == "LineString"
                assert feature["properties"]["not_observed"] is True
            if filename.endswith("_intervention_benefit_origins.geojson"):
                assert geometry_type == "Point"
    return summary


def main() -> None:
    cross_path = OUTPUT / "intervention_optimisation_summary.json"
    cross = json.loads(cross_path.read_text(encoding="utf-8"))
    assert set(cross["studies"]) == {"savar", "bhayli"}
    studies = {study: validate_study(study) for study in ("savar", "bhayli")}
    assert (OUTPUT / "intervention_optimisation_report.md").stat().st_size > 100
    print(json.dumps({
        study: {
            "interventions": summary["intervention_count"],
            "connectors": summary["candidate_connector_count"],
            "top_priority": (
                summary["interventions"][0]["scenario_id"]
                if summary["interventions"] else None
            ),
        }
        for study, summary in studies.items()
    }, indent=2))


if __name__ == "__main__":
    main()
