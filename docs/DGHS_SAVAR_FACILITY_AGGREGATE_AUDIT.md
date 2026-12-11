# DGHS Savar facility-register aggregate audit

## Source and retrieval

- Provider: Bangladesh Ministry of Health and Family Welfare / Directorate General of Health Services (DGHS).
- Report: [Organization Summary](https://hris.mohfw.gov.bd/public/facility-registry/reports/organization-summary).
- Companion detail report: [Organization List](https://hris.mohfw.gov.bd/public/facility-registry/reports/organization-list).
- Retrieval date: 11 December 2026.
- The public summary page displayed **39,455 registry items nationally** at retrieval. This is a dynamic portal count, not a dated census of active, operational facilities.

## Savar Upazila aggregate

The official summary table groups records by division, district, upazila and facility type. The following 13 Savar rows were visible in the retrieved report:

| Facility type (DGHS label) | Count |
|---|---:|
| Medical College | 2 |
| 20-bed Hospital | 1 |
| Upazila Health Complex | 1 |
| Union Health Sub Center | 2 |
| Community Clinic | 37 |
| Private Hospital / Clinic | 84 |
| NGO Hospital/Clinic | 16 |
| Consultancy & Diagnostic Center | 98 |
| Other | 3 |
| Union Health Center | 9 |
| Blood Bank | 4 |
| Training Institute | 1 |
| Combined Military Hospital | 1 |
| **Sum of displayed type counts** | **259** |

The 259 figure is the sum of the displayed category counts, not yet a verified distinct-facility count. Distinct registry IDs and possible duplicate/overlapping records must be checked in the detailed export.

## Interpretation limits

- These are **Savar Upazila** aggregates, not a point inventory and not a count inside the project-defined Savar circle.
- The organization-summary report does not provide coordinates or individual facility IDs in the displayed summary.
- The categories are not interchangeable. A diagnostic centre or blood bank is not equivalent to an emergency hospital; a training institute is not a patient-care destination by default; military-facility access eligibility needs review.
- The registry count is not proof that a facility is currently operational, open to the public, staffed, or capable of emergency care.
- The prior OSM inventory of 98 mapped healthcare features must not be compared directly with the 259 category sum. The geographic scope, inclusion rules and feature taxonomy differ.

## Next validation gate

1. Acquire the detailed DGHS Organization List Excel export filtered to Dhaka District / Savar Upazila; preserve the original workbook, retrieval date, query filters and SHA-256.
2. Check unique facility IDs, active status, facility code, official name, Bangla name, type, ownership, and union/paurashava/ward fields.
3. Reconcile OSM features to DGHS IDs using exact code/name evidence first. Fuzzy name matches remain review candidates, never automatic verified matches.
4. Obtain coordinates or authoritative address/location details before spatially matching facilities to the study circle. Do not geocode an aggregate count.
5. Keep direct-care, diagnostic, blood-bank, training and ambiguous categories separate in the accessibility graph; only include destinations whose service role and access eligibility are supported.

## Repository artifact

The source rows are preserved in `data/validation/dghs_savar_facility_type_counts_20261211.csv`. This is a dated aggregate snapshot, not the detailed facility export. No individual DGHS facility has yet been matched to an OSM point in this update.
