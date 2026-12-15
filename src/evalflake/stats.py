"""Small, dependency-free statistics used to decide whether a drop is real.

Everything here works on tiny counts (a handful of repeated runs per case),
so exact tests are used instead of normal approximations.
"""

from __future__ import annotations

import math
from collections.abc import Sequence


def _hypergeom_pmf(k: int, total: int, successes: int, draws: int) -> float:
    return math.comb(successes, k) * math.comb(total - successes, draws - k) / math.comb(total, draws)


def fisher_one_sided(
    base_pass: int, base_n: int, head_pass: int, head_n: int, alternative: str = "less"
) -> float:
    """One-sided Fisher exact test on a 2x2 pass/fail table.

    ``alternative="less"`` tests whether the head pass rate is *lower* than the
    base pass rate (a regression). ``"greater"`` tests for an improvement.
    """
    if alternative not in ("less", "greater"):
        raise ValueError("alternative must be 'less' or 'greater'")
    if base_n == 0 or head_n == 0:
        return 1.0
    total = base_n + head_n
    successes = base_pass + head_pass
    low = max(0, base_n - (total - successes))
    high = min(base_n, successes)
    if alternative == "less":  # base got unusually many of the passes
        ks = range(base_pass, high + 1)
    else:
        ks = range(low, base_pass + 1)
    p = sum(_hypergeom_pmf(k, total, successes, base_n) for k in ks)
    return min(1.0, p)


def fisher_min_pvalue(base_n: int, head_n: int, total_pass: int, alternative: str = "less") -> float:
    """Smallest p-value the test could reach with these margins.

    A case that passes (or fails) on every run of both sides can never be
    significant, whatever happens. Tarone (1990) showed such hypotheses can
    be left out of the multiple-comparison family, which keeps the correction
    from punishing big suites of stable evals.
    """
    if base_n == 0 or head_n == 0:
        return 1.0
    total = base_n + head_n
    if alternative == "less":
        extreme = min(base_n, total_pass)  # base takes every pass it can
    else:
        extreme = max(0, base_n - (total - total_pass))  # base takes as few as it can
    return fisher_one_sided(extreme, base_n, total_pass - extreme, head_n, alternative)


def holm(pvalues: Sequence[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values (same order as the input)."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [1.0] * m
    running = 0.0
    for rank, index in enumerate(order):
        value = min(1.0, (m - rank) * pvalues[index])
        running = max(running, value)
        adjusted[index] = running
    return adjusted


def wilson_interval(passed: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a pass rate."""
    if n == 0:
        return (0.0, 1.0)
    phat = passed / n
    denom = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    half = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def runs_needed(
    base_rate: float, head_rate: float, alpha: float, current: int, limit: int = 50
) -> int | None:
    """Smallest equal number of runs per side that would make the observed
    drop significant, assuming the observed rates hold. ``None`` if it would
    take more than ``limit`` runs (the drop is probably too small to matter).
    """
    if head_rate >= base_rate:
        return None
    for n in range(max(current + 1, 2), limit + 1):
        p = fisher_one_sided(round(base_rate * n), n, round(head_rate * n), n)
        if p < alpha:
            return n
    return None
