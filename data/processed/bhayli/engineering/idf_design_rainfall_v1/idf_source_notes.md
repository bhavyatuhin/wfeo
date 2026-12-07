# IDF source notes - Bhayli, Vadodara (v1)

**Status: PRELIMINARY design input.** Not verified local storm measurements. Not street-level rainfall for Bhayli.

## Source
- Portal: IDF-IITM (IIT Madras IDF portal) - https://www.idf-iitmadras.in/Home/Index
- Method paper: Pulipati, Y., Narasimhan, B., & Balaji, C. (2026). A Framework to Develop High-Resolution Intensity-Duration-Frequency Curves: Historical Analysis and Scaling Relationships Integrating Gauge and Gridded Rainfall Products. International Journal of Climatology. https://doi.org/10.1002/joc.70504
- Study point requested: 22.29052, 73.12697 (Bhayli, Vadodara, Gujarat, India)
- Point selected on the portal map (as reported by portal): 22.2731, 73.1587
- Operator note: IIT Madras historical IDF table; Bhayli study area reference point; three downloaded tables: central, lower confidence interval, upper confidence interval.
- Portal access date (when values were read): 2026-12-05
- Script run (UTC): 2026-12-05T09:12:42Z

## Method
Manual transcription from a signed-in portal session into a CSV, then validated and organised by `download_bhayli_idf_data.py`. No API, scraping or scripted login was used.

Why manual: on 2026-12-05 the public pages held no data and documented no API or export, and the Login link redirects to an external OAuth provider (bniitm.kinde.com). The portal's internal data endpoints are undocumented and were not used or guessed.

Input file: `historical_idf_combined.csv` (sha256 `99f0c7559abef61473cf65217e26867313dbf37d2ff689bb9e1ddd50770cad81`). The unmodified copy is preserved as `idf_source_input_as_provided.csv`.

## Contents of this version
54 rows in `idf_values.csv`. Intensity unit: mm/h (absolute rainfall intensity only).

| dataset | scenario | baseline | projection | statistic | rows | durations (h) | return periods (y) |
|---|---|---|---|---|---|---|---|
| historical | historical | not_stated | - | - | 54 | 1, 3, 6, 9, 12, 18, 24, 48, 72 | 2, 5, 10, 25, 50, 100 |

## What the portal FAQ states (not independently verified)
- Durations 1 to 72 h; return periods 2, 5, 10, 25, 50, 100 y.
- Historical IDF from gauges plus gridded products, extreme-value analysis and scale-invariance relationships.
- Climate IDF: eight CMIP6 GCMs, bias-adjusted by Quantile Delta Mapping, scenarios SSP2-4.5 and SSP5-8.5, several future periods.
- Confidence intervals show sampling uncertainty only.
- Final design of critical infrastructure should also use site-specific observations and applicable standards.

## Validation
Passed: numeric positive intensities, explicit mm/h units, documented duration/return-period axes, no sub-hourly durations, no duplicates, complete grids, monotonic in return period and duration, consistent dataset/scenario/period labels.

Warnings:
- No climate_projection rows supplied. The portal FAQ says both historical and climate-projection data exist; this version does not contain climate_projection data.

## Limitations
1. PRELIMINARY DESIGN INPUT ONLY. These values are portal estimates, not verified local storm measurements. They must not be described as street-level rainfall for Bhayli.
2. The portal returns a spatially continuous, gridded/modelled estimate for the point selected on its map. The public pages do not state the grid resolution or how the clicked point maps to a cell or interpolation, so no claim is made that the value represents rainfall at street level or at any particular drain, junction or road in Bhayli. The point the portal actually used is recorded as portal_point_lat/lon when supplied.
3. Retrieval was manual (sign-in required; no documented API or export). Transcription errors are possible. The validator catches non-numeric values, unit problems, duplicates, gaps and non-monotonic tables, but it cannot detect a consistent mis-transcription. A second person should compare idf_values.csv against the portal view.
4. Durations are limited to the portal's range (documented as 1 to 72 hours). No sub-hourly IDF values are provided, and none were derived: daily rainfall was NOT converted to sub-hourly intensities. Small urban drainage catchments with short times of concentration may need sub-hourly design rainfall from another, separately justified source.
5. Confidence intervals, where present, describe sampling uncertainty of the extreme-value fit only (portal FAQ). They do not capture structural, gridded-product, bias-adjustment or climate-model uncertainty.
6. Climate-projection values come from an eight-model CMIP6 ensemble (bias-adjusted by QDM) under SSP2-4.5 and SSP5-8.5 according to the portal FAQ. The ensemble statistic, baseline and projection periods are recorded only as labelled by the portal. Scenario outcomes are not forecasts and carry no probability of occurrence.
7. Historical values reflect the portal's historical analysis period (recorded in baseline_period) and do not include future change.
8. The portal's Terms of Use state the tool is provided without warranties. Its FAQ advises that final design of critical infrastructure should consider site-specific observations, applicable design standards and catchment characteristics.
9. The method paper (doi:10.1002/joc.70504) was not reviewed as part of building this dataset; method statements here come from the portal FAQ.
10. Portal content may change. Values are valid only as of the recorded portal access date.

## Not in this dataset
- No sub-hourly IDF values and no conversion from daily rainfall.
- No local gauge verification, no street-level or catchment-specific adjustment, no areal reduction.
- Nothing from outside the portal.

## Contacts listed on the portal
- nbalaji@civil.iitm.ac.in
- yaswanthpulipati@gmail.com
