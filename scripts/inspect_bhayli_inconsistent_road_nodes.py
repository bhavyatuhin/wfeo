from pathlib import Path
import pandas as pd

base = Path("data/processed/bhayli/engineering/road_node_coordinate_audit_v1")

summary = pd.read_csv(base / "node_coordinate_spread_summary.csv")
details = pd.read_csv(base / "node_coordinate_spread_details.csv")

bad = summary[summary["max_pairwise_spread_m"] > 1].copy()
bad = bad.sort_values("max_pairwise_spread_m", ascending=False)

print("\nAFFECTED NODE SUMMARY")
print("=" * 90)
print(bad.to_string(index=False))

print("\nROAD SEGMENTS ASSOCIATED WITH EACH AFFECTED NODE")
print("=" * 90)

for row in bad.itertuples():
    node_id = str(row.node_id)
    records = details[details["node_id"].astype(str) == node_id]

    print(f"\nNODE: {node_id}")
    print(f"Maximum pairwise spread: {row.max_pairwise_spread_m:.3f} m")

    cols = [
        "endpoint", "way_id", "highway",
        "x", "y", "distance_from_mean_m"
    ]
    print(records[cols].to_string(index=False))

print("\nDiagnostic only. No files modified.")
