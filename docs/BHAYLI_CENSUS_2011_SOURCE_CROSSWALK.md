# Bhayli Census 2011 administrative crosswalk

## Official source and identity

The Office of the Registrar General & Census Commissioner, India publishes the Vadodara district Primary Census Abstract at town, village and ward level as Census 2011 catalog record **PC11_PCA-TV-2419**:

- Catalog: https://censusindia.mha.gov.in/nada/index.php/catalog/6677
- Study description and workbook metadata: https://censusindia.mha.gov.in/nada/index.php/catalog/6677/study-description
- Official workbook: `DDW_PCA2419_2011_MDDS with UI.xlsx`
- Producer: Office of the Registrar General & Census Commissioner, India
- Census reference year: 2011
- Geographic granularity: district, sub-district, village, town and ward
- The catalog documents household count and total/sex-disaggregated population fields.

The catalog explicitly identifies **Gujarat Bhayli (OG) Ward 26** under Vadodara sub-district with the full census location code:

`24 486 03898 802596 0026`

It also lists the rural MDDS code `519925` for Bhayli (OG) Ward 26. These are official administrative identifiers for the Census 2011 ward record; they are not a polygon for the project's study circle.

## What this establishes

- Bhayli has an official Census 2011 ward-level observation unit in the Vadodara district PCA catalog.
- The ward is a better population benchmark candidate than an unqualified locality-name match.
- The workbook contains household and population indicators at ward granularity, so a reproducible extraction can benchmark the study's WorldPop surface against a dated administrative count.

## What it does not establish

- It does not prove that the 2011 ward boundary is geometrically identical to the project's Bhayli circle or current municipal limits.
- It does not make a 2011 census count directly comparable to a 2025 WorldPop estimate without documenting year, geography and method.
- The catalog metadata and ward code alone do not provide the numeric Bhayli ward population in this repository. Do not copy a secondary-source number into the authoritative benchmark field.
- No official Bhayli polygon or population value is accepted by this note alone.

## Acquisition and extraction gate

The official workbook is linked from the catalog, but it has not yet been archived in this repository. When acquired, preserve the original workbook unchanged and record its retrieval date, source URL, byte size and SHA-256. Extract the row by the exact full census location code above, not by fuzzy name matching. Preserve the workbook's original column labels and residence category (Total / Urban / Rural).

The resulting benchmark record must include:
- exact source file and checksum;
- workbook sheet and row identifier;
- full census location code and displayed area name;
- households and total population, with male/female and residence fields where available;
- source year (2011);
- a separate boundary crosswalk status to the project study circle.

If the workbook's code field or row layout differs from the catalog metadata, stop and document the discrepancy rather than matching on name alone.

## Current status

**Administrative identity: confirmed from the official Census catalog. Numeric ward population: pending extraction from the official workbook. Spatial equivalence to the project circle: pending boundary crosswalk.** Until both pending checks are complete, retain WorldPop as a modelled gridded estimate and do not label it as a census-calibrated ward population.

## Sources

- Office of the Registrar General & Census Commissioner, India, *PCA TV: Primary Census Abstract at town, village and ward level, Gujarat – District Vadodara – 2011*, catalog PC11_PCA-TV-2419: https://censusindia.mha.gov.in/nada/index.php/catalog/6677/study-description
- Census India, *Population Finder 2011*, describing PCA indicators at ward level: https://www.censusindia.gov.in/census.website/data/population-finder
