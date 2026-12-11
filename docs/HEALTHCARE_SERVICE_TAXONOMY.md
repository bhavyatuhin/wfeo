# Healthcare service taxonomy and access metrics

## Why this is needed

The committed OSM healthcare extracts contain different service types. Treating every mapped point as equivalent can make a broad nearest-healthcare metric look like hospital access. The shared classifier in `scripts/facility_taxonomy.py` now applies one taxonomy to Savar and Bhayli.

## Current OSM tag inventory

These counts are from the committed buffered OSM feature layers, not from an independent facility census:

| Study area | Hospital | Clinic | Primary-care centre | Dentist | Physiotherapist | Pharmacy | Laboratory | Emergency-only / unclassified | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Savar | 18 | 3 | 0 | 3 | 0 | 72 | 1 | 1 | 98 |
| Bhayli | 64 | 18 | 4 | 1 | 1 | 0 | 0 | 0 | 88 |

The Bhayli physiotherapist is tagged `amenity=hospital` but `healthcare=physiotherapist`; the more specific healthcare tag takes precedence. Four Bhayli features use `healthcare=centre`. The Savar emergency-only feature has no hospital/clinic tag and remains unclassified for service-specific access.

## Service groups

The same disjoint groups are used in both studies:

- `hospital_and_clinic`: hospitals, clinics, primary-care centres and doctors.
- `dental_and_rehabilitation`: dentists and physiotherapists.
- `pharmacy`: pharmacies.
- `diagnostic_and_ancillary`: laboratories and blood banks.

Unclassified and other tagged features remain in the broad all-mapped-healthcare baseline for backwards comparability but are not silently added to a service-specific group.

## Regenerated service-specific results

The Savar and Bhayli population-access workflows have regenerated the metrics using the shared taxonomy. Values below are population-weighted **network distances in metres**, not travel times.

| Study | Service group | OSM features | Unique snapped network seeds | Mean nearest-service distance | Modelled population with route |
|---|---|---:|---:|---:|---:|
| Savar | Hospital and clinic / primary care | 21 | 21 | 1,176.45 m | 362,598.39 |
| Savar | Dental and rehabilitation | 3 | 3 | 1,709.71 m | 362,598.39 |
| Savar | Pharmacy | 72 | 49 | 849.05 m | 362,598.39 |
| Savar | Diagnostic and ancillary | 1 | 1 | 3,092.91 m | 362,598.39 |
| Bhayli | Hospital and clinic / primary care | 86 | 81 | 922.77 m | 72,843.40 |
| Bhayli | Dental and rehabilitation | 2 | 2 | 3,348.22 m | 72,843.40 |

The modelled population weights within the two project boundaries are approximately 362,679.87 (Savar) and 73,123.52 (Bhayli). In both studies, 81.48 and 280.12 population weight respectively has no directed route in the broad mapped-healthcare baseline. These are model outputs, not census counts.

The hypothetical closure scenario creates no newly unreachable population in the listed service groups in this run. This does not validate real flood passability or prove that any facility is open, staffed, eligible to serve the public, or capable of the required care.

## Interpretation

- The existing headline population-weighted metric still measures access to **all mapped OSM healthcare features**, including pharmacies and ancillary services. It must not be described as hospital-only or emergency-care access.
- `service_type_access_metrics` reports separate network-distance and hypothetical-closure metrics for each service group.
- A service category is inferred from OSM tags, not independently verified facility function, ownership, operating status, capacity, opening hours or public eligibility.
- A point or representative point is not a verified public entrance. Snap distances and network connectivity remain model diagnostics.
- The taxonomy does not make the OSM inventory complete and does not replace the DGHS facility register or Indian NIN/HFI validation.

## Regression protection

`scripts/tests/test_facility_taxonomy.py` tests tag precedence, disjoint groups and the exact category counts in both committed study-area extracts. The Savar and Bhayli population-access workflows also validate that category totals reconcile to the input feature counts and that service-group totals do not exceed the broad inventory.
