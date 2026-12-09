# Vertical control and field-survey quality gate

**Purpose:** prevent mixed vertical datums, unverified benchmarks and ambiguous road-link assignments from entering the flood/drainage evidence chain.

## 1. Safety and authority

This repository change defines data schemas and QA only. It does not authorize fieldwork. Any real-world survey must be planned and conducted by appropriately trained, qualified adults under the responsible institution/authority's permissions and safety procedures. No entry into floodwater, drains, culverts, confined spaces, unstable banks or live traffic areas is permitted. Do not lift covers or access chambers. A student/research observation is not an engineering safety certification.

## 2. Vertical control registry

Use `data/templates/vertical_control_points_template.csv` to register official, project, temporary and check benchmarks. Validate a completed response:

```bash
python scripts/validate_vertical_control.py \
  --input data/field/vertical_control_points.csv \
  --output reports/vertical_control_audit.json \
  --strict
```

The validator checks:
- study area, stable control-point ID, point type, source CRS and coordinates;
- elevation in metres and an explicit named vertical datum;
- benchmark authority and identifier;
- survey method, operator, equipment and calibration reference;
- horizontal and vertical accuracy as finite positive values;
- observation time in UTC;
- authoritative/survey evidence class and traceable document/URL;
- SHA-256, independent reviewer and UTC review time for a point marked verified.

A provisional/unverified point may remain in the registry but is not counted as verified control. Duplicate control-point IDs are rejected within a study area. Savar and Bhayli networks are not merged.

## 3. Datum rules

- Keep source elevations unchanged and retain the original datum label.
- Do not mix PWD, MSL, local benchmarks or other vertical datums without a documented, independently checked transformation.
- Record the transformation method, source and target datums, geoid model if applicable, software/version, control points, residuals and reviewer in a separate transformation record.
- The validator performs zero datum transformations and does not certify accuracy.
- A level with unknown datum or no control-point reference remains unreferenced and cannot support a hydraulic gradient, invert comparison or road-depth threshold.

## 4. Drainage and road-crossing survey records

The drainage asset and road-crossing templates now include:
- stable control-point ID and vertical-control method;
- named vertical datum and horizontal/vertical accuracy;
- survey equipment and calibration reference;
- survey operator and independent reviewer/time.

For each measured invert, cover, road crown/edge, culvert deck or channel level, link the exact control point used. Do not use a nearby benchmark ID unless the control relationship is documented. Unknown or inaccessible measurements remain blank with a reason; do not infer hidden pipe dimensions or invert elevations.

## 5. Linking flood observations to road segments

The flood incident and road-flood observation templates include stable road-segment ID, road-network version, match method, match distance and confidence. Preserve:
1. the original incident location and its stated horizontal uncertainty;
2. the selected road segment ID and exact network version;
3. the match method and offset/distance;
4. the confidence and reviewer/evidence reference.

A road name or nearest-road guess is not a verified segment match. An incident can remain location-only if the source does not support a reliable road link. OSM way IDs are cross-references, not permanent project segment IDs.

All observations from one event must remain in a single dataset split. Do not let the same event contribute records to both model training and held-out validation/test sets.

## 6. Evidence acceptance ladder

| Status | Minimum meaning | Permitted use |
|---|---|---|
| `catalogue_lead` | Agency availability or public inventory only | Acquisition planning |
| `mapped_context` | GIS/OSM/terrain proxy | Screening and candidate selection |
| `documented_design` | Drawing or as-built record | Design context, subject to currency check |
| `field_observed_unverified` | Observation exists but control/review is incomplete | Context only |
| `field_verified` | Provenance, control, accuracy and independent review complete | Event/asset evidence within stated uncertainty |
| `engineering_accepted` | Qualified engineering review with applicable standards and supporting analysis | Engineering decision support |

Do not skip levels. A verified observation does not by itself validate hydraulic capacity, a flood model or a road-closure threshold.
