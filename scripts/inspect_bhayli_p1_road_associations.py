from pathlib import Path
import pandas as pd

base = Path("data/processed/bhayli/engineering")

candidate_file = base / "candidate_site_prioritisation_v1/candidate_sites_30m.csv"
association_file = base / "remote_osm_local_audit_v1/p1_feature_associations.csv"

candidates = pd.read_csv(candidate_file)
associations = pd.read_csv(association_file)

print("Association columns:")
print(associations.columns.tolist())

ids = [
    "BHY-30M-C6941365ED",
    "BHY-30M-37070D13C7"
]

for cid in ids:
    c = candidates[candidates["candidate_id"] == cid].iloc[0]
    a = associations[associations["candidate_id"] == cid].copy()

    print("\n" + "=" * 75)
    print("CANDIDATE:", cid)
    print("Screening order:", c.get("screening_order"))
    print("Road names:", c.get("road_names"))
    print("Road OSM IDs:", c.get("osm_road_ids"))
    print("Road classes:", c.get("road_classes"))
    print("Coordinates:", c.get("longitude"), c.get("latitude"))

    print("\nNearby mapped features:")
    if a.empty:
        print("No associations.")
        continue

    print(a.to_string(index=False))

    road_ids = str(c.get("osm_road_ids", ""))
    print("\nExact OSM ID comparisons:")
    for _, feature in a.iterrows():
        fid = str(feature.get("feature_id", ""))
        osm_id = fid.split(":")[-1]
        print(
            fid,
            "MATCH" if osm_id in road_ids else "NO EXACT MATCH"
        )

print("\n" + "=" * 75)
print("Inspection complete. No source files modified.")
