# Setup

## Prerequisites

| Tool | Version used in Phase 0 | Notes |
|---|---|---|
| Python | 3.12 (>=3.11 required) | |
| uv | 0.11 | Manages the virtualenv and `uv.lock`: https://docs.astral.sh/uv/ |
| Node.js / npm | 22 / 10 | |
| Git | 2.43 | |
| PostgreSQL + PostGIS | not needed yet | See PROJECT_DECISIONS.md D-005 |

GDAL does not need to be installed: the `rasterio` and `pyproj` wheels bundle what they need.
(Verified on Linux x86_64 only. macOS/Windows are untested.)

## Install

```bash
git clone <your-github-url> && cd <repo>
cp .env.example .env        # optional now; needed from Phase 2 for CDSE and Earthdata credentials
make setup
```

## Run

```bash
make backend     # FastAPI on :8000 (interactive docs: http://localhost:8000/docs)
make frontend    # Vite on :5173; proxies /api to :8000
```

Open http://localhost:5173. The panel should read "Connected: transport-resilience-backend v0.0.1".

## Test

```bash
make test            # backend (pytest) + frontend (tsc + vitest)
make lint            # ruff
```

Tests marked `network` (none yet) hit live providers and are excluded from CI.

## Credentials

Credentials live only in `.env` (git-ignored) or the shell environment. Never commit them, paste
them into issues, or log them. `Settings` stores them as `SecretStr`.

## Connect to GitHub

```bash
git remote add origin git@github.com:<org>/<repo>.git
git push -u origin main
```
The CI workflow in `.github/workflows/ci.yml` has not been executed yet (it has never run on GitHub).
