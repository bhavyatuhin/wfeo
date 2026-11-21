# API inventory

## A. Internal API (FastAPI, implemented in Phase 0)

Base: `http://localhost:8000`. Interactive docs: `/docs`. Frontend dev server proxies `/api`.

| Method | Path | Purpose | Tests |
|---|---|---|---|
| GET | `/api/health` | Liveness and version; exposes no configuration or credentials | `tests/test_api.py` |
| GET | `/api/evidence-classes` | Definitions of the four evidence classes | `tests/test_api.py` |
| POST | `/api/study-area/validate` | Validate a GeoJSON Polygon (`[lon, lat]`); returns km2 in EPSG:32646, whether it is within 5-15 km2, errors and warnings | `tests/test_api.py`, `tests/test_geometry.py` |

Planned (not implemented): road graph and metrics, hazard layers, scenarios, accessibility, optimisation.
Add each to this table when built.

## B. External APIs (none called yet)

> Endpoints and limits below were written from memory and are **UNVERIFIED**. They must be checked against provider
> documentation before first use; update this table with the date checked. No response from any of these APIs has been
> seen by this project, and none is reproduced here.

| Provider | Purpose | Access route (to verify) | Auth | Python client | Status |
|---|---|---|---|---|---|
| OpenStreetMap / Overpass | Roads, facilities | Overpass API through OSMnx | none | `osmnx` | Not called |
| Copernicus DEM | Elevation tiles | Public cloud bucket or CDSE | none expected / CDSE | `rasterio`, `httpx` | Not called |
| NASA GES DISC (GPM IMERG) | Rainfall | Earthdata-authenticated HTTPS / OPeNDAP | Earthdata Login | `earthaccess` (candidate), `xarray` | Not called |
| Copernicus Data Space (Sentinel-1) | SAR scenes and catalogue | OData / STAC catalogue, token-authenticated download | CDSE account | `httpx` (candidate) | Not called |
| WorldPop | Population grid | HTTPS file download | none expected | `httpx`, `rasterio` | Not called |
| Open-Meteo | Weather context | REST (forecast and archive endpoints) | none (free tier) | `httpx` | Not called |

## C. Rules for external calls

1. **Record, never fabricate.** Save each raw response/file under `data/raw/` and a manifest in
   `data/manifests/` (URL, parameters, UTC time, status, tool versions, SHA-256).
2. **No fixtures posing as responses.** Test stubs must be labelled SYNTHETIC and live in `backend/tests/fixtures/`.
3. **Tests do not call the network by default.** Live tests use `@pytest.mark.network`.
4. **Credentials** come from `Settings` (environment). Never log request headers or tokens.
5. **Be polite:** cache, back off on errors, respect each provider's published limits.
6. **Failures are results:** if a call fails or returns no data, record the failure; do not substitute data.
