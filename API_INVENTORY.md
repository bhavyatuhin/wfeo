# API inventory

## A. Internal API (FastAPI, implemented in Phase 0)

Base: `http://localhost:8000`. Interactive docs: `/docs`. Frontend dev server proxies `/api`.

| Method | Path | Purpose | Tests |
|---|---|---|---|
| GET | `/api/health` | Liveness and version; exposes no configuration or credentials | `tests/test_api.py` |
| GET | `/api/evidence-classes` | Definitions of the evidence classes | `tests/test_api.py` |
| POST | `/api/study-area/validate` | Validate a GeoJSON Polygon (`[lon, lat]`); returns area, CRS checks, errors and warnings | `tests/test_api.py`, `tests/test_geometry.py` |
| GET | `/api/datasets` | Discover Savar and Bhayli datasets, integrity, domain availability and available map layers | `tests/test_datasets_api.py` |
| GET | `/api/datasets/{dataset_id}/summary` | Dataset coverage, counts, evidence classes and limitations | `tests/test_datasets_api.py` |
| GET | `/api/datasets/{dataset_id}/layers/{layer_id}` | Validated GeoJSON for mapped and terrain-derived screening layers | `tests/test_datasets_api.py` |
| GET | `/api/network/scenarios` | Configured hypothetical closure scenarios and required-input availability | `tests/test_api.py` |
| POST | `/api/network/scenarios/{scenario_id}/run` | Rebuild directed road graph, remove the configured hypothetical link, recompute facility routes and return mapped baseline/alternative/closed-link geometries | `tests/test_api.py`, `tests/test_network_disruption.py` |

## B. External APIs

> These services are called directly by the browser or through documented public data access routes. Their outputs remain
> separate from the project's locally archived and independently validated event evidence.

| Provider | Purpose | Access route | Auth | Client | Status |
|---|---|---|---|---|---|
| Open-Meteo Elevation / Forecast / Flood | Elevation, rainfall context and river-discharge context for the selected map point | REST APIs: `api.open-meteo.com/v1/elevation`, `api.open-meteo.com/v1/forecast`, `flood-api.open-meteo.com/v1/flood` | No key for the public tier | Browser `fetch` | Connected in Hydrology inspector; point-based context, not street-level flood depth |
| NASA EOSDIS GIBS | Daily MODIS Terra true-colour imagery | WMTS: `gibs.earthdata.nasa.gov/wmts/epsg3857/best` | No key for public tiles | Leaflet tile layer | Connected as a selectable basemap |
| Copernicus EMS Global Flood Monitoring (GFM) | Sentinel-1 observed flood extent | Public WMS-T: `geoserver.gfm.eodc.eu/geoserver/gfm/wms`, layer `gfm:observed_flood_extent_group_layer`, date via `TIME` | No account for public WMS-T | Leaflet `tileLayer.wms` | Connected as a date-selectable map overlay; availability depends on acquisition/date and SAR quality masks |
| OpenStreetMap tile service | Basemap context | `tile.openstreetmap.org/{z}/{x}/{y}.png` | No key; usage policy applies | Leaflet tile layer | Connected as light/dark fallback basemap |

## C. Rules for external calls

1. **Record, never fabricate.** Save each raw response/file under `data/raw/` and a manifest in
   `data/manifests/` (URL, parameters, UTC time, status, tool versions, SHA-256).
2. **No fixtures posing as responses.** Test stubs must be labelled SYNTHETIC and live in `backend/tests/fixtures/`.
3. **Tests do not call the network by default.** Live tests use `@pytest.mark.network`.
4. **Credentials** come from `Settings` (environment). Never log request headers or tokens.
5. **Be polite:** cache, back off on errors, respect each provider's published limits.
6. **Failures are results:** if a call fails or returns no data, record the failure; do not substitute data.
