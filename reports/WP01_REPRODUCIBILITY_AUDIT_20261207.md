# WP01 — Research reproducibility audit

**Audit date:** 2026-12-07  
**Repository:** `bhavyatuhin/wfeo`  
**Branch:** `main`  
**Audited commit:** `f51d39fee01ccf970fb824dbe0753dcc9621848f`

## Scope and method

This is a repository-metadata and source-document audit. It inspected the recursive Git tree, current README and research/data documentation, the setup guide, the CI workflow, the backend dataset catalogue, representative processing scripts, the rainfall source manifest, and representative Git LFS pointer files.

It did **not** download all Git LFS objects, execute the geospatial processing scripts, inspect every raster/vector payload, or independently regenerate the local inventory. Findings below distinguish what GitHub metadata proves from what still requires a hydrated local checkout.

## Verified repository snapshot

| Item | Current GitHub observation |
|---|---:|
| Tracked file blobs | 421 |
| Raw data files | 21 |
| Processed data files | 264 |
| Total files under `data/raw/` and `data/processed/` | 285 |
| Research scripts under `scripts/` | 42 |
| Backend files | 40 |
| Frontend files | 16 |
| Documentation files under `docs/` | 4 |
| Submission files | 6 |
| Report files | 4 |
| Files matching current Git LFS attribute patterns (`.pbf`, `.tif`, `.csv`, `.zip`) | 143 |

The LFS-pattern count is a count of tracked paths covered by `.gitattributes`, not a claim that 143 unique remote objects were independently downloaded and verified. Four representative files (GeoTIFF, CSV, PBF and ZIP) were confirmed to be Git LFS pointer stubs. Their pointer records contain SHA-256 object IDs and declared byte sizes. Remote object availability and hydrated-content hashes remain unverified in this audit.

## Findings

### F-01 — Setup guide contained a false CI status

`docs/SETUP.md` said the GitHub Actions workflow had never run. The current main-branch Actions history contains successful runs, including [47854419075](https://github.com/bhavyatuhin/wfeo/actions/runs/47854419075) for the audited commit. **Fixed in this WP01 commit:** the guide now links to the current successful run and clarifies that CI does not verify hydrated LFS data.

### F-02 — Research-status revision and CI reference were stale

`docs/RESEARCH_STATUS.md` named an older repository revision and an older successful workflow run as the latest. **Fixed in this WP01 commit:** the revision and CI link now refer to the audited `main` commit and its successful run.

### F-03 — The checked-in data inventory is stale and locally generated

The current report is named `reports/data_inventory_summary_20261205_134128.txt` and says it was generated on 2026-12-05 from a Windows Downloads directory. It reports 430 files and 0.802 GB. The current GitHub tree has 421 tracked file blobs; its LFS pointer metadata indicates that some large assets are represented in Git by small pointer files, not by their hydrated byte size. These numbers measure different things and must not be compared as though they were the same inventory.

The companion CSV is a Git LFS pointer with declared object size 48,538 bytes. The current repository contains no populated files under `data/manifests/` (only `.gitkeep`). A rainfall manifest exists beside its source files, but a project-wide, current, checksum-backed manifest is not yet present.

**Action:** retain the 2025-12-05 inventory as a historical snapshot; do not overwrite it with guessed byte totals. A fresh inventory should be generated from a hydrated checkout and should report Git-tracked path, LFS pointer metadata, hydrated file size, SHA-256, and verification status separately.

### F-04 — Backend catalogue is a runtime availability/integrity catalogue, not a complete research provenance register

`backend/app/datasets/catalog.py` checks expected boundary, terrain, hydrology, road, facility, susceptibility, road-exposure, network-resilience and healthcare-accessibility files and exposes a limited set of map layers. This is useful for runtime discovery and integrity checks, but it does not inventory every research output or establish acquisition provenance for every file. Do not treat API catalogue availability as a complete source-to-result chain.

### F-05 — Research outputs exist beyond the currently exposed map layers

The tree includes a broad set of processing scripts and engineering outputs, including Bhayli catchment delineation and sensitivity material. The catchment summary records four depression-conditioning scenarios and explicitly documents large area changes and candidate overlap. These outputs should remain classified as terrain-derived D8 screening, not surveyed watersheds or measured discharge. The API catalogue and frontend layer list expose only a subset of the repository's research outputs; map integration should be handled as a separate engineering work package, not by mislabelling the research files as missing.

### F-06 — Provenance is uneven

The rainfall source manifest includes provider, dataset page, source URLs, download dates, byte sizes and SHA-256 values. By contrast, the repository-wide `data/manifests/` directory is empty. Some generated summaries carry source paths and limitations, but the project does not yet enforce one consistent manifest format for every acquisition and major derived output.

## Corrections made in this commit

1. Removed the false “CI has never run” statement from `docs/SETUP.md`.
2. Updated `docs/RESEARCH_STATUS.md` to the audited revision and latest successful CI run.
3. Added this audit record so the inventory, LFS and provenance limitations are explicit and traceable.

## Verified full-data result (2026-12-07)

[Data integrity audit run 47885629301](https://github.com/bhavyatuhin/wfeo/actions/runs/47885629301) hydrated the LFS archive and passed strict verification on commit `dc5a586`. It checked 288 tracked data files: 139 Git LFS objects (1,980,495,504 declared bytes) matched their pointer SHA-256 and size; 149 ordinary files were hashed. There were zero missing files, unhydrated pointers, SHA-256 mismatches, size mismatches or missing pointer metadata. The initial exception was a 509-byte Savar evidence CSV covered by the global CSV LFS attribute but stored as an ordinary Git blob; it was explicitly exempted in `.gitattributes`.

## Remaining work / acceptance gaps

- The first full audit verified the LFS archive successfully; rerun after data or attribute changes. The generated report records Git pointer sizes separately from hydrated file sizes and hashes.
- Review the eight exact duplicate groups and decide whether any versioned outputs can be safely de-duplicated after checking script references and research history.
- Add source/processing manifests for major derived engineering outputs, including script commit, input paths and hashes, parameters, software versions, output paths and limitations.
- Reconcile every important output against its generating script and inputs. This audit sampled representative workflows; it did not trace all 264 processed files.
- Review archived `.before_*` scripts and duplicate-looking outputs before any cleanup. No research data or archived code was deleted.
- Add a CI or scheduled verification path for selected required LFS objects if the cost and runtime are acceptable; keep full 2 GB hydration out of every normal code-only CI run unless intentionally justified.

## WP01 status

**Partially complete.** Repository structure, the full LFS archive, current CI state, catalogue scope and documentation drift have been audited. The latest strict full-data run [47889302180](https://github.com/bhavyatuhin/wfeo/actions/runs/47889302180) passed on commit `84c18f2`: 299 tracked data files were inventoried, 139 LFS objects (1,980,495,504 declared bytes) were verified and 160 ordinary files were hashed. There were zero missing files, unhydrated pointers, hash mismatches, size mismatches or missing pointer metadata. The inventory and eight exact-duplicate groups (17 paths) are committed under `reports/data_audit/`. Exhaustive source-to-output traceability for all major processed outputs remains open.
