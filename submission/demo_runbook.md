# R-ACCESS — Prototype demonstration runbook

Use this runbook to prepare a clean, repeatable five-minute recording. The two network-analysis paths and the synthetic monitoring demonstration are separate; do not present the synthetic readings as inputs to either routing engine.

## 1. Preflight

1. Use a clean browser window and a stable internet connection.
2. From the repository root, hydrate the data and install dependencies:
   ```bash
   git lfs install
   git lfs pull
   make setup
   ```
3. Open two terminal windows. Run `make backend` in the first and `make frontend` in the second.
4. Confirm the API health endpoint responds at `http://localhost:8000/api/health`.
5. Open the frontend at `http://localhost:5173`.
6. If the API is hosted separately, set `VITE_API_URL` for the frontend build and include the exact frontend origin in the backend `CORS_ORIGINS` allowlist.
7. In a clean browser, confirm both Savar and Bhayli study data load. Do not start recording until the map, Network Analysis workspace and Operations panel are ready.

## 2. Demonstrate the synthetic monitoring state machine

1. Keep the **DEMONSTRATION MODE · SYNTHETIC INPUTS** banner visible.
2. In the water-level input control, set the test value to 50 cm.
3. Select **Add synthetic sample** three times. The state should move from UNKNOWN to WARNING under the illustrative 30 cm watch / 45 cm warning thresholds.
4. Select **Acknowledge advisory**, then **Record demo field check**.
5. Select **Simulate stale reading**. The state must return to UNKNOWN until a fresh sample is added. Add one fresh sample to restore the test alert state, then select **Simulate feed outage** to show the independent feed-loss path to UNKNOWN.
6. State explicitly that the values and thresholds are synthetic/uncalibrated, the field-check action is not a real inspection, and the sample stream is not connected to routing.

## 3. Demonstrate browser-side network recomputation

1. Open the Network Analysis workspace for one study area.
2. Search the screened road candidates by name, highway class, OSM way ID or endpoint-node pair.
3. Select one or more road links as a **hypothetical** closure.
4. Show the recalculated route map, facility accessibility matrix and intervention ranking.
5. Search/filter the facility matrix. Show the before/after distances and any newly disconnected or detoured destinations.
6. Export the active scenario JSON and facility CSV. The JSON is schema version 4 and includes the deterministic ranking rule and model limitations.

## 4. Demonstrate independent backend recomputation

1. In the Operations panel, select **Run Savar N5 server scenario** (recommended for the recording because its documented reference result is compact and interpretable).
2. Wait for the backend response. The panel should show graph diagnostics, the fixed closure assumption, origin snap basis, both travel directions, the searchable facility matrix and scenario limitations.
3. The Savar reference scenario is a hypothetical removal of one 111.08 m one-way OSM segment. Its documented event-side result is 95 mapped healthcare features reachable, 30 routes longer and a 322.77 m median detour among affected routes. Do not describe this as an observed closure.
4. Search the returned facility matrix and use **Download facility impact CSV** and **Download full server JSON**. The JSON contains the complete server response, including route geometries and limitations.
5. If demonstrating Bhayli instead, use **Run Bhayli ford server scenario** and report only the values returned by that live response. The mapped ford is a scenario assumption, not proof of a flooded crossing.

## 5. Failure handling

- If the API is unavailable or inputs are missing, show the visible error. Do not replace it with copied or archived results.
- If the API is slow, wait for the request or stop and retry after checking the service. Do not edit the UI to hide the failure.
- If the map data fails to load, do not record a fabricated or partial success state.
- Do not call the server reference scenario a live sensor response. It is an on-demand recomputation of a fixed, versioned hypothetical scenario.

## 6. Claims to keep out of the recording

- No live sensor is connected.
- Thresholds are illustrative and not locally calibrated.
- The monitoring log is session-only, not a persistent operational audit record.
- The demo field-check action is not a field inspection.
- No road closure or reopening is authorised or changed by the prototype.
- Terrain-derived screening does not prove inundation, hydraulic connectivity or road passability.
- Network distances are not emergency-vehicle travel times.
- No field validation, deployment performance, lives saved or avoided losses are claimed.

## Recording acceptance checklist

- [ ] Clean browser; both study areas load.
- [ ] Synthetic banner remains visible during monitoring demonstration.
- [ ] WARNING and outage → UNKNOWN transitions are shown.
- [ ] Browser-side road selection visibly recalculates route/facility impacts.
- [ ] Facility matrix search/filter works.
- [ ] Server-side Savar or Bhayli scenario returns a fresh response.
- [ ] JSON and CSV exports download and open.
- [ ] All scenario assumptions and limitations are stated.
- [ ] Final video is no longer than five minutes.
