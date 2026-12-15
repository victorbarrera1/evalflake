import pytest

from evalflake.compare import Verdict, compare, parse_fail_on
from evalflake.model import CaseStats, Outcome, ResultSet


def side(spec, runs=5):
    """spec: {case: (passed, failed, errors)}"""
    result = ResultSet(runs=runs)
    for case, (p, f, e) in spec.items():
        for outcome, n in ((Outcome.PASS, p), (Outcome.FAIL, f), (Outcome.ERROR, e)):
            for _ in range(n):
                result.record(case, outcome)
    return result


def verdicts(cmp):
    return {c.case_id: c.verdict for c in cmp.cases}


def test_classifies_each_kind_of_case():
    base = side(
        {
            "stable": (5, 0, 0),
            "regressed": (5, 0, 0),
            "flaky": (3, 2, 0),
            "old_bug": (0, 5, 0),
            "blip": (5, 0, 0),
            "broken": (5, 0, 0),
            "fixed": (0, 5, 0),
            "gone": (5, 0, 0),
        }
    )
    head = side(
        {
            "stable": (5, 0, 0),
            "regressed": (0, 5, 0),
            "flaky": (2, 3, 0),
            "old_bug": (0, 5, 0),
            "blip": (4, 1, 0),
            "broken": (0, 0, 5),
            "fixed": (5, 0, 0),
            "brand_new": (1, 0, 0),
        }
    )
    got = verdicts(compare(base, head))
    assert got == {
        "stable": Verdict.STABLE,
        "regressed": Verdict.REGRESSION,
        "flaky": Verdict.FLAKY,
        "old_bug": Verdict.STILL_FAILING,
        "blip": Verdict.INCONCLUSIVE,
        "broken": Verdict.ERROR,
        "fixed": Verdict.IMPROVED,
        "gone": Verdict.REMOVED,
        "brand_new": Verdict.NEW,
    }


def test_errors_do_not_count_as_failures():
    base = side({"lookup": (5, 0, 0)})
    head = side({"lookup": (4, 0, 2)})
    case = compare(base, head).cases[0]
    assert case.verdict is Verdict.STABLE
    assert case.head.label() == "4/4 (+2 err)"


def test_single_run_drop_is_inconclusive_and_suggests_more_runs():
    cmp = compare(side({"a": (1, 0, 0)}, runs=1), side({"a": (0, 1, 0)}, runs=1))
    case = cmp.cases[0]
    assert case.verdict is Verdict.INCONCLUSIVE
    assert case.suggest_runs is not None and case.suggest_runs > 1


def test_single_small_drop_is_not_enough():
    # 3/3 -> 0/3 alone is p = 0.05: not below alpha.
    one = compare(side({"a": (3, 0, 0)}), side({"a": (0, 3, 0)}))
    assert one.cases[0].verdict is Verdict.INCONCLUSIVE


def test_stable_cases_do_not_dilute_the_correction():
    # 5/5 -> 0/5 stays significant next to 100 evals that never change.
    base = {f"c{i}": (5, 0, 0) for i in range(100)}
    head = dict(base)
    base["x"], head["x"] = (5, 0, 0), (0, 5, 0)
    got = compare(side(base), side(head))
    assert got.counts[Verdict.REGRESSION] == 1
    assert got.by_verdict(Verdict.REGRESSION)[0].p_value == pytest.approx(1 / 252)


def test_noisy_cases_raise_the_bar():
    # Twelve evals that flip between runs can all produce false alarms, so
    # Holm multiplies the p of 5/5 -> 0/5 by 13 and it no longer clears 0.05.
    base = {f"n{i}": (3, 2, 0) for i in range(12)}
    head = dict(base)
    base["x"], head["x"] = (5, 0, 0), (0, 5, 0)
    got = compare(side(base), side(head))
    x = next(c for c in got.cases if c.case_id == "x")
    assert x.verdict is Verdict.INCONCLUSIVE
    assert x.suggest_runs is not None


def test_regressions_sort_first_and_gate():
    cmp = compare(side({"a": (5, 0, 0), "z": (5, 0, 0)}), side({"a": (5, 0, 0), "z": (0, 5, 0)}))
    assert cmp.cases[0].case_id == "z"
    assert cmp.should_fail([Verdict.REGRESSION])
    assert not cmp.should_fail([Verdict.ERROR])


def test_naive_failures_counts_every_case_with_a_failure_or_error():
    base = side({"old": (0, 5, 0), "flaky": (3, 2, 0), "ok": (5, 0, 0)})
    head = side({"old": (0, 5, 0), "flaky": (4, 1, 0), "ok": (5, 0, 0)})
    cmp = compare(base, head)
    assert cmp.naive_failures == 2
    assert not cmp.should_fail([Verdict.REGRESSION])


def test_bad_alpha():
    with pytest.raises(ValueError):
        compare(ResultSet(), ResultSet(), alpha=1.5)


def test_parse_fail_on():
    assert parse_fail_on("regression, error") == [Verdict.REGRESSION, Verdict.ERROR]
    assert parse_fail_on("") == []
    with pytest.raises(ValueError):
        parse_fail_on("regresion")


def test_case_stats_label_without_runs():
    assert CaseStats(errors=2).label() == "- (+2 err)"
    assert CaseStats().pass_rate is None
