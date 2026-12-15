# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.1] - 2026-12-15

### Fixed

- Reports print correctly in Windows consoles that use cp1252 (output is now UTF-8).

### Changed

- Python 3.10 or newer is required. GitHub's runners no longer ship 3.9, which is past end of life.

## [0.1.0] - 2026-12-15

### Added

- `evalflake compare`: per-case comparison of base and head runs with a one-sided Fisher exact test, Holm correction and Tarone's filter for cases that can never be significant.
- Verdicts: regression, improved, inconclusive (with the runs needed to decide), flaky, still-failing, error, new, removed, stable.
- `evalflake audit`: finds which evals are stable enough to gate on.
- `evalflake run`: repeats any eval command, one result file per run, with `EVALFLAKE_RUN` set.
- Readers for JUnit XML (pytest, DeepEval, promptfoo) and JSON/JSONL; pytest-repeat ids are merged.
- Terminal, Markdown (PR comment and GitHub job summary) and JSON reports.
- GitHub Action.
- Support-bot example with a simulated model, demo GIF and false-alarm simulation.

[Unreleased]: https://github.com/victorbarrera1/evalflake/compare/v0.1.1...develop
[0.1.1]: https://github.com/victorbarrera1/evalflake/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/victorbarrera1/evalflake/releases/tag/v0.1.0
