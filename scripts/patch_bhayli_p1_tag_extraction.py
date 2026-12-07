from pathlib import Path
import shutil

p = Path("scripts/audit_bhayli_p1_local_spatial.py")
source = p.read_text(encoding="utf-8")

if "def merge_feature_tags(row):" in source:
    raise SystemExit("Patch appears to be already applied. No changes made.")

old = '''def classify(tags):
    if tags.get("waterway"):
        return "waterway"
    if tags.get("natural") in ("water", "wetland") or tags.get("water"):
        return "waterbody"
    if tags.get("landuse") in ("basin", "reservoir"):
        return "basin"
    if tags.get("man_made") == "drain":
        return "mapped_drain"
    if tags.get("tunnel") == "culvert" or tags.get("culvert") not in (None, "", "no", "false"):
        return "culvert"
    if tags.get("ford") not in (None, "", "no", "false"):
        return "ford"
    if tags.get("bridge") not in (None, "", "no", "false"):
        return "bridge"
    return None
'''

new = '''def merge_feature_tags(row):
    # Pyrosm may expose OSM tags as individual columns rather than
    # storing all of them in the "tags" field.
    tags = get_tags(row.get("tags"))

    tag_columns = [
        "waterway", "natural", "water", "landuse", "man_made",
        "tunnel", "culvert", "ford", "bridge", "highway",
        "railway", "layer", "name", "access"
    ]

    for key in tag_columns:
        value = row.get(key)
        if value is None:
            continue
        try:
            if pd.isna(value):
                continue
        except (TypeError, ValueError):
            pass

        value = str(value).strip()
        if value and value.lower() not in ("nan", "none"):
            tags.setdefault(key, value)

    return tags


def classify(tags):
    if tags.get("waterway"):
        return "waterway"

    if tags.get("natural") in ("water", "wetland") or tags.get("water"):
        return "waterbody"

    if tags.get("landuse") in ("basin", "reservoir"):
        return "basin"

    if tags.get("man_made") in ("drain", "ditch"):
        return "mapped_drain"

    if (
        tags.get("tunnel") == "culvert"
        or tags.get("culvert") not in (None, "", "no", "false")
    ):
        return "culvert"

    if tags.get("ford") not in (None, "", "no", "false"):
        return "ford"

    if tags.get("bridge") not in (None, "", "no", "false"):
        return "bridge"

    return None
'''

if old not in source:
    raise SystemExit("Could not find the expected classify() block. No changes made.")

old2 = '''features = features.copy()
features["tags_dict"] = features["tags"].apply(get_tags)
features["feature_class"] = features["tags_dict"].apply(classify)
features = features[features["feature_class"].notna()].copy()
'''

new2 = '''features = features.copy()

print("Available tag columns:")
print([
    c for c in [
        "waterway", "natural", "water", "landuse", "man_made",
        "tunnel", "culvert", "ford", "bridge", "highway", "railway"
    ] if c in features.columns
])

features["tags_dict"] = features.apply(merge_feature_tags, axis=1)
features["feature_class"] = features["tags_dict"].apply(classify)

print("Feature-class counts before spatial matching:")
print(features["feature_class"].value_counts(dropna=False).to_string())

features = features[features["feature_class"].notna()].copy()
'''

if old2 not in source:
    raise SystemExit("Could not find the expected tag extraction block. No changes made.")

backup = p.with_name(p.stem + "_pre_tag_fix.py")
if backup.exists():
    raise SystemExit(f"Backup already exists: {backup}. No changes made.")

shutil.copy2(p, backup)
source = source.replace(old, new, 1).replace(old2, new2, 1)
p.write_text(source, encoding="utf-8")

print("Patch applied successfully.")
print("Backup:", backup)
print("Updated:", p)
