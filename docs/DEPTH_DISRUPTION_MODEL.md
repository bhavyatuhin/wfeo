# Depth-aware road transport disruption model

Status: **implemented as a literature-transferred screening model; not locally calibrated**.

## 1. What is now modelled

The Operations workspace now applies a continuous standing-water depth-to-speed relationship to selected terrain-flow exposure road links. For each affected edge, the model:

1. retains the existing OSM road-class / maxspeed estimate as the free-flow speed cap;
2. evaluates the published standing-water depth-speed curve;
3. limits the edge speed to the lower of its free-flow speed and the curve speed;
4. screens an edge as impassable at or above the source paper's 0.30 m light-vehicle limit;
5. recalculates minimum-travel-time routes using edge travel time, rather than only minimum network distance.

The depth control is an explicit **scenario assumption** applied uniformly to the currently selected exposure-screened links. It is not an observation. At 0 mm the depth penalty is zero; at 300 mm the selected edges are screened as impassable. Intermediate depths reduce speed continuously. Existing binary/manual closures remain available as a separate network stress-test mechanism.

## 2. Published depth-speed relationship

The initial transferred relationship is the empirical curve in:

Pregnolato, M., Ford, A., Wilkinson, S. M., & Dawson, R. J. (2017). *The impact of flooding on road transport: A depth-disruption function*. Transportation Research Part D: Transport and Environment, 55, 67–81. https://doi.org/10.1016/j.trd.2017.06.020

The paper reports the fitted relationship (depth w in millimetres, speed in km/h):

v(w) = 0.0009 w² − 0.5529 w + 86.9448

The curve was fitted from a synthesis of video analysis and published experimental, observational and safety data; the paper reports R² = 0.95 for that fit. The paper identifies 0.30 m as its maximum threshold for safe driving in the considered light-vehicle context. It is not a universal road-closure rule. Its baseline curve is capped by the project's indicative OSM free-flow speed so the transferred function cannot increase a road's speed.

**Transferability limitation:** the curve was not estimated from Savar or Bhayli observations. It is a literature-based screening function, not local calibration, not a vehicle-specific safety certificate, and not an authority-approved road closure threshold. Vehicle mix, road surface, crossfall, vehicle ground clearance, current velocity, sediment, visibility, duration and rate of water rise are not fully represented.

## 3. Local event evidence audit — what can and cannot calibrate

### Savar, 6 October 2023

The Dhaka Tribune reported waterlogging and disrupted vehicle movement on the Dhaka–Aricha Highway near Savar bus stand, and knee-deep water on the separate Tongi–Ashulia–EPZ Road. The article does not report a measured depth at the mapped N5 landmark. The project's N5 point is a landmark-derived location proxy, not event GPS. The N5 road proxy is approximately 57 m from that landmark; the existing terrain audit places the nearest sensitivity-tested 10 ha flow-corridor road candidate about 278.5 m away and the nearest stable 10 ha candidate about 1,830.1 m away. These are not co-located measurements and do not validate a depth or flow path at N5.

The regional 80 mm / 24 h rainfall figure attributed to BMD by a secondary report is for Dhaka without a stated station identity or coordinates. It must not be assigned to Savar or converted to a street water depth. ECMWF IFS data is a ~9 km model grid and is retained as regional rainfall context only.

Sources:
- Dhaka Tribune, 6 October 2023: https://www.dhakatribune.com/bangladesh/327241/waterlogging
- The Business Standard, 7 October 2023: https://www.tbsnews.net/bangladesh/dhaka-residents-suffer-constant-rain-causes-waterlogging-traffic-jams-713502

### Bhayli, Vadodara

The current 2019 evidence reports recurring waterlogging at the TP-3 / TP-4 area level and attributes it to incomplete drainage. It does not identify a surveyed flooded street, event depth, duration or water velocity. Nearby OSM roads in the event evidence GeoJSON are investigation candidates only, explicitly not confirmed flooded. They cannot be used as numerical depth calibration points.

Source:
- Times of India, 1 July 2019: https://timesofindia.indiatimes.com/city/vadodara/after-downpours-deluge-of-woes-in-developing-areas/articleshow/70015980.cms

### Current calibration verdict

| Calibration requirement | Savar | Bhayli |
|---|---|---|
| Dated event context | Available | Available (area-level) |
| Event geolocation with surveyed road point | Not available | Not available |
| Measured road water depth with timestamp | Not available | Not available |
| Measured flow velocity / direction | Not available | Not available |
| Verified road passability / vehicle class | Qualitative media report only | Not available |
| Local numerical depth-speed calibration possible | **No** | **No** |

The event records are used to audit spatial plausibility and guide future field validation, not to fit the depth-speed coefficients. No local calibration is claimed.

## 4. Flow velocity and rainfall boundaries

