import math

import pytest

from evalflake.stats import fisher_min_pvalue, fisher_one_sided, holm, runs_needed, wilson_interval


def test_fisher_matches_known_values():
    # 5/5 vs 0/5: exactly 1 / C(10, 5)
    assert math.isclose(fisher_one_sided(5, 5, 0, 5), 1 / 252)
    assert math.isclose(fisher_one_sided(3, 3, 0, 3), 1 / 20)
    # Values checked against scipy.stats.fisher_exact(..., alternative="greater")
    assert math.isclose(fisher_one_sided(9, 10, 4, 10), 0.02864, rel_tol=1e-3)


def test_fisher_no_difference_is_not_significant():
    assert fisher_one_sided(4, 5, 4, 5) > 0.5
    assert fisher_one_sided(5, 5, 5, 5) == 1.0


def test_fisher_greater_detects_improvement():
    assert fisher_one_sided(0, 5, 5, 5, "greater") < 0.01
    assert fisher_one_sided(0, 5, 5, 5, "less") == pytest.approx(1.0)


def test_fisher_empty_side():
    assert fisher_one_sided(0, 0, 3, 5) == 1.0


def test_fisher_bad_alternative():
    with pytest.raises(ValueError):
        fisher_one_sided(1, 2, 1, 2, "two-sided")


def test_holm():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert holm([]) == []
    assert holm([0.9, 0.9]) == [1.0, 1.0]


def test_wilson():
    low, high = wilson_interval(8, 10)
    assert low == pytest.approx(0.490, abs=1e-3)
    assert high == pytest.approx(0.943, abs=1e-3)
    assert wilson_interval(0, 0) == (0.0, 1.0)


def test_runs_needed():
    assert runs_needed(1.0, 0.6, 0.05, current=5) == 9
    assert runs_needed(1.0, 1.0, 0.05, current=5) is None
    assert runs_needed(0.5, 0.48, 0.05, current=5, limit=20) is None


def test_fisher_min_pvalue():
    # Every run passed on both sides: nothing could ever be significant.
    assert fisher_min_pvalue(5, 5, 10) == pytest.approx(1.0)
    assert fisher_min_pvalue(5, 5, 0) == pytest.approx(1.0)
    # Five passes in ten runs: the best case is 5/5 vs 0/5.
    assert fisher_min_pvalue(5, 5, 5) == pytest.approx(1 / 252)
    assert fisher_min_pvalue(5, 5, 5, "greater") == pytest.approx(1 / 252)
    assert fisher_min_pvalue(0, 5, 3) == 1.0
