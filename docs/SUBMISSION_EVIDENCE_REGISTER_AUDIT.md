# Submission evidence-register audit

Run from the repository root:

```bash
uv run --project backend python scripts/audit_submission_evidence_register.py
```

The audit checks required columns, unique claim IDs, allowed evidence classes,
non-empty permitted wording and limitations, existence of referenced local
repository paths, and HTTPS syntax for external source URLs. It writes JSON
and Markdown summaries under `reports/submission_evidence_register_audit/`.

A passing result is a traceability gate only. It does not verify that a source
supports the wording, that an event was geolocated correctly, that a model is
scientifically valid, or that the project satisfies competition eligibility.
Those require independent human review.
