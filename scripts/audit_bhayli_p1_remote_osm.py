from pathlib import Path
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
import time
import urllib.parse
import urllib.request
import urllib.error

ROOT = Path.cwd()
INPUT = ROOT / "data/processed/bhayli/engineering/candidate_site_prioritisation_v1/candidate_sites_30m.csv"
OUT = ROOT / "data/processed/bhayli/engineering/remote_osm_audit_v1"
ENDPOINT = "https://overpass-api.de/api/interpreter"
RADIUS_M = 250

if not INPUT.exists():
    raise FileNotFoundError(f"Candidate CSV not found: {INPUT}")
if OUT.exists():
    raise FileExistsError(
        f"Output already exists: {OUT}\n"
        "Nothing was overwritten. Change OUT to remote_osm_audit_v2 to create a new run."
    )

with INPUT.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    required = {"candidate_id", "longitude", "latitude", "priority_tier"}
    missing = required - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"Missing required CSV columns: {sorted(missing)}")
    candidates = [
        {
            "candidate_id": row["candidate_id"],
            "priority_tier": row["priority_tier"],
            "longitude": float(row["longitude"]),
            "latitude": float(row["latitude"]),
            "screening_order": row.get("screening_order", "")
        }
        for row in reader
        if row.get("priority_tier") == "P1"
    ]

if not candidates:
    raise RuntimeError("No P1 candidates found.")

# Each candidate is queried once for each relevant tag family.
# This is a mapped-feature screening query, not a flood observation.
blocks = []
for c in candidates:
    lat, lon = c["latitude"], c["longitude"]
    around = f"(around:{RADIUS_M},{lat:.7f},{lon:.7f})"
    blocks.extend([
        f'nwr{around}["waterway"];',
        f'nwr{around}["natural"="water"];',
        f'nwr{around}["water"];',
        f'nwr{around}["landuse"="basin"];',
        f'nwr{around}["man_made"="drain"];',
        f'nwr{around}["bridge"];',
        f'nwr{around}["tunnel"];',
        f'nwr{around}["culvert"];',
        f'nwr{around}["ford"];'
    ])

query = "[out:json][timeout:120];\n(\n" + "\n".join(blocks) + "\n);\nout center tags;"

print(f"P1 candidates: {len(candidates)}")
print(f"Search radius: {RADIUS_M} m per candidate")
print("Sending one consolidated Overpass request...")

request_data = urllib.parse.urlencode({"data": query}).encode("utf-8")
request = urllib.request.Request(
    ENDPOINT,
    data=request_data,
    headers={
        "User-Agent": "Bhayli-Transport-Resilience-Research/1.0 (academic screening)",
        "Content-Type": "application/x-www-form-urlencoded"
    }
)

try:
    with urllib.request.urlopen(request, timeout=180) as response:
        raw_bytes = response.read()
except urllib.error.HTTPError as e:
    detail = e.read().decode("utf-8", errors="replace")[:2000]
    raise RuntimeError(f"Overpass HTTP error {e.code}: {detail}") from e
except Exception as e:
    raise RuntimeError(
        f"Overpass request failed: {e}\n"
        "No engineering outputs were modified. Try again later if the public server is busy."
    ) from e

data = json.loads(raw_bytes.decode("utf-8"))
elements = data.get("elements", [])

def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def feature_point(element):
    if "lat" in element and "lon" in element:
        return float(element["lat"]), float(element["lon"])
    center = element.get("center")
    if center and "lat" in center and "lon" in center:
        return float(center["lat"]), float(center["lon"])
    return None

def classify(tags):
    tags = tags or {}
    if "waterway" in tags:
        return "waterway"
    if tags.get("natural") == "water" or "water" in tags:
        return "waterbody"
    if tags.get("landuse") == "basin":
        return "basin"
    if tags.get("man_made") == "drain":
        return "mapped_drain"
    if "culvert" in tags:
        return "culvert_tag"
    if "bridge" in tags:
        return "bridge"
    if "tunnel" in tags:
        return "tunnel"
    if "ford" in tags:
        return "ford"
    return "other"

# Preserve raw source response before deriving associations.
OUT.mkdir(parents=True)
raw_path = OUT / "overpass_raw_response.json"
raw_path.write_bytes(raw_bytes)
(OUT / "overpass_query.txt").write_text(query, encoding="utf-8")

