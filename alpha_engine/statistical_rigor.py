"""
Statistical Rigor — Bootstrap CIs, Multiple-Testing Correction, PSR
====================================================================

The hedge-fund-grade statistical layer for `findtorontoevents.ca/audit`.
Adds the three things the audit page is missing per the plan TL;DR:

    1. **Bootstrap confidence intervals** for any per-trade metric
       (Profit Factor, Win Rate, Sharpe, Sortino, MAR, ...). Uses
       paired-bootstrap resampling so CIs respect trade-count noise.

    2. **Benjamini-Hochberg FDR correction** (López de Prado deflation
       move) — when N source-systems are tested at α=0.05, ~5%
       false-discovery rate is *guaranteed* without correction. BH
       gives the largest k such that p_(k) ≤ k/N · α and rejects only
       those.

    3. **Probabilistic Sharpe Ratio (PSR, Bailey & López de Prado 2012)**
       — the probability that the *true* Sharpe exceeds a benchmark
       given finite-sample skew/kurtosis. Companion to the existing
       `deflated_sharpe.py` (DSR is PSR with multiple-testing baked
       in via the Sharpe-Ratio Index Factor).

Design notes
------------
* Pure-Python fallbacks for every scipy dependency; the audit pipeline
  must run on minimal CI containers.
* Every public function is **stateless and side-effect free** so it can
  be called from `audit_trail/dashboard_generator.py` mid-render
  without leaking I/O.
* All functions accept either a `list[float]` of per-trade returns or
  a `numpy.ndarray`. They never mutate the input.
* No randomness without an explicit `seed=` parameter so dashboard
  numbers are reproducible.

References
----------
* Efron & Tibshirani (1993) "An Introduction to the Bootstrap".
* Benjamini & Hochberg (1995) "Controlling the False Discovery Rate".
* Bailey, D.H. & López de Prado, M. (2012) "The Sharpe Ratio Efficient
  Frontier", Journal of Risk 15(2).
* López de Prado, M. (2018) "Advances in Financial Machine Learning",
  ch. 7 (CPCV) and ch. 14 (deflated metrics).

Wiring plan
-----------
This module is an **opt-in sidecar** today. Target production caller
is `audit_trail/dashboard_generator.py` (Week 2 of the plan): wrap
each per-class PF/WR/Sharpe with `bootstrap_ci(...)` and surface the
[5th, 95th] band on the audit page.
"""

from __future__ import annotations

import math
import random
from typing import Callable, Iterable, Sequence, Tuple

try:
    import numpy as _np
    _HAS_NUMPY = True
except ImportError:  # pragma: no cover - numpy is in requirements but be defensive
    _np = None
    _HAS_NUMPY = False

try:
    from scipy.stats import norm as _scipy_norm  # type: ignore

    def _norm_cdf(x: float) -> float:
        return float(_scipy_norm.cdf(x))

