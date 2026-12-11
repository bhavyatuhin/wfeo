# Bhayli Census 2011 workbook acquisition

The catalog identifies the original ORGI resource as catalog `6677`, download
`9754`, filename `DDW_PCA2419_2011_MDDS with UI.xlsx`. Acquire it without
manual renaming or silently replacing prior evidence:

```bash
uv run --project backend python scripts/acquire_bhayli_census_workbook.py
```

The script downloads only from the fixed HTTPS Census of India resource,
rejects redirects outside the official Census hosts, enforces a 100 MiB limit,
checks the XLSX ZIP structure and CRCs, and refuses to overwrite either an
existing workbook or provenance sidecar. It writes the original bytes under
`data/raw/bhayli_census_2011/` (ignored by Git) and a neighbouring
`.provenance.json` containing retrieval time, final URL, byte count, and
SHA-256.

A successful acquisition is not a verified population extraction. It does not
prove that a particular worksheet row is Ward 26, and it does not establish
that the 2011 ward polygon matches the project's study circle. Those remain
separate validation gates. Do not copy values from secondary websites into the
crosswalk.
