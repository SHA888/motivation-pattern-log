# scripts/tests/

Offline regression tests for `validate_predictions.py` and `validate_patterns.py`,
plus a change detector for the inert publication workflow (MPL-R02-1).

Run from `scripts/`:

```bash
uv sync --locked
uv run --locked --no-sync python -m unittest discover -s tests -p 'test_*.py' -v
```

- Standard library `unittest` only; no extra dependencies and no network access.
- Fixtures are synthetic and written to temporary directories, never to the real
  `predictions/` or `patterns/` trees.
- `test_repository_guards.py` pins the Git blob SHA of
  `.github/workflows/publish-prediction.yml`. Changing the publication hold
  requires an owner-approved update to that constant.
- `test_notify_due.py` covers retrospective reminder eligibility (MPL-R02-3): a
  prediction is listed only in a month after its inclusive window's final month.
  Every month is passed explicitly; the tests never read the system clock.
- `test_draft_prediction_freshness.py` covers the prior-month digest freshness
  gate (MPL-R02-4). Positive cases call only the pure selection helpers;
  blocked cases drive `main()` with fail-on-call doubles, so no test drafts a
  prediction, builds a model client or makes an API call. Filesystem metadata
  and path-resolution errors are simulated or provoked in temporary trees and
  must surface as gate diagnostics. The gate checks file availability, not
  source coverage or content quality.
- `test_audit_signal_archive.py` covers the offline, metadata-only archive audit
  CLI (MPL-R02-5). Fixtures are neutral synthetic JSON (empty objects as signal
  entries) and placeholder Markdown; one test audits the canonical W21-W31 pairs,
  whose file bytes are read but whose output carries only aggregate fields. The
  tests also cover symlinked archive paths, strict ISO week and timestamp
  metadata, and the 9999-W52 upper bound. Source coverage is always unknown.
- These tests do not cover citation-file existence or claim-level source
  verification; the schema validators do not implement those checks.
