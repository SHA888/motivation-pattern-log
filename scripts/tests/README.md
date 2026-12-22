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
- These tests do not cover citation-file existence or claim-level source
  verification; the schema validators do not implement those checks.