associations = []
unique_elements = {}
for element in elements:
    key = f'{element.get("type")}:{element.get("id")}'
    unique_elements[key] = element
    point = feature_point(element)
    if point is None:
        continue
    f_lat, f_lon = point
    for c in candidates:
        distance = haversine_m(c["latitude"], c["longitude"], f_lat, f_lon)
        if distance <= RADIUS_M:
            tags = element.get("tags", {})
            associations.append({
                "candidate_id": c["candidate_id"],
                "candidate_order": c["screening_order"],
                "feature_id": key,
                "feature_type": element.get("type", ""),
                "feature_class": classify(tags),
                "distance_from_candidate_m": round(distance, 1),
                "feature_latitude": f_lat,
                "feature_longitude": f_lon,
                "name": tags.get("name", ""),
                "waterway": tags.get("waterway", ""),
                "natural": tags.get("natural", ""),
                "water": tags.get("water", ""),
                "landuse": tags.get("landuse", ""),
                "man_made": tags.get("man_made", ""),
                "highway": tags.get("highway", ""),
                "bridge": tags.get("bridge", ""),
                "tunnel": tags.get("tunnel", ""),
                "culvert": tags.get("culvert", ""),
                "ford": tags.get("ford", ""),
                "all_tags_json": json.dumps(tags, ensure_ascii=False, sort_keys=True)
            })

feature_csv = OUT / "candidate_feature_associations.csv"
fields = [
    "candidate_id", "candidate_order", "feature_id", "feature_type",
    "feature_class", "distance_from_candidate_m", "feature_latitude",
    "feature_longitude", "name", "waterway", "natural", "water",
    "landuse", "man_made", "highway", "bridge", "tunnel", "culvert",
    "ford", "all_tags_json"
]
with feature_csv.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(sorted(associations, key=lambda x: (x["candidate_order"], x["distance_from_candidate_m"])))

summary_rows = []
for c in candidates:
    rows = [a for a in associations if a["candidate_id"] == c["candidate_id"]]
    classes = {}
    for row in rows:
        classes[row["feature_class"]] = classes.get(row["feature_class"], 0) + 1
    summary_rows.append({
        "candidate_id": c["candidate_id"],
        "screening_order": c["screening_order"],
        "radius_m": RADIUS_M,
        "mapped_feature_associations": len(rows),
        "unique_mapped_features": len({r["feature_id"] for r in rows}),
        "waterway_features": classes.get("waterway", 0),
        "waterbody_features": classes.get("waterbody", 0),
        "basin_features": classes.get("basin", 0),
        "mapped_drain_features": classes.get("mapped_drain", 0),
        "bridge_features": classes.get("bridge", 0),
        "culvert_tag_features": classes.get("culvert_tag", 0),
        "tunnel_features": classes.get("tunnel", 0),
        "ford_features": classes.get("ford", 0),
        "interpretation": "OSM mapping evidence only; not field-verified"
    })

summary_csv = OUT / "candidate_remote_osm_summary.csv"
with summary_csv.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
    writer.writeheader()
    writer.writerows(summary_rows)

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

metadata = {
    "run_utc": datetime.now(timezone.utc).isoformat(),
    "source_candidate_csv": str(INPUT),
    "source_candidate_csv_sha256": sha256(INPUT),
    "endpoint": ENDPOINT,
    "search_radius_m": RADIUS_M,
    "candidate_count": len(candidates),
    "unique_osm_elements_returned": len(unique_elements),
    "candidate_feature_associations": len(associations),
    "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
    "raw_response_sha256": sha256(raw_path),
    "outputs": [
        raw_path.name, "overpass_query.txt",
        feature_csv.name, summary_csv.name
    ],
    "limitations": [
        "OpenStreetMap completeness varies; absence of a mapped feature is not evidence of physical absence.",
        "Way and relation locations use Overpass representative centres, not nearest geometry distance.",
        "A feature can be associated with multiple candidate buffers.",
        "No flood extent, flow, drain dimensions, invert level, outfall level or field observation is established.",
        "This is a remote screening audit, not a drainage design."
    ]
}
(OUT / "audit_metadata.json").write_text(
    json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
)

print("\nREMOTE OSM AUDIT COMPLETE")
print(f"Unique OSM elements returned: {len(unique_elements)}")
print(f"Candidate-feature associations: {len(associations)}")
print(f"Output folder: {OUT}")
print("\nCANDIDATE SUMMARY")
for row in summary_rows:
    print(
        f'{row["candidate_id"]}: {row["unique_mapped_features"]} unique features | '
        f'waterways={row["waterway_features"]}, '
        f'waterbodies={row["waterbody_features"]}, '
        f'drains={row["mapped_drain_features"]}, '
        f'bridges={row["bridge_features"]}, '
        f'culvert-tags={row["culvert_tag_features"]}'
    )
print("\nImportant: mapped OSM features are not proof of drainage capacity or flood exposure.")
