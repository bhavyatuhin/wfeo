# Administrative population benchmark protocol

## Purpose

Compare an official census total with a WorldPop raster sum over the **same administrative polygon**. This tests agreement at an aggregate geography; it does not establish that either source is correct at 100 m or household scale.

Do not allocate a whole union, ward or village total directly to the project-defined 14 km² circle. The two study circles are analytical extents, not administrative units.

## Official benchmark sources

### Savar, Bangladesh

- Bangladesh Bureau of Statistics (BBS), [Population and Housing Census 2022 reports](https://bbs.portal.gov.bd/pages/static-pages/6922e073933eb65569e27220): official page lists Union Statistics (uploaded 30 June 2025) and the Urban Area Report (uploaded 9 March 2025).
- BBS [Population and Housing Census 2022 portal](https://pcs.icms.gov.bd/): District Series and Community Series tables are published through the census portal.
- Acquire the relevant Savar Paurashava/ward geography as well as any intersecting union polygons. The project circle must be spatially overlaid against the actual 2022 administrative units before selecting a benchmark. Do not assume that a rural union total represents the circle or that union coverage includes municipal wards.

### Bhayli, Vadodara, India

- Office of the Registrar General & Census Commissioner, India, [PCA TV — Vadodara district, Gujarat, 2011](https://censusindia.gov.in/nada/index.php/catalog/6677), catalogue ID `PC11_PCA-TV-2419`.
- Official workbook: [DDW_PCA2419_2011_MDDS with UI.xlsx](https://censusindia.gov.in/nada/index.php/catalog/6677/download/9754/DDW_PCA2419_2011_MDDS%20with%20UI.xlsx).
- The catalogue identifies **Bhayli (OG) Ward No. 0026**, location code `24 486 03898 802596 0026` (rural MDDS code `519925`). The census workbook provides ward-level population and household fields.
- Use a compatible Bhayli OG Ward 26 polygon from the same census geography or an authoritative municipal boundary source. Do not substitute a Survey of India village polygon, TP-3/TP-4 planning boundary or the project circle without a documented geographic crosswalk.

## Reproducible comparison

The script `scripts/compare_admin_population_to_worldpop.py` reads an administrative polygon layer and a WorldPop population-count GeoTIFF. Required vector attributes default to:

- `admin_code`: official, stable administrative geocode (unique in the input).
- `admin_name`: source name.
- `census_population`: total population for that exact unit and reference year.
- `census_year`: census reference year.

Example after the official inputs have been acquired and inspected:

```bash
uv run --project backend python scripts/compare_admin_population_to_worldpop.py \
  --boundaries data/raw/boundaries/savar_bbs_2022_admin.geojson \
  --raster data/raw/population/worldpop/savar_2022_100m.tif \
  --study-id savar \
  --source-id bbs_population_housing_census_2022 \
  --raster-year 2022 \
  --output data/processed/savar/population_benchmark_v1
```

Use the corresponding Census India 2011 ward polygon and a temporally compatible WorldPop product for Bhayli. The existing 2025 WorldPop raster can be included as a separate temporal comparison, but the 14-year gap from the 2011 census must remain explicit and must not be interpreted as a direct accuracy test.

The script reports:

- Pixel-centre zonal sum as the primary raster extraction.
- All-touched zonal sum as a boundary-cell sensitivity check, not a second estimate.
- Census-to-raster reference-year gap, raster footprint coverage, ratio and percentage difference.
- SHA-256 hashes for both source files.

It does not produce a pass/fail judgement. A discrepancy can reflect census reference year, boundary vintage, raster modelling, raster-cell selection or source-unit mismatch. Investigate those before attributing error to either source.

## Intake and acceptance gates

Before running the comparison:

1. Archive the original official workbook/table and the matching official boundary geometry. Record the direct source URL, retrieval date, licence/terms, file size and SHA-256.
2. Preserve the exact census geocode and unit type. Confirm that the geometry and population row refer to the same administrative vintage.
3. Inspect CRS, geometry validity, duplicate geocodes, polygon coverage and boundary overlap. Repair only with a recorded, reproducible method; never silently dissolve unlike units.
4. Confirm that the WorldPop raster stores population counts per pixel, not density. Record product, year, resolution, constrained/unconstrained status and checksum.
5. Prefer matching reference years. If years differ, retain the difference and use the result as a temporal comparison only.
6. Keep Savar and Bhayli outputs separate.

## Current acquisition status

As of 11 December 2026, the BBS official tables and Census India PCA workbook are identified, but neither the official local census extract nor a compatible administrative boundary layer has been archived and spatially matched in this repository. No new census population values or local population validation results are claimed by this protocol.
