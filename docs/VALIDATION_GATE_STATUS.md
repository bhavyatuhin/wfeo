# R-ACCESS validation gate status

**Updated:** 12 December 2026  
**Purpose:** Separate completed software checks from independent real-world evidence.

## 1. Independent model and event validation

**Status: computational checks implemented; event-scale external validation remains limited.**

- The comparable road-topology audit checks Savar and Bhayli graph construction, directionality, access restrictions, facility snapping and unconnected endpoint handling.
- A separate shortest-path/reference implementation cross-check is maintained in the network validation tests.
- Savar's 6 October 2023 N5 waterlogging event is media-reported. Its mapped point is a landmark proxy. The Sentinel-1 catalogue has no acquisition on the reported date; no local imagery has been classified.
- Bhayli's TP-3/TP-4 waterlogging evidence is recurring area-level reporting, not a discrete event GPS record. No event-scale local flood classification or surveyed road passability is available.
- Official source discovery has identified candidate independent population, road, facility and boundary sources, but no compatible independent geometry set has yet been fully acquired and spatially reconciled to both project circles.

**Gate to promote:** acquire a date- and geography-compatible independent dataset; preserve source files and provenance; spatially match it with an explicit CRS and uncertainty; compare model outputs without tuning against the same validation sample; publish discrepancies and limitations.

## 2. Hardware validation

**Status: pending — zero measured observations.**

The hardware audit currently reports:
- observation_count = 0
- status = pending
- no measured sensor calibration, complete-node power, radio-link or fail-safe observations.

The CI-generated hardware report is a readiness audit, not a hardware test. Synthetic fixtures validate metric calculations only and are never device evidence.

**Gate to promote:** an appropriately qualified adult/technician must carry out the bench work on the exact documented hardware revisions. Preserve raw instrument evidence, calibration references, configuration, firmware revision, timestamps and predeclared acceptance limits. Enter only actual observations in 'data/validation/hardware_validation_observations.csv'; run 'scripts/audit_hardware_validation.py'. Do not infer field reliability, outdoor protection or radio coverage from bench results.

## 3. Healthcare-facility verification

**Status: incomplete — one pending Savar candidate and two pending Bhayli candidates, zero verified matches.**

- DGHS profile record 79 / facility code 10000083 identifies Savar Upazila Health Complex and provides a coordinate.
- The separate DGHS facility-head dashboard corroborates the institution name within the same health authority; it is not an independent-agency or field-location confirmation.
- The OSM node candidate is approximately 87.68 m from the DGHS coordinate. The match remains 'pending'.
- The older Savar Upazila administration page reports 29 community clinics and 8 union health/family-planning centres. The DGHS aggregate reports 37 Community Clinics and 9 Union Health Centers. The historical page and DGHS categories may differ in date and definition; neither is silently treated as ground truth.
- The full filtered DGHS Savar Organization List export is not archived.
- Gujarat's official Clinical Establishments approved-establishment search interface has been identified; the Vadodara-filtered result set/export has not yet been acquired.
- Sterling's operator-published Bhayli location page repeats the address already seen in NABH/HWBF records; this is first-party corroboration only and still does not geolocate the OSM point.
- A secondary transcription reports Bhayli PHC ABDM HFR ID IN2410002982 / NIN 4242877654 and address Opp. Juni Bavari. These identifiers are leads only until retrieved from the primary HFR registry; no coordinates are available.
- Remote Bhayli checks added a Sterling Cancer Hospital candidate (OSM node 7866013225) supported by NABH accreditation, a government-hosted HWBF empanelment list and GAIL's directory; the published address corroborates identity but does not geolocate the OSM point.
- The NHM Gujarat 24x7 PHC directory lists Bhayali under Chhani (Vadodara); a generic OSM Primary Health Centre node (7866013236) is a candidate only because the directory supplies no facility ID, address or coordinates.
- Both Bhayli records remain pending; the facility audit still counts zero verified matches.
- Bhayli's official facility registry export and facility-level crosswalk remain unacquired; no facility-level match is claimed there.

**Gate to promote:** archive the complete official facility inventory and provenance; reconcile candidate names/types/administrative units and coordinates; resolve the 87.68 m offset against the actual entrance/location; obtain a distinct corroborating source or authorised field confirmation; have a second reviewer record the decision. Keep current operating status, public access, emergency capability and capacity as separate attributes with their own current evidence.

## 4. Promotion rules

- A passing software test means the code behaves as tested; it does not validate the underlying real-world data.
- pending, ambiguous, unmatched and synthetic records never count as verified facilities or successful hardware tests.
- A current open/closed state needs its own time-stamped evidence.
- A facility identity match does not establish emergency-service capability or capacity.
- No retrospective event, flood extent, road closure, sensor reading or field observation may be created from a model output.

## 5. Current machine-readable audits

- Facility evidence: 'data/validation/healthcare_facility_verification.csv'
- Hardware evidence template: 'data/templates/hardware_validation_observations_template.csv'
- Independent source register: 'data/validation/independent_validation_sources.json'
- Independent event audit: 'scripts/audit_independent_validation_evidence.py'
- Facility audit: 'scripts/audit_facility_verification.py'
- Hardware audit: 'scripts/audit_hardware_validation.py'

The repository can enforce evidence quality and calculate metrics, but it cannot perform a physical field visit, independently observe a facility, or bench-test hardware remotely.


### Evidence independence rule — 12 December 2026

A confirmed facility-to-OSM match must cite two evidence sources issued by **different authorities**, not merely two pages, dashboards or record types from the same organisation. The facility evidence CSV therefore records the issuing authority for each source separately. The audit fails a proposed confirmation when either authority is missing or both authority names are identical (case-insensitive). This prevents, for example, a DGHS profile and a second DGHS dashboard entry from being counted as independent corroboration. Existing candidates remain pending; this change does not promote any facility.
