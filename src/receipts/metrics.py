"""Scoring functions: exact and fuzzy field matches, bootstrap intervals, McNemar.

Fuzzy match: rapidfuzz `ratio` (normalised Indel similarity, 0..100) between the
normalised prediction and the normalised gold value. A field counts as a fuzzy hit when
the ratio is at least FUZZY_THRESHOLD. The threshold was fixed at 90 before any test
receipt was scored. Fuzzy scoring is reported only for company and address.
"""

from __future__ import annotations

import numpy as np
from rapidfuzz.fuzz import ratio
from scipy.stats import binomtest

FUZZY_THRESHOLD = 90.0
FUZZY_FIELDS = ("company", "address")


def exact(pred: str, gold: str) -> bool:
    return pred == gold


def fuzzy_score(pred: str, gold: str) -> float:
    if not pred and not gold:
        return 100.0
    return float(ratio(pred, gold))


def fuzzy(pred: str, gold: str, threshold: float = FUZZY_THRESHOLD) -> bool:
    return fuzzy_score(pred, gold) >= threshold


def bootstrap_ci(
    values: np.ndarray, n_boot: int = 2000, alpha: float = 0.05, seed: int = 0
) -> tuple[float, float, float]:
    """Mean of a 0/1 (or real) vector with a percentile bootstrap interval over receipts."""
    v = np.asarray(values, dtype=float)
    if v.size == 0:
        return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, v.size, size=(n_boot, v.size))
    means = v[idx].mean(axis=1)
    lo, hi = np.quantile(means, [alpha / 2, 1 - alpha / 2])
    return float(v.mean()), float(lo), float(hi)


def bootstrap_diff_ci(
    a: np.ndarray, b: np.ndarray, n_boot: int = 2000, alpha: float = 0.05, seed: int = 0
) -> tuple[float, float, float]:
    """Paired bootstrap interval for mean(a) - mean(b), resampling receipts."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    assert a.shape == b.shape
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, a.size, size=(n_boot, a.size))
    diffs = a[idx].mean(axis=1) - b[idx].mean(axis=1)
    lo, hi = np.quantile(diffs, [alpha / 2, 1 - alpha / 2])
    return float(a.mean() - b.mean()), float(lo), float(hi)


def mcnemar(a: np.ndarray, b: np.ndarray) -> dict:
    """Exact McNemar test on paired 0/1 outcomes. Returns discordant counts and p-value."""
    a = np.asarray(a, dtype=bool)
    b = np.asarray(b, dtype=bool)
    only_a = int(np.sum(a & ~b))
    only_b = int(np.sum(~a & b))
    n = only_a + only_b
    p = 1.0 if n == 0 else float(binomtest(only_a, n, 0.5).pvalue)
    return {"only_a": only_a, "only_b": only_b, "p_value": p}