except ImportError:  # pragma: no cover - scipy fallback path
    def _norm_cdf(x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ---------------------------------------------------------------------------
# Per-trade metric primitives
# ---------------------------------------------------------------------------
def profit_factor(returns: Sequence[float]) -> float:
    """Sum of wins divided by abs(sum of losses).

    Returns ``float('inf')`` if there are wins but no losses (the
    convention used elsewhere in the audit). Returns ``0.0`` if the
    series is empty or has no wins.
    """
    if not returns:
        return 0.0
    wins = sum(r for r in returns if r > 0)
    losses = sum(r for r in returns if r < 0)
    if losses == 0:
        return float("inf") if wins > 0 else 0.0
    return wins / abs(losses)


def win_rate(returns: Sequence[float]) -> float:
    """Fraction of strictly-positive returns."""
    if not returns:
        return 0.0
    n_win = sum(1 for r in returns if r > 0)
    return n_win / len(returns)


def sharpe(returns: Sequence[float], periods_per_year: float = 252.0) -> float:
    """Per-trade Sharpe annualised by sqrt(periods_per_year).

    Treats the input as a series of *per-trade* returns. Use
    ``periods_per_year=252`` for daily, ``365`` for crypto-daily, or
    the average trades-per-year for trade-stream Sharpe.
    """
    if len(returns) < 2:
        return 0.0
    mean = sum(returns) / len(returns)
    var = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
    if var <= 0:
        return 0.0
    sd = math.sqrt(var)
    return (mean / sd) * math.sqrt(periods_per_year)


# ---------------------------------------------------------------------------
# Bootstrap confidence intervals
# ---------------------------------------------------------------------------
def bootstrap_ci(
    returns: Sequence[float],
    metric: Callable[[Sequence[float]], float] = profit_factor,
    n_resamples: int = 1000,
    alpha: float = 0.05,
    seed: int = 42,
) -> Tuple[float, float, float]:
    """Paired bootstrap confidence interval for any per-trade metric.

    Args:
        returns: per-trade return series (e.g. ``pnl_pct`` from closed picks).
        metric: callable returning a scalar from a return series.
            Default is :func:`profit_factor`. Pass :func:`win_rate`,
            :func:`sharpe`, or any custom callable.
        n_resamples: bootstrap replicates. 1000 is the plan default
            (Efron & Tibshirani recommend 1000-2000 for percentile CIs).
        alpha: total tail probability. ``0.05`` returns the
            [2.5th, 97.5th] band; ``0.10`` returns [5th, 95th]
            (the plan default for the audit page).
        seed: RNG seed for reproducibility — same input + same seed
            always yields the same band.

    Returns:
        (point_estimate, lower, upper) — the metric on the original
        sample, plus the lower/upper percentile bounds.

    Notes:
        * Empty / singleton inputs return ``(metric(returns), nan, nan)``
          rather than raising — dashboards must never crash on a thin
          source-system.
        * Infinite point estimates (e.g. PF with zero losses) are
          preserved; their CIs may also be infinite.
    """
    point = metric(returns)
    n = len(returns)
    if n < 2:
        return (point, float("nan"), float("nan"))

    rng = random.Random(seed)
    if _HAS_NUMPY:
        arr = _np.asarray(returns, dtype=float)
        nprng = _np.random.default_rng(seed)
        idx = nprng.integers(0, n, size=(n_resamples, n))
        replicates = [metric(arr[i].tolist()) for i in idx]
    else:  # pragma: no cover - exercised in numpy-less environments
        replicates = []
        for _ in range(n_resamples):
            sample = [returns[rng.randrange(n)] for _ in range(n)]
            replicates.append(metric(sample))

    finite = [r for r in replicates if math.isfinite(r)]
    if not finite:
        return (point, float("nan"), float("nan"))
    finite.sort()
    lo_idx = int(math.floor((alpha / 2.0) * len(finite)))
    hi_idx = int(math.ceil((1.0 - alpha / 2.0) * len(finite))) - 1
    lo_idx = max(0, min(lo_idx, len(finite) - 1))
    hi_idx = max(0, min(hi_idx, len(finite) - 1))
    return (point, finite[lo_idx], finite[hi_idx])


# ---------------------------------------------------------------------------
# Benjamini-Hochberg FDR correction
# ---------------------------------------------------------------------------
def benjamini_hochberg(
    p_values: Sequence[float],
    fdr: float = 0.05,
) -> list[bool]:
    """Benjamini-Hochberg FDR step-up procedure.

    Args:
        p_values: per-test p-values (e.g. one per source-system from
            a one-sided t-test of mean PnL > 0).
        fdr: desired false-discovery rate (default 5%).

    Returns:
        A list of ``bool`` aligned to ``p_values`` — ``True`` for
        tests that survive the BH cutoff.

    Algorithm:
        1. Sort p-values ascending.
        2. Find the largest k such that p_(k) ≤ (k / N) · fdr.
        3. Reject the null for all tests with p ≤ p_(k).
    """
    n = len(p_values)
    if n == 0:
        return []
    indexed = sorted(enumerate(p_values), key=lambda t: t[1])
    # Find largest k satisfying the BH inequality
    k_star = -1
    for k, (_, p) in enumerate(indexed, start=1):
        if p <= (k / n) * fdr:
            k_star = k
    if k_star < 0:
        return [False] * n
    cutoff = indexed[k_star - 1][1]
    return [p <= cutoff for p in p_values]


# ---------------------------------------------------------------------------
# Probabilistic Sharpe Ratio (PSR)
# ---------------------------------------------------------------------------
def _moments(returns: Sequence[float]) -> tuple[float, float, float, float]:
    """Return (mean, std, skew, excess_kurtosis) using sample formulas."""
    n = len(returns)
    mean = sum(returns) / n
    centered = [r - mean for r in returns]
    m2 = sum(c * c for c in centered) / n
    if m2 <= 0:
        return (mean, 0.0, 0.0, 0.0)
    sd = math.sqrt(m2)
    m3 = sum(c ** 3 for c in centered) / n
    m4 = sum(c ** 4 for c in centered) / n
    skew = m3 / (sd ** 3)
    excess_kurt = m4 / (m2 ** 2) - 3.0
    # Use sample std (n-1) for downstream Sharpe consistency
    sd_sample = math.sqrt(sum(c * c for c in centered) / (n - 1)) if n > 1 else 0.0
    return (mean, sd_sample, skew, excess_kurt)


def probabilistic_sharpe_ratio(
    returns: Sequence[float],
    sharpe_benchmark: float = 0.0,
    periods_per_year: float = 252.0,
) -> float:
    """Probabilistic Sharpe Ratio (Bailey & López de Prado 2012).

    PSR = Pr( true_SR > sharpe_benchmark | observed_SR )
        = Φ( (SR_obs - SR_*) · sqrt(n - 1) /
             sqrt(1 - skew·SR_obs + ((kurt - 1)/4)·SR_obs²) )

    where SR_obs and SR_* are *non-annualised* per-trade Sharpe values.

    Args:
        returns: per-trade returns.
        sharpe_benchmark: annualised benchmark Sharpe (default 0).
        periods_per_year: annualisation factor (default 252 for daily).

    Returns:
        Probability in [0, 1] that the true Sharpe exceeds the
        benchmark. Returns 0.5 if the input is too thin to estimate.
    """
    n = len(returns)
    if n < 4:
        return 0.5
    mean, sd, skew, excess_kurt = _moments(returns)
    if sd <= 0:
        return 0.5
    sr_obs = mean / sd  # per-trade
    sr_bench = sharpe_benchmark / math.sqrt(periods_per_year)
    denom = 1.0 - skew * sr_obs + ((excess_kurt) / 4.0) * (sr_obs ** 2)
    if denom <= 0:
        return 0.5
    z = (sr_obs - sr_bench) * math.sqrt(n - 1) / math.sqrt(denom)
    return _norm_cdf(z)


# ---------------------------------------------------------------------------
# Convenience: full per-class statistical block for the audit page
# ---------------------------------------------------------------------------
def audit_metrics_block(
    returns: Sequence[float],
    *,
    n_resamples: int = 1000,
    alpha: float = 0.10,
    seed: int = 42,
    periods_per_year: float = 252.0,
) -> dict:
    """One-call helper that produces the dashboard-ready metric block.

    Returns a dict shaped for direct JSON serialisation into
    ``dashboard_payload.json``::

        {
          "n": 381,
          "profit_factor": {"point": 1.385, "lo": 1.05, "hi": 1.71},
          "win_rate":      {"point": 0.523, "lo": 0.48, "hi": 0.57},
          "sharpe":        {"point": 0.85,  "lo": 0.41, "hi": 1.27},
          "psr_vs_zero":   0.962
        }
    """
    pf_point, pf_lo, pf_hi = bootstrap_ci(
        returns, profit_factor, n_resamples=n_resamples, alpha=alpha, seed=seed
    )
    wr_point, wr_lo, wr_hi = bootstrap_ci(
        returns, win_rate, n_resamples=n_resamples, alpha=alpha, seed=seed + 1
    )
    sh_point, sh_lo, sh_hi = bootstrap_ci(
        returns,
        lambda r: sharpe(r, periods_per_year=periods_per_year),
        n_resamples=n_resamples,
        alpha=alpha,
        seed=seed + 2,
    )
    return {
        "n": len(returns),
        "profit_factor": {"point": pf_point, "lo": pf_lo, "hi": pf_hi},
        "win_rate":      {"point": wr_point, "lo": wr_lo, "hi": wr_hi},
        "sharpe":        {"point": sh_point, "lo": sh_lo, "hi": sh_hi},
        "psr_vs_zero":   probabilistic_sharpe_ratio(
            returns, sharpe_benchmark=0.0, periods_per_year=periods_per_year
        ),
    }


__all__ = [
    "audit_metrics_block",
    "benjamini_hochberg",
    "bootstrap_ci",
    "probabilistic_sharpe_ratio",
    "profit_factor",
    "sharpe",
    "win_rate",
]
