# Project decisions

Status: **Accepted** (in force), **Proposed** (needs review), **Open** (undecided, needs a human).

| ID | Status | Decision | Rationale / consequences |
|---|---|---|---|
| D-001 | Accepted | Monorepo: `backend/`, `frontend/`, `data/`, `docs/` | One history for code, methods and docs; simple CI. |
| D-002 | Accepted | Python >=3.11 (developed on 3.12), FastAPI backend; managed with **uv** and a committed `uv.lock` | Reproducible installs. uv is a tool choice not specified in the brief; pip users can export a requirements file. |
| D-003 | Accepted | React 19 + TypeScript + Vite + react-leaflet; Vitest for tests | As specified (React/TS/Leaflet). Vite dev server proxies `/api`. |
| D-004 | Accepted | **CRS policy:** exchange/storage EPSG:4326 (lon, lat); all lengths/areas computed in EPSG:32646 (WGS 84 / UTM 46N, 90-96E) | Savar (~90.3E) is in zone 46; scale distortion there is ~0.1% in area. Code warns for geometries outside the zone. |
| D-005 | Accepted | **PostGIS deferred.** Use files + manifests until a concrete need (multi-user state, spatial joins at scale) | The study area is small; files are simpler and reproducible. Revisit at Phase 5-7. |
| D-006 | Accepted | Evidence classes (`observed_flood`, `environmental_susceptibility`, `simulated_disruption`, `context`) are enforced by `Provenance` validation | Implements the rule against conflating observed, susceptible and simulated. |
| D-007 | Accepted | **Synthetic data policy:** synthetic values may appear in isolated tests and a visibly labelled prototype demonstration only; they must never be stored in observed-data products or represented as live/observed evidence | Enables workflow demonstration without contaminating the research record. |
| D-008 | Accepted | Credentials only via environment variables / git-ignored `.env`; stored as `SecretStr` | Rule from the brief. |
| D-009 | Accepted | Raw data is not committed; each acquisition writes a manifest (URL/query, UTC time, tool versions, SHA-256) that is committed | Reproducibility without large files. |
| D-010 | Accepted | Phase 0 map uses OpenStreetMap standard tiles for development only | OSM's tile servers are not for heavy production use; replace before any public deployment. Attribution is shown. |
| D-011 | Accepted | Solution name: **R-ACCESS — Resilient Access Continuity and Early-warning Support System** | A clear operational concept tying monitoring to transport continuity; repository remains `wfeo`. |
| D-012 | Accepted | Review gate after every phase | Per instruction ("do not proceed beyond the initial foundation without review"). |
| D-013 | **Open** | Exact study-area polygon (5-15 km2, Savar) | Human decision at the Phase 1 gate, informed by a screening table. |
| D-014 | **Open** | Code licence and data-sharing terms for outputs | Depends on competition rules and the licences in DATA_SOURCES.md (e.g. ODbL share-alike on derived OSM databases). |
| D-015 | **Open** | Flood event(s) used as the observed record | Depends on which Sentinel-1 acquisitions actually exist (Phase 2). |
| D-016 | **Open** | Which facility types count as "essential services" | Proposed: hospitals, clinics, fire stations, schools; needs sign-off (Phase 1). |
| D-017 | **Open** | Travel-speed assumptions per road class | Must be documented as assumptions with sensitivity ranges (Phase 4). |
| D-018 | **Open** | Intervention types and unit-cost sources | No costs are assumed until a source or local engineering input exists (Phase 6). |
| D-019 | **Open** | Hosting/deployment | No Vercel project is currently linked; backend hosting and API connectivity must be resolved before a public production deployment. No paid services without approval. |
| D-020 | Accepted | **Human-authorised road status:** sensor thresholds create advisories only; closure and reopening require a designated authority or trained human verification | Prevents a low-cost sensor or unvalidated threshold from making unsafe autonomous road-status decisions. |
| D-021 | Accepted | **Separate case studies:** Savar and Bhayli retain independent boundaries, source data, assumptions and results | Prevents false cross-country comparability or combined risk scoring. |

## Template for new entries

`D-0NN | Status | Decision | Why, alternatives rejected, consequences`
