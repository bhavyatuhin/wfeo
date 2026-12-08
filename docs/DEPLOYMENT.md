# Production deployment

R-ACCESS uses a static Vite frontend and a separate FastAPI data/API service. The frontend must never pretend that a static-hosted `/api` path is a running Python service.

## Backend: Render Blueprint

1. Open the Render dashboard and create a new Blueprint from `https://github.com/bhavyatuhin/wfeo`.
2. Select the `main` branch after the integration pull request has been merged.
3. Render reads the root `render.yaml` and creates the `r-access-api` web service in Singapore.
4. Wait for the first deployment to finish. Check `https://r-access-api.onrender.com/api/health`, then `/api/datasets` and `/api/network/scenarios`.
5. The build hydrates the processed GeoTIFFs needed by the dataset catalogue without downloading the large raw OSM PBF archives.

The API service is read-only with respect to the repository's research data. It does not need a database for the current map, catalogue or network-scenario endpoints.

## Frontend: Vercel

The Vercel project must use `frontend/` as its Root Directory:

- Framework preset: Vite
- Build command: `npm run build`
- Output directory: `dist`
- Install command: `npm ci`

The `frontend/vercel.json` rewrite proxies every `/api/*` request to the Render API. This keeps browser requests same-origin and avoids a browser-side CORS dependency. The rewrite assumes the Render service keeps the name `r-access-api`; if Render assigns a different service URL, update the destination in `frontend/vercel.json`.

After the Render service is healthy, redeploy the Vercel project so the rewrite is active. The frontend can keep `VITE_API_URL` unset.

## Local development

- Start FastAPI from `backend/` on port 8000.
- Start Vite from `frontend/` on port 5173.
- Vite's development proxy forwards `/api` to `http://localhost:8000`.

For a direct cross-origin frontend/backend setup, set `VITE_API_URL` to the API origin and configure `CORS_ORIGINS` on the backend. Do not commit credentials or provider tokens.

## Operational checks

After deployment, verify all of the following rather than relying on the process health endpoint alone:

- `GET /api/health` returns HTTP 200.
- `GET /api/datasets` returns both Savar and Bhayli, with integrity and layer availability reported separately.
- `GET /api/datasets/savar/summary` and `GET /api/datasets/bhayli/summary` return their own study metadata.
- `GET /api/datasets/{study_id}/layers/{layer_id}` returns valid GeoJSON for every listed available layer.
- `GET /api/network/scenarios` lists the configured scenarios and their actual required-input availability.
- `POST /api/network/scenarios/{scenario_id}/run` recomputes a result from the deployed road/facility files.
- The browser Operations panel displays API-computed results and shows an explicit error if the API is unavailable; it must not silently substitute archived numbers.

## Known hosting constraint

Render's free web service can sleep after inactivity and cold-start on the next request. That is a hosting limitation, not evidence that the API is healthy or permanently available. For continuous operational availability, use an always-on service plan and monitor the health endpoint. The current product remains a research and planning platform, not an authority-grade live flood warning or road-closure service.
