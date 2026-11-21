# Urban flood transport resilience - Savar, Bangladesh

WFEO 2027 Sustainable Transport Engineering, Challenge 4: Resilient Urban and Territorial
Transport Systems. (Working repository; the project has deliberately not been named yet.)

The system will acquire real road-network data for one 5-15 km2 study area in Savar, analyse
connectivity and criticality, combine terrain, rainfall and SAR-detected flood observations,
simulate road disruptions, measure essential-service accessibility and population impact, and
optimise affordable interventions under a fixed budget.

**Status:** Phase 0 (foundation) complete, awaiting review. No study area chosen and no real data
acquired yet. See [PHASE_TRACKER.md](PHASE_TRACKER.md).

## Read first

| File | Purpose |
|---|---|
| [PROJECT_MASTERPLAN.md](PROJECT_MASTERPLAN.md) | Scope, architecture, phases |
| [SCIENTIFIC_METHOD.md](SCIENTIFIC_METHOD.md) | Methods, definitions, validation, limits of claims |
| [DATA_SOURCES.md](DATA_SOURCES.md) | Every dataset: source, licence, resolution, limitations |
| [API_INVENTORY.md](API_INVENTORY.md) | Internal and external APIs |
| [PROJECT_DECISIONS.md](PROJECT_DECISIONS.md) | Decision log |
| [PHASE_TRACKER.md](PHASE_TRACKER.md) | Progress, gates, next task |
| [CLAUDE.md](CLAUDE.md) | Persistent instructions for Claude Code |
| [docs/SETUP.md](docs/SETUP.md) | Install and run |

## Quick start

```bash
make setup      # uv sync + npm install
make backend    # http://localhost:8000  (docs at /docs)
make frontend   # http://localhost:5173
make test
```