The depth-speed curve concerns standing water. It does not provide a calibrated velocity-dependent passability equation. The application therefore records flow velocity as **not modelled** and does not invent a velocity penalty or safe-current threshold. A future velocity model requires field measurements and a defensible vehicle-specific stability / authority rule.

Rainfall is not converted directly into road depth. The project currently has regional gridded rainfall context and terrain-derived flow-corridor screening, but not a calibrated catchment runoff, drainage-capacity, surface-storage or 2D hydraulic model. DEM flow accumulation is a susceptibility / routing indicator, not water depth or discharge. A rainfall-to-depth model requires local gauge forcing, catchment and imperviousness inputs, drainage and culvert inventory, boundary conditions, calibration events and independent validation.

The Copernicus Global Flood Monitoring product's Exclusion Mask and Advisory Flags must be reviewed alongside any future SAR flood layer. Urban impervious surfaces and dense vegetation can limit SAR detection; masked pixels are not dry observations. See the GFM Product User Manual: https://extwiki.eodc.eu/gfm_assets/gfm4.0_pum_2025.pdf

For Bangladesh-specific road-damage evidence, a Teesta River Basin study developed road-damage functions using measured/reported depth, flow velocity and road characteristics. It concerns **structural road damage**, not the vehicle-speed curve implemented here, so its coefficients are not substituted into this trafficability model:
- https://doi.org/10.1016/j.pdisas.2022.100269

## 5. Route and export semantics

- Baseline / closure analysis retains its existing network-distance metrics.
- The new depth-aware route is a separate minimum-travel-time path; it can differ from the minimum-distance path.
- The speed estimate is min(OSM free-flow speed estimate, transferred depth-curve speed).
- Depth is applied only to selected flow-exposure candidate links; unselected links retain baseline speeds.
- At or above 300 mm, selected links are unavailable to this light-vehicle screening route.
- Scenario JSON schema version 3 and facility CSV include depth, model identity, DOI, local calibration status, flow-velocity status and facility-level travel-time deltas.
- A selected link with a depth scenario is not an observed closure. Only a designated authority can approve a real closure or reopening.

## 6. Next evidence required for local calibration

1. Acquire and QA BWDB SW69 water-level observations for Savar's October 2023 event window; confirm station datum, time interval, missingness and relevance to local drainage boundary conditions.
2. Acquire and classify available Sentinel-1 scenes for both events, including pre-event reference, acquisition time, Exclusion Mask, Advisory Flags and likelihood layers; independently compare with dated reports or field evidence.
3. Obtain BMD / IMD station identity and timestamped rainfall series for the actual catchments rather than assigning regional totals to study-area roads.
4. Field-survey road crown and low points, crossfall, water depth, flow velocity/direction, duration, road surface, vehicle type and observed passability with synchronized GPS/time and photographs.
5. Build and validate a catchment/drainage model before estimating depth from rainfall. Hold out at least one event or set of surveyed locations for independent validation.
6. Fit local speed / passability parameters only when matched depth + speed or passability observations exist. Report confidence intervals, vehicle classes, validation metrics and transferability; otherwise retain this literature-based screening function.

## 7. Reproducible software tests

frontend/src/FloodTransportModel.test.ts checks curve units, free-flow capping, monotonic speed reduction, the 300 mm screening boundary, invalid inputs, shortest-time route switching, alternative routes around impassable edges and explicit non-modelling of flow velocity. Browser E2E verifies the depth control, passability count and exported model provenance for both study areas.


## 8. Routing input integrity

The browser-side routing engine now applies explicit input checks before travel-time routing:

- OSM `maxspeed` values with `mph`, `mi/h`, `km/h`, `kph`, `kmh` or knot units are converted to km/h. Multiple unconditional numeric values use the lowest valid limit. Conditional values containing `@` and symbolic values such as `signals` or `GB:urban` are not guessed; the existing road-class default is used instead.
- A `junction=roundabout` feature is treated as one-way when no explicit `oneway` tag is present. Explicit `oneway=no` remains bidirectional.
- `oneway=reversible`, `oneway=alternating` and unrecognized non-empty direction tags are excluded from routing and snapping because their permitted direction cannot be established from the static extract. The interface reports how many such links were excluded.
- If a road's declared length is missing, non-finite or non-positive, its length falls back to the sum of geodesic lengths along the full polyline, not the straight-line distance between its endpoints. Zero-length geometries are excluded.
- Travel-time routing rejects non-finite or non-positive edge lengths and free-flow speeds. A depth-screened edge at or above the model's impassability threshold remains unavailable (infinite travel time).

These are data-integrity and directionality safeguards, not local traffic calibration. Road-class default speeds remain assumptions; no live traffic or measured emergency-vehicle speeds are available.
