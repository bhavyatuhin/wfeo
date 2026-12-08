# Production deployment

R-ACCESS is deployed as two services from one Render Blueprint: a FastAPI backend and a static Vite frontend. Both are defined in the root `render.yaml`. The static frontend calls the backend directly through its build-time `VITE_API_URL`; it does not depend on a Vercel rewrite or a same-origin Python process.

## Production: Render Blueprint

1. Open the Render dashboard and create a Blueprint from `https://github.com/bhavyatuhin/wfeo`.
2. Select the `main` branch.
3. Review the two services in `render.yaml` and deploy the Blueprint:
   - `r-access-api`: Python/FastAPI web service in Singapore.
   - `r-access-web`: static Vite frontend served through Render's global CDN.
4. The API build installs Git LFS and hydrates the processed GeoTIFFs needed by the dataset catalogue without downloading the large raw OSM PBF archives.
5. The frontend build embeds `https://r-access-api.onrender.com` as `VITE_API_URL`. The backend CORS allowlist includes `https://r-access-web.onrender.com`.
6. Once both services finish deploying, open `https://r-access-web.onrender.com`.

The API service is read-only with respect to the repository's research data. It does not need a database for the current map, catalogue or network-scenario endpoints.

## Optional: Vercel frontend

The repository also retains `frontend/vercel.json` as a same-origin proxy configuration for the existing Vercel project. If deploying there, set the project Root Directory to `frontend/`, use the Vite preset, `npm ci` as the install command, `npm run build` as the build command and `dist` as the output directory. The rewrite proxies `/api/*` to `https://r-access-api.onrender.com/api/*`. No `VITE_API_URL` variable is required for that configuration.

## Local development

- Start FastAPI from `backend/` on port 8000.
- Start Vite from `frontend/` on port 5173.
- Vite's development proxy forwards `/api` to `http://localhost:8000`.

For a direct cross-origin frontend/backend setup, set `VITE_API_URL` to the API origin and configure `CORS_ORIGINS` on the backend. Do not commit credentials or provider tokens.

## Operational checks

After deployment, verify all of the following rather than relying on the process health endpoint alone:

- `GET https://r-access-api.onrender.com/api/health` returns HTTP 200.
- `GET /api/datasets` returns both Savar and Bhayli, with integrity and layer availability reported separately.
- `GET /api/datasets/savar/summary` and `GET /api/datasets/bhayli/summary` return their own study metadata.
- `GET /api/datasets/{study_id}/layers/{layer_id}` returns valid GeoJSON for every listed available layer.
- `GET /api/network/scenarios` lists the configured scenarios and their actual required-input availability.
- `POST /api/network/scenarios/{scenario_id}/run` recomputes a result from the deployed road/facility files and returns mappable route geometries.
- The browser Operations panel displays API-computed results and shows an explicit error if the API is unavailable; it must not silently substitute archived numbers.
- The Copernicus GFM WMS layer returns tiles for dates with available observations; a transparent layer is not proof of no flooding.

## Hosting constraints

Render's free web service can sleep after inactivity and cold-start on the next request. The frontend allows a longer health-check window and retries periodically, but first access can still be delayed. For continuous operational availability, use an always-on service plan and monitor the health endpoint. The current product remains a research and planning platform, not an authority-grade live flood warning or road-closure service.
