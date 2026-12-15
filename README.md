# evalflake

**Your LLM evals are flaky. evalflake tells you which failures are real.**

Run your evals a few times on `main` and on your PR. evalflake compares every case, runs an exact statistical test, and blocks the merge only for regressions that are not noise. Flaky evals, old failures and timeouts stop crying wolf.

[![ci](https://github.com/victorbarrera1/evalflake/actions/workflows/ci.yml/badge.svg)](https://github.com/victorbarrera1/evalflake/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)

![evalflake catching a prompt regression among flaky evals](docs/demo.gif)

```bash
pip install git+https://github.com/victorbarrera1/evalflake
```

Zero dependencies, no API keys, no LLM-as-judge. Works with anything that writes JUnit XML or JSON.

## Why?

LLM outputs change from run to run, so eval suites flicker. One public analysis of CI data from five open-source repos found that **a passing eval failed on the next run about 1 time in 40** ([source](https://dev.to/garmdotcom/how-noisy-are-llm-evals-in-ci-16e9)). Teams react in one of two bad ways:

- **"Any failure blocks the PR."** The gate fires on noise and on bugs that were already on `main`. People learn to force-merge.
- **"Pass rate must stay above 85%."** Averages hide the one eval that went from 5/5 to 0/5 because someone deleted a line from the prompt.

evalflake judges **each eval against its own baseline**:

| On `main` | On your PR | evalflake says | Blocks? |
|---|---|---|---|
| 5/5 | 0/5 | ✗ **regression** (p=0.004, corrected for multiple comparisons) | yes |
| 5/5 | 2/5 | ? **inconclusive**, and how many runs would settle it | no (configurable) |
| 3/5 | 2/5 | ~ **flaky**, no significant change | no |
| 0/5 | 0/5 | · **still-failing**, not your PR's fault | no |
| 4/4 + 1 timeout | 3/3 + 2 timeouts | ✓ **stable**, errors counted apart from failures | no |

## Quick start

**1. Run your evals a few times on each side.** `evalflake run` repeats any command and puts `{out}` where the result file goes:

```bash
git switch main
evalflake run -n 5 -o runs/base -- pytest evals --junitxml {out}

git switch my-prompt-change
evalflake run -n 5 -o runs/head -- pytest evals --junitxml {out}
```

**2. Compare.**

```bash
evalflake compare --base runs/base --head runs/head
```

Exit code `1` means a real regression, `0` means ship it. Add `--markdown report.md` for a PR comment, or `--format json` for scripts.

**3. Find out which evals are safe to gate on.**

```bash
evalflake audit runs/base
```

```
evalflake audit · 10 runs · 6 cases

  test_support_bot::test_escalates_angry_customers              10/10  ✓ safe to gate
  test_support_bot::test_greets_customer_by_name                 7/10  ~ flaky (70%)
  test_support_bot::test_order_status_is_valid_json             10/10  ✓ safe to gate
  test_support_bot::test_refund_policy_mentions_30_days         10/10  ✓ safe to gate
  test_support_bot::test_replies_in_spanish                      0/10  · always fails
  test_support_bot::test_tracking_lookup                 8/8 (+2 err)  ! passes, but 2 runs could not run
```

## Works with your eval tool

| Tool | How to get a result file |
|---|---|
| **pytest** | `pytest evals --junitxml {out}` |
| **DeepEval** | DeepEval test files are pytest files: `pytest evals --junitxml {out}` |
| **promptfoo** | `evalflake run --ext junit.xml -o runs/head -- promptfoo eval --output {out}` (promptfoo writes JUnit for `.junit.xml` paths) |
| **pytest-repeat** | `pytest --count 5 --junitxml out.xml`: repeated ids like `test_x[2-5]` are merged automatically |
| **anything else** | write JSONL, one line per execution: `{"id": "refund_policy", "status": "pass"}` |

JSON records can use `id` / `name` / `case` / `test` for the case and `status` (`pass`, `fail`, `error`, `skip`), `passed`, or `success` for the outcome. When a record has no `status`, a truthy `error` field marks the run as *could not run*.

## GitHub Action

```yaml
- uses: victorbarrera1/evalflake@v0.1.1
  with:
    base: runs/base   # result files from main (e.g. downloaded artifact)
    head: runs/head   # result files from this PR
    fail-on: regression
```

The verdict table lands in the job summary, and the `report` output is a Markdown file you can post as a PR comment.

## How it works

For each case evalflake counts passes and failures on each side. Errors and skips are kept apart: a timeout tells you nothing about answer quality.

1. **One-sided Fisher exact test** per case: is the head pass rate lower than base by more than chance allows? Exact, so it works with 3 to 10 runs, where normal approximations break.
2. **Holm–Bonferroni correction** across cases, so a big suite does not produce a false alarm every run.
3. **Only cases that could ever be significant count** toward the correction (Tarone's trick for discrete tests). An eval that passed all 10 runs on both sides cannot be a regression, so 500 stable evals do not make the one broken eval harder to catch.
4. **Classification**: regression, improved, inconclusive (a clear drop the runs cannot confirm yet, with the number of runs that would), flaky, still-failing, error, new, removed, stable.

The statistics live in [`stats.py`](src/evalflake/stats.py), about 100 lines, checked against SciPy.

### Does it work?

[`scripts/simulate_false_alarms.py`](scripts/simulate_false_alarms.py) simulates suites where most evals always pass, some are flaky and a few always fail, then counts how often each gate blocks a PR:

| Suite | Gate | PR changed nothing (false alarm) | PR broke one eval (caught) |
|---|---|---|---|
| 30 evals × 5 runs | any failure blocks | 100% | 100% |
| | pass rate drops > 5 pts | 5.5% | 24.9% |
| | **evalflake** | **0.9%** | **60.9%** |
| 30 evals × 10 runs | pass rate drops > 5 pts | 1.5% | 19.8% |
| | **evalflake** | **0.9%** | **99.5%** |
| 200 evals × 10 runs | pass rate drops > 5 pts | 0.0% | 0.0% |
| | **evalflake** | **0.2%** | **92.6%** |

"Broke one eval" means an eval that always passed now passes 10% of the time. The averaged gate barely notices it in a big suite; evalflake does, because it looks at each eval on its own.

## Try the demo

The [support-bot example](examples/support-bot) is a tiny bot with six evals and two prompt versions. It uses a **simulated model** (seeded randomness that follows the system prompt most of the time), so it runs offline, for free, and gives the same result on every machine. Swap in your real client and the evals stay the same.

```bash
git clone https://github.com/victorbarrera1/evalflake && cd evalflake
pip install . pytest
./examples/support-bot/demo.sh
```

The GIF above is recorded from that exact run by [`scripts/demo_gif.py`](scripts/demo_gif.py).

## FAQ

**How many runs do I need?** 5 per side is a good start for small suites; 10 per side catches a broken eval in a suite of hundreds (see the table above). When a drop is real but not yet proven, evalflake says *inconclusive* and tells you how many runs would settle it.

**Isn't running evals 5 times expensive?** Gate only on the evals `evalflake audit` marks as stable, and keep broad quality sweeps as nightly trends. Cache the base runs from `main` instead of recomputing them per PR.

**Does it use an LLM judge?** No. evalflake only reads pass/fail outcomes. If your evals use a judge, its noise is exactly what evalflake absorbs.

## Contributing

Issues and PRs are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
