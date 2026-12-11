# India health-facility registry intake and Bhayli validation

## Official source hierarchy

1. **MoHFW NIN-to-HFI**: the Ministry describes NIN as a unique 10-digit facility identifier, with state, district, taluka and village administrative codes attached. The registry's purpose is facility identification and attribute verification: https://nin.mohfw.gov.in/about_nin2hfi.php
2. **ABDM Health Facility Registry (HFR)**: the National Health Authority describes HFR as a repository spanning public and private facilities and multiple systems of medicine. Its portal provides a public facility-search entry point: https://facility.abdm.gov.in/
3. **Open Government Data India**: the NIN health-facility resource is listed as a monthly-updated resource, but the current downloadable extract and its precise schema must be confirmed at acquisition: https://data.gov.in/catalog/hospital-directory-national-health-portal

NIN and HFR identifiers are different namespaces. Preserve them in separate fields. Do not assume that every HFR record has a NIN, or that one identifier can be substituted for the other.

## Bhayli study-area intake

The project needs a dated official extract for Gujarat / Vadodara district / Vadodara taluka, with Bhayli locality retained as a candidate attribute. A taluka-wide extract is a discovery superset, not a Bhayli inventory. The study circle is an analytical boundary and must be checked with the facility coordinates against the committed project polygon before a record can enter the accessibility graph.

Use `data/templates/india_health_facility_registry_template.csv` as the normalized working schema. Preserve the downloaded source file unchanged and record:
- source URL and access method;
- retrieval timestamp and any portal filters;
- original file name, byte size and SHA-256;
- source update/version date and licence/terms;
- field mapping from the original source to the normalized template.

The NIN source describes a 10-digit numeric identifier. HFR IDs, if supplied, belong in their own `hfr_id` field. Do not synthesize identifiers or infer missing IDs.

## Reproducible intake audit

After a permitted official CSV extract has been obtained and mapped to the template:

```bash
uv run --project backend python scripts/audit_india_health_facility_registry.py \\
  --registry-csv data/raw/india/health_facility_registry_vadodara.csv \\
  --district Vadodara --taluka Vadodara --state Gujarat --locality Bhayli \\
  --output data/processed/bhayli/healthcare/india_registry_intake_v1
```

The audit checks administrative filters, duplicate NIN/HFR identifiers, required names/types and coordinate ranges. It does not establish point-in-polygon inclusion, coordinate accuracy, operating status, public eligibility, service capacity or equivalence with OSM. Every record remains subject to manual source and spatial review.

## Acceptance gates before routing

1. Confirm source authority, retrieval date, licence and schema against the original portal export.
2. Check unique identifiers and preserve NIN/HFR namespaces separately.
3. Verify state/district/taluka and locality using official administrative codes where supplied; text-only locality labels are candidate evidence.
4. Transform coordinates from the documented source CRS and perform point-in-polygon checks against both the appropriate Bhayli locality boundary and project circle. Record boundary version and edge cases.
5. Review facility type, ownership, operational status, access eligibility and service role. Do not route all registered facilities as equivalent hospitals.
6. Reconcile to OSM with stable identifiers first. Name/coordinate proximity candidates remain manual-review items; no automatic match is accepted.

## Current status

The official NIN-to-HFI and ABDM HFR sources are identified. No official Vadodara/Bhayli registry extract or matched administrative facility layer has yet been archived in this repository. Therefore this protocol and intake audit create a reproducible next step, not a claim that Bhayli's mapped facilities have been independently verified.
