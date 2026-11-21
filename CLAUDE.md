# CLAUDE.md - persistent instructions

Project: urban flood-related transport resilience, one 5-15 km2 study area in Savar, Bangladesh
(WFEO 2027 Challenge 4). **The project has no name yet; do not invent one.**

## Start of every session

1. Read `PHASE_TRACKER.md` (current phase, next task) and `PROJECT_DECISIONS.md` (open decisions).
2. Do only the task authorised in the tracker. **Stop at review gates**; never start the next phase unprompted.
3. At the end: update `PHASE_TRACKER.md`, and `PROJECT_DECISIONS.md` / `DATA_SOURCES.md` /
   `API_INVENTORY.md` / `SCIENTIFIC_METHOD.md` if they changed.

## Non-negotiable rules

- **Never invent** API responses, measurements, coordinates of real features, costs or statistics.
  If something cannot be fetched, say so and record it as a blocker.
- **Never present synthetic data as real.** Synthetic data exists only in `backend/tests/` and is
  labelled SYNTHETIC. It never enters `data/` and is never displayed as an observation.
- **Keep three things distinct** everywhere (code, API, UI, prose): `observed_flood`,
  `environmental_susceptibility`, `simulated_disruption` (+ `context`). Use `app/core/evidence.py`.
- **Document every dataset** (source, retrieval date, licence, resolution, limitations) in
  `DATA_SOURCES.md` *before* using it. Mark facts as UNVERIFIED until checked against the provider.
- **Credentials only in environment variables** (`.env` is git-ignored). Never print or commit them.
- **Reproducibility:** pinned lockfiles, config-driven runs, fixed seeds, manifest with SHA-256 for
  each acquired file. No hidden manual steps.
- **Test important calculations** with known-answer tests (toy graphs/geometries with analytically
  known results). A calculation without a test is not done.
- **No unnecessary paid services.** Ask before adding any.
- **Core before decoration.** No styling or visual features ahead of core functionality.
- Do not state numbers in prose or UI that were not produced by the code from real data.

## Conventions

- CRS: exchange EPSG:4326 (lon, lat); compute lengths/areas in EPSG:32646.
- GeoJSON order is `[longitude, latitude]`.
- Backend: Python >=3.11, FastAPI, type hints, `ruff` (line length 100). Frontend: strict TypeScript.
- Live-network tests use `@pytest.mark.network` and are excluded from CI.
- Raw responses from providers are cached under `data/raw/` with a manifest; tests never call
  providers by default.

## Commands

```bash
make setup           # uv sync + npm install
make backend         # FastAPI :8000
make frontend        # Vite :5173
make test            # pytest + tsc + vitest
make lint            # ruff
```

## Repo map

```
backend/app/core/      config, evidence (provenance), geometry
backend/app/api/       routes
backend/tests/         tests; fixtures/ is SYNTHETIC only
frontend/src/          React + TS + Leaflet
data/{raw,interim,processed}/   not tracked; data/manifests/ tracked
docs/SETUP.md
```

## Communication

Report what was done, what was run and its real result, what was not done, and blockers. Do not
claim something works unless it was executed.
