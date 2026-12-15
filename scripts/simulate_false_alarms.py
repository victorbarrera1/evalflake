"""How often does each gate block a PR that changed nothing, and catch one that broke an eval?

Simulates suites of evals with realistic pass rates (most always pass, some
are flaky, a few always fail), runs each one N times on "base" and "head"
with *no real change*, and counts how often each gate would block the PR.
With ``--broken``, one eval that always passed on base passes only 10% of
the time on head, and the numbers become how often each gate catches it.

Usage:  python scripts/simulate_false_alarms.py [--evals 30] [--runs 5] [--trials 3000] [--broken]
"""

from __future__ import annotations

import argparse
import random

from evalflake.compare import Verdict, compare
from evalflake.model import Outcome, ResultSet

PASS_RATES = [1.0, 1.0, 1.0, 1.0, 0.0, 0.95, 0.8, 0.6, 0.5]


def simulate(evals: int, runs: int, trials: int, broken: bool = False, seed: int = 1) -> dict[str, float]:
    rng = random.Random(seed)
    blocked = {"evalflake": 0, "any failure": 0, "pass rate drop > 5 pts": 0}
    for _ in range(trials):
        base, head = ResultSet(runs=runs), ResultSet(runs=runs)
        for i in range(evals):
            p = rng.choice(PASS_RATES)
            p_head = 0.1 if broken and i == 0 else p
            if broken and i == 0:
                p = 1.0
            for _ in range(runs):
                base.record(f"c{i}", Outcome.PASS if rng.random() < p else Outcome.FAIL)
                head.record(f"c{i}", Outcome.PASS if rng.random() < p_head else Outcome.FAIL)
        result = compare(base, head)
        blocked["evalflake"] += result.counts.get(Verdict.REGRESSION, 0) > 0
        blocked["any failure"] += result.naive_failures > 0
        rate = [sum(s.passed for _, s in side) / (evals * runs) for side in (base, head)]
        blocked["pass rate drop > 5 pts"] += rate[0] - rate[1] > 0.05
    return {gate: count / trials for gate, count in blocked.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--evals", type=int, default=30)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--trials", type=int, default=3000)
    parser.add_argument("--broken", action="store_true", help="break one eval on head")
    args = parser.parse_args()
    change = "one eval broken" if args.broken else "no real change"
    print(f"{args.evals} evals x {args.runs} runs per side, {change}, {args.trials} simulated PRs")
    for gate, rate in simulate(args.evals, args.runs, args.trials, args.broken).items():
        print(f"  {gate:<24} blocks {rate:6.1%} of PRs")


if __name__ == "__main__":
    main()
