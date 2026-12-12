# Independent healthcare-facility verification protocol

**Status:** intake and audit workflow. No facility-by-facility independent match, operating-status check or capacity verification is claimed by this protocol.

## Current evidence gap

- Savar has an archived DGHS upazila aggregate type-count snapshot (259 records across 13 types), one coordinate-bearing DGHS profile for Savar Upazila Health Complex, and a second DGHS facility-head dashboard entry for the same institution. These are same-authority corroboration, not an independent field-location check. The OSM point is 87.68 m from the profile coordinate and remains pending. The detailed Savar-filtered DGHS Organization List export is not archived.
- A historical Savar Upazila administration page reports 29 community clinics and 8 union health/family-planning centres, while DGHS aggregate counts report 37 Community Clinics and 9 Union Health Centers. The old page is context only; category/date differences are unresolved.
- Bhayli has an official Census ward identity crosswalk, but that is not a healthcare-facility registry. The official facility registry export has not been acquired and no facility-level matches are claimed.
- OSM facilities remain discovery features. Names, tags and representative points do not prove facility identity, public access, an entrance, current operation, emergency capability or capacity.

## Verification workflow

1. Acquire the original official registry export for the correct district/upazila or district/taluka. Preserve original file, URL, filters, retrieval timestamp, byte size and SHA-256.
2. Generate conservative candidate matches using the existing DGHS-to-OSM reconciliation tool. Candidate generation is not verification.
3. Review each candidate's official identifier, name variants, service type, administrative location and coordinates. Record ambiguity and unmatched registry records; do not force a match.
4. Confirm the physical location and public-facing service identity using a dated field visit or current official facility source. Field visits must be performed by an authorised adult/team member using safe, consent-respecting procedures; do not enter restricted premises.
5. Record operating status only as a time-stamped observation. If not directly checked, leave it unknown.
6. Record emergency service, opening hours and capacity only when the relevant service or capacity is explicitly supported by a current source. Do not infer emergency care from the word hospital or clinic.
7. Have a second reviewer check the evidence and preserve the decision rationale.

## Machine-readable record and audit

Use data/templates/healthcare_facility_verification_template.csv. One row represents one proposed OSM-to-registry relationship. A confirmed match requires an official registry ID, registry name/type, documented match method, two distinct independent evidence source types, reviewer, timestamp, explicit service-type verification and explicit limitations.

Accepted source types are official registry, official facility page, field visit, official phone confirmation, municipal record and health-authority record. OSM itself is not an independent confirming source. Current open/closed status additionally requires its own UTC observation timestamp.

Copy completed records to data/validation/healthcare_facility_verification.csv and run:

    uv run --project backend python scripts/audit_facility_verification.py

The audit rejects duplicate OSM or registry matches and does not automatically accept fuzzy matches. It checks record structure and evidence references; a human must inspect the underlying evidence.

## Promotion rules

- pending / ambiguous / unmatched / rejected: do not count as verified facilities.
- confirmed_match: may be counted as an identity match only after the audit passes.
- operating status: report separately and only at its observation timestamp.
- public access and emergency capability: separate attributes; never infer one from another.
- capacity: keep null unless a current source states the measure and unit.

A facility verification pass does not establish that all facilities in a study area have been found. Completeness requires the full authoritative registry inventory and an explicit spatial/administrative coverage audit.
