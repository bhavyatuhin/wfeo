# Savar DGHS single-record cross-check

**Capture date:** 12 December 2026  
**Scope:** one official facility profile only; not a complete registry export.

## Official record

The DGHS Facility Registry profile for record 79 lists:

- Facility code: 10000083
- Name: Savar Upazila Health Complex
- Type: Upazila Health Complex
- Administrative location: Dhaka District, Savar Upazila, Urban Ward No-06
- Registry coordinates: 23.839453015171 N, 90.247844476711 E
- Profile last updated: 9 December 2026

Official source: https://hrm.dghs.gov.bd/public/facility-registry/facilities/79/profile?tab=detailed-information

## OSM candidate comparison

The committed Savar healthcare extract contains OSM node 2332686519, named "Savar Upazilla Health Complex", at 23.8386649 N, 90.2478719 E. The great-circle separation between the two listed coordinates is approximately 87.68 m.

The similar name/type and nearby coordinates make this a useful candidate for manual review. It is deliberately recorded as pending, not confirmed_match: the registry profile is one independent source, but there is no second independent confirmation or field visit in the repository. The OSM point is not a second authoritative source.

## What this record does not establish

- It is one profile, not the full Savar DGHS Organization List.
- It does not prove the OSM feature is the exact facility entrance or building footprint.
- It does not verify current opening, public access, emergency response availability, service capability or capacity.
- No capacity or operating-status values are promoted into the routing model.

The machine-readable source capture is data/validation/dghs_savar_single_profile_record_20261212.csv; its provenance sidecar is adjacent. The candidate row is in data/validation/healthcare_facility_verification.csv. The facility audit must continue to report this row as pending until a second independent evidence type and human review are recorded.
