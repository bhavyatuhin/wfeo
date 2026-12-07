# Phase 1 integration overlay

This archive is an overlay for the existing `wfeo2027-challenge4` repository, not a complete project.
Copy/merge the included paths into the matching locations in the existing repository. Do not delete
or replace existing `backend/app/core`, frontend, `.env.example`, or root project files.

Included paths:
- `backend/app/acquisition/`: OSM acquisition and candidate screening modules.
- `backend/app/network/metrics.py`: network metrics with geometric clipping for road lengths.
- `backend/tests/`: Phase 1 tests, synthetic helpers, and a separate `phase1_test_fixtures.py` module (so the original project conftest is not overwritten).
- `configs/candidates.json`: candidate definitions expected by `screening.py`.

The road-length correction uses the full acquired graph for edge geometries and clips each physical
undirected edge to the study polygon. The node-induced in-area graph remains the basis for topology
metrics. This does not solve all boundary-topology interpretation issues; connected components and
intersections remain screening approximations and must be described as such.

Before running, inspect the merge and verify that the original `backend/app/core/config.py`,
`evidence.py`, `geometry.py`, and `backend/pyproject.toml` remain present. The archive's original
`pyproject.toml` and `uv.lock` are deliberately not included because the original repository owns
those files and the supplied `httpx2` dev dependency needs separate resolution.

From the project root in PowerShell:
```powershell
cd backend
uv run pytest
uv run ruff check app tests
uv run python -m app.acquisition.screening --buffer-m 500
```

Real screening makes public Nominatim/Overpass requests. Run it once, politely; do not repeatedly retry
when public services return 429/504/timeout errors. Set `OSM_CONTACT` to a monitored contact email
if appropriate. No real acquisition has been run by preparing this overlay.
