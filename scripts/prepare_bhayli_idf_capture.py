
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "data/raw/bhayli/idf_iitm_portal_capture"

FILES = {
    "central": SOURCE / "Historical_Data_mm_h.csv",
    "lower": SOURCE / "Lower_confidence_interval_mm_h.csv",
    "upper": SOURCE / "Upper_confidence_interval_mm_h.csv",
}

OUTPUT = SOURCE / "historical_idf_combined.csv"

if OUTPUT.exists():
    raise FileExistsError(
        f"Output already exists; refusing to overwrite: {OUTPUT}"
    )


def read_table(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "Duration (h)" not in reader.fieldnames:
            raise ValueError(f"Unexpected CSV format: {path.name}")

        rows = {}
        for row in reader:
            duration = row["Duration (h)"].strip()
            for header, value in row.items():
                if header == "Duration (h)":
                    continue
                if not value or not value.strip():
                    raise ValueError(f"Missing value in {path.name}")
                rows[(duration, header)] = value.strip()
        return rows


central = read_table(FILES["central"])
lower = read_table(FILES["lower"])
upper = read_table(FILES["upper"])

if set(central) != set(lower) or set(central) != set(upper):
    raise ValueError("The three tables do not have matching duration/return-period keys.")

output_fields = [
    "dataset_type",
    "scenario",
    "baseline_period",
    "projection_period",
    "duration_h",
    "return_period_years",
    "intensity",
    "intensity_unit",
    "statistic",
    "ci_lower",
    "ci_upper",
]

rows = []

for (duration, header), intensity in central.items():
    if not header.startswith("T:") or not header.endswith("years"):
        raise ValueError(f"Unexpected return-period heading: {header}")

    return_period = header.split(":")[1].strip().split()[0]

    rows.append({
        "dataset_type": "historical",
        "scenario": "historical",
        "baseline_period": "not_stated",
        "projection_period": "",
        "duration_h": duration,
        "return_period_years": return_period,
        "intensity": intensity,
        "intensity_unit": "mm/h",
        "statistic": "",
        "ci_lower": lower[(duration, header)],
        "ci_upper": upper[(duration, header)],
    })

with OUTPUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=output_fields)
    writer.writeheader()
    writer.writerows(rows)

print(f"Created: {OUTPUT}")
print(f"Rows: {len(rows)}")
print("Expected: 54")
print("Original source files were not modified.")
