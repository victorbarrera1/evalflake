"""Compare a base run set with a head run set, case by case."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .model import CaseStats, ResultSet
from .stats import fisher_min_pvalue, fisher_one_sided, holm, runs_needed


class Verdict(str, Enum):
    REGRESSION = "regression"  # significant drop: block the PR
    INCONCLUSIVE = "inconclusive"  # dropped, but too few runs to tell
    ERROR = "error"  # could not run on head (timeouts, 401s...)
    IMPROVED = "improved"  # significant gain
    FLAKY = "flaky"  # noisy on either side, no significant change
    STILL_FAILING = "still-failing"  # already failing on base: not this PR's fault
    STABLE = "stable"  # passes every run on both sides
    NEW = "new"  # only on head
    REMOVED = "removed"  # only on base


# Order used when printing: what needs attention comes first.
VERDICT_ORDER = [
    Verdict.REGRESSION,
    Verdict.ERROR,
    Verdict.INCONCLUSIVE,
    Verdict.NEW,
    Verdict.IMPROVED,
    Verdict.FLAKY,
    Verdict.STILL_FAILING,
    Verdict.REMOVED,
    Verdict.STABLE,
]


@dataclass
class CaseResult:
    case_id: str
    verdict: Verdict
    base: CaseStats | None
    head: CaseStats | None
    p_value: float | None = None  # Holm-adjusted p of the drop
    suggest_runs: int | None = None


@dataclass
class Comparison:
    cases: list[CaseResult]
    alpha: float
    base_runs: int
    head_runs: int
    counts: dict[Verdict, int] = field(default_factory=dict)

    def by_verdict(self, verdict: Verdict) -> list[CaseResult]:
        return [case for case in self.cases if case.verdict is verdict]

    @property
    def naive_failures(self) -> int:
        """Cases a strict "any failure blocks the PR" gate would flag."""
        return sum(
            1 for case in self.cases if case.head is not None and (case.head.failed or case.head.errors)
        )

    def should_fail(self, fail_on: list[Verdict]) -> bool:
        return any(self.counts.get(verdict, 0) for verdict in fail_on)


def _rate(stats: CaseStats) -> float:
    rate = stats.pass_rate
    return 0.0 if rate is None else rate


def _holm_tarone(
    tested: list[CaseResult], raw: list[float], alpha: float, alternative: str
) -> tuple[list[float], int]:
    """Holm correction over the cases that could reach significance at all.

    Cases whose best possible p-value is above ``alpha`` (for example, ones
    that passed every run on both sides) cannot be rejected, so they are left
    out of the family and get an adjusted p of 1. Fisher's test is conditional
    on the table margins, and the family depends on the margins only, so the
    family-wise error rate stays controlled.
    """
    family = []
    for index, case in enumerate(tested):
        b, h = case.base, case.head
        assert b is not None and h is not None
        p_min = fisher_min_pvalue(b.valid, h.valid, b.passed + h.passed, alternative)
        if p_min <= alpha:
            family.append(index)
    adjusted = [1.0] * len(tested)
    for index, value in zip(family, holm([raw[i] for i in family]), strict=True):
        adjusted[index] = value
    return adjusted, len(family)


def compare(base: ResultSet, head: ResultSet, alpha: float = 0.05) -> Comparison:
    """Classify every case seen on either side."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    results: list[CaseResult] = []
    tested: list[CaseResult] = []
    raw_drop: list[float] = []
    raw_gain: list[float] = []

    for case_id in sorted(set(base.cases) | set(head.cases)):
        b = base.cases.get(case_id)
        h = head.cases.get(case_id)
        if b is None:
            results.append(CaseResult(case_id, Verdict.NEW, None, h))
            continue
        if h is None:
            results.append(CaseResult(case_id, Verdict.REMOVED, b, None))
            continue
        if h.valid == 0:
            verdict = Verdict.ERROR if h.errors else Verdict.STABLE
            results.append(CaseResult(case_id, verdict, b, h))
            continue
        if b.valid == 0:  # nothing to compare against
            results.append(CaseResult(case_id, Verdict.NEW, b, h))
            continue
        case = CaseResult(case_id, Verdict.STABLE, b, h)
        results.append(case)
        tested.append(case)
        raw_drop.append(fisher_one_sided(b.passed, b.valid, h.passed, h.valid, "less"))
        raw_gain.append(fisher_one_sided(b.passed, b.valid, h.passed, h.valid, "greater"))

    adj_drop, drop_family = _holm_tarone(tested, raw_drop, alpha, "less")
    adj_gain, _ = _holm_tarone(tested, raw_gain, alpha, "greater")
    for case, p_drop, p_gain in zip(tested, adj_drop, adj_gain, strict=True):
        b, h = case.base, case.head
        assert b is not None and h is not None
        base_rate, head_rate = _rate(b), _rate(h)
        case.p_value = p_drop
        if head_rate < base_rate and p_drop < alpha:
            case.verdict = Verdict.REGRESSION
        elif head_rate > base_rate and p_gain < alpha:
            case.verdict = Verdict.IMPROVED
            case.p_value = p_gain
        elif base_rate == 0.0 and head_rate == 0.0:
            case.verdict = Verdict.STILL_FAILING
        elif head_rate < base_rate and (base_rate == 1.0 or base_rate - head_rate >= 0.25):
            # A clear drop that the runs so far cannot confirm: suspicious until proven noise.
            case.verdict = Verdict.INCONCLUSIVE
            per_case_alpha = alpha / max(1, drop_family)
            case.suggest_runs = runs_needed(base_rate, head_rate, per_case_alpha, max(b.valid, h.valid))
        elif head_rate == 1.0 and base_rate == 1.0:
            case.verdict = Verdict.STABLE
        else:
            case.verdict = Verdict.FLAKY

    counts: dict[Verdict, int] = {}
    for case in results:
        counts[case.verdict] = counts.get(case.verdict, 0) + 1
    order = {verdict: i for i, verdict in enumerate(VERDICT_ORDER)}
    results.sort(key=lambda c: (order[c.verdict], c.case_id))
    return Comparison(results, alpha, base.runs, head.runs, counts)


def parse_fail_on(text: str) -> list[Verdict]:
    """Parse ``"regression,error"`` into verdicts."""
    verdicts = []
    for part in text.split(","):
        part = part.strip().lower()
        if not part:
            continue
        try:
            verdicts.append(Verdict(part))
        except ValueError:
            valid = ", ".join(v.value for v in Verdict)
            raise ValueError(f"unknown verdict {part!r} (choose from: {valid})") from None
    return verdicts
