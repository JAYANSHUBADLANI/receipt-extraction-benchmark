import numpy as np
import pytest

from receipts.metrics import bootstrap_ci, bootstrap_diff_ci, exact, fuzzy, fuzzy_score, mcnemar


def test_exact():
    assert exact("31.00", "31.00")
    assert not exact("31.00", "31.0")


def test_fuzzy_score_by_hand():
    # Indel similarity: "ABCD" vs "ABCE" share 3 chars, lengths 4+4 -> 2*3/8 = 0.75
    assert fuzzy_score("ABCD", "ABCE") == pytest.approx(75.0)
    assert fuzzy_score("", "") == 100.0
    assert fuzzy_score("ABC", "") == 0.0
    # one char dropped from a 20-char string: 2*19/39 = 97.4 -> counts at threshold 90
    gold = "ABCDEFGHIJKLMNOPQRST"
    assert fuzzy(gold[:-1], gold)
    assert not fuzzy("ABCD", "ABCE")


def test_bootstrap_ci_contains_mean_and_is_degenerate_for_constant():
    m, lo, hi = bootstrap_ci(np.ones(50))
    assert (m, lo, hi) == (1.0, 1.0, 1.0)
    v = np.array([1] * 30 + [0] * 70)
    m, lo, hi = bootstrap_ci(v, seed=1)
    assert m == pytest.approx(0.30)
    assert lo < 0.30 < hi
    # normal-approximation half-width is 1.96*sqrt(.3*.7/100) = 0.0898
    assert (hi - lo) / 2 == pytest.approx(0.0898, abs=0.015)


def test_bootstrap_diff_ci():
    a = np.array([1, 1, 1, 0] * 25)
    b = np.array([1, 0, 0, 0] * 25)
    d, lo, hi = bootstrap_diff_ci(a, b)
    assert d == pytest.approx(0.5)
    assert lo > 0


def test_mcnemar_by_hand():
    # 8 receipts only A gets right, 2 only B: exact two-sided binomial p = 0.109375
    a = np.array([1] * 8 + [0] * 2 + [1] * 5 + [0] * 5)
    b = np.array([0] * 8 + [1] * 2 + [1] * 5 + [0] * 5)
    r = mcnemar(a, b)
    assert r["only_a"] == 8 and r["only_b"] == 2
    assert r["p_value"] == pytest.approx(0.109375)
    assert mcnemar(a, a)["p_value"] == 1.0
