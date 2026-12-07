from pathlib import Path
import geopandas as gpd
import pandas as pd
import json

root = Path(".")
pbf = root / "data/raw/osm_extracts/western-zone-latest.osm.pbf"
candidates = root / "data/processed/bhayli/engineering/candidate_site_prioritisation_v1/candidate_sites_30m.csv"

print("PBF exists:", pbf.exists())
print("Candidates exist:", candidates.exists())

print("\n--- CURRENT AUDIT SCRIPT: EXTRACTION AND FILTERING ---")
script = Path("scripts/audit_bhayli_p1_local_spatial.py")
lines = script.read_text(encoding="utf-8").splitlines()
for i, line in enumerate(lines, 1):
    if 1 <= i <= 125:
        print(f"{i:03}: {line}")

print("\n--- CANDIDATE CSV ---")
d = pd.read_csv(candidates)
print("Rows:", len(d))
print("Columns:", list(d.columns))
p1 = d[d["priority_tier"].astype(str).str.upper() == "P1"]
print("P1 rows:", len(p1))
print(p1[["candidate_id", "longitude", "latitude"]].to_string(index=False))

print("\n--- EXISTING LOCAL TEST SCRIPT ---")
test = Path("scripts/test_bhayli_local_pbf_query.py")
if test.exists():
    for i, line in enumerate(test.read_text(encoding="utf-8").splitlines(), 1):
        print(f"{i:03}: {line}")
