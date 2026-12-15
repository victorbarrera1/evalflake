# Contributing to evalflake

Thanks for helping! evalflake is small on purpose: zero runtime dependencies, Python 3.10+, and statistics you can read in one sitting.

## Setup

```bash
git clone https://github.com/victorbarrera1/evalflake && cd evalflake
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

## Branches (git flow)

- `main` holds released versions only, each one tagged (`v0.1.0`, ...).
- `develop` is where the next version comes together.
- Work on `feature/<short-name>` branches created from `develop`, and open your PR against `develop`.
- Releases go through `release/<version>` and are merged into `main` and back into `develop`.
- Urgent fixes for a release go through `hotfix/<version>` from `main`.

## Commits

Small commits, one topic each, in the form `type(scope): description`, for example `feat(parsers): read TAP output`. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`.

## What makes a good PR

- A test for every behavior change. Statistical code needs a test against a known value (SciPy, R or a textbook table).
- No new runtime dependencies. Dev-only tools are fine.
- Update `CHANGELOG.md` under **Unreleased**.
- If you add an input format, add a small fixture and a row to the README table.

## Reporting a wrong verdict

Wrong verdicts are the most valuable bug reports. Please attach the result files (or the JSON from `evalflake compare --format json`) and say what you expected.
