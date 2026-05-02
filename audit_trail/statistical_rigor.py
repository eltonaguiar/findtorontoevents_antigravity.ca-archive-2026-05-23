"""
Statistical Rigor Framework — Bootstrap CIs, Significance Testing, Walk-Forward.

Addresses HEDGE_FUND_LEVEL_ROOT_CAUSE_ANALYSIS.md Deficiency #3:
Picks with n=3 trades treated same as n=300. No confidence intervals,
no significance testing, no multiple-testing correction.

Industry standard:
- Minimum 30 trades for any statistical claim (CLT threshold)
- 95% confidence intervals on all reported metrics
- Block bootstrap (not iid) for PF/Sharpe CIs
- Walk-forward optimization with out-of-sample validation
- Multiple testing correction (Bonferroni, Holm, or FDR)

Usage:
    from audit_trail.statistical_rigor import (
        bootstrap_confidence_interval,
        is_statistically_significant,
        walk_forward_split,
        multiple_testing_correction,
        minimum_sample_met,
    )
"""

from __future__ import annotations
import logging
import math
import random
from dataclasses import dataclass
from typing import Dict, Any, List, Tuple, Optional
from collections import defaultdict

logger = logging.getLogger(__name__)


# ── CONSTANTS ─────────────────────────────────────────────────────────
MIN_TRADES_FOR_CLAIM = 30        # Central Limit Theorem threshold
MIN_TRADES_FOR_SMART_PICK = 20   # Minimum trades for Smart Picks admission
BOOTSTRAP_N = 10000              # Number of bootstrap iterations
BOOTSTRAP_CONFIDENCE = 0.95      # 95% CI
WALK_FORWARD_TRAIN_RATIO = 0.70  # 70% train, 30% test
WALK_FORWARD_MIN_TRAIN = 50      # Minimum training samples
WALK_FORWARD_STEP_RATIO = 0.10   # Slide 10% forward per step


@dataclass
class BootstrapResult:
    """Result of a bootstrap confidence interval computation."""
    metric_name: str
    point_estimate: float
    ci_lower: float
    ci_upper: float
    confidence: float
    n_samples: int
    n_bootstrap: int
    is_significant: bool      # CI does not include zero (for PF) or 0.5 (for WR)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metric": self.metric_name,
            "estimate": round(self.point_estimate, 4),
            "ci_lower": round(self.ci_lower, 4),
            "ci_upper": round(self.ci_upper, 4),
            "confidence": self.confidence,
            "n_samples": self.n_samples,
            "n_bootstrap": self.n_bootstrap,
            "significant": self.is_significant,
        }


@dataclass
class WalkForwardResult:
    """Result of a walk-forward validation."""
    train_wr: float
    test_wr: float
    train_pf: float
    test_pf: float
    train_n: int
    test_n: int
    decay_ratio: float        # test_pf / train_pf (< 1.0 = overfitting)
    is_robust: bool           # decay_ratio > 0.5 and test_pf > 1.0
    folds: List[Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "train_wr": round(self.train_wr, 4),
            "test_wr": round(self.test_wr, 4),
            "train_pf": round(self.train_pf, 4),
            "test_pf": round(self.test_pf, 4),
            "train_n": self.train_n,
            "test_n": self.test_n,
            "decay_ratio": round(self.decay_ratio, 4),
            "is_robust": self.is_robust,
            "folds": self.folds,
        }


def _safe_pf(gross_win: float, gross_loss: float) -> float:
    """Compute profit factor, capped at 5.0 to avoid inf."""
    if gross_loss <= 0:
        return 5.0 if gross_win > 0 else 0.0
    return min(5.0, gross_win / gross_loss)


def _compute_wr(pnls: List[float]) -> float:
    """Compute win rate from a list of PnL values."""
    if not pnls:
        return 0.0
    wins = sum(1 for p in pnls if p > 0)
    return wins / len(pnls)


def _compute_pf(pnls: List[float]) -> float:
    """Compute profit factor from a list of PnL values."""
    gross_win = sum(p for p in pnls if p > 0)
    gross_loss = sum(abs(p) for p in pnls if p < 0)
    return _safe_pf(gross_win, gross_loss)


def _extract_pnls(picks: List[Dict[str, Any]]) -> List[float]:
    """Extract PnL values from pick dicts."""
    pnls = []
    for p in picks:
        if not isinstance(p, dict):
            continue
        for k in ("pnl_pct", "net_pnl_pct", "realized_pnl_pct"):
            v = p.get(k)
            if v is not None:
                try:
                    pnls.append(float(v))
                    break
                except (TypeError, ValueError):
                    continue
    return pnls


# ── BOOTSTRAP CONFIDENCE INTERVALS ───────────────────────────────────

def bootstrap_ci(
    values: List[float],
    stat_fn=None,
    n_bootstrap: int = BOOTSTRAP_N,
    confidence: float = BOOTSTRAP_CONFIDENCE,
    block_size: int = 1,
) -> Tuple[float, float, float]:
    """Compute bootstrap confidence interval for a statistic.

    Args:
        values: List of numeric values
        stat_fn: Statistic function (default: mean)
        n_bootstrap: Number of bootstrap iterations
        confidence: Confidence level (e.g., 0.95)
        block_size: Block size for block bootstrap (>1 for correlated data)

    Returns:
        (point_estimate, ci_lower, ci_upper)
    """
    if not values:
        return 0.0, 0.0, 0.0

    if stat_fn is None:
        stat_fn = lambda x: sum(x) / len(x) if x else 0.0

    n = len(values)
    point = stat_fn(values)

    # Generate bootstrap samples
    boot_stats = []
    for _ in range(n_bootstrap):
        if block_size > 1 and n > block_size:
            # Block bootstrap: sample blocks of consecutive observations
            sample = []
            while len(sample) < n:
                start = random.randint(0, n - block_size)
                sample.extend(values[start:start + block_size])
            sample = sample[:n]
        else:
            # IID bootstrap
            sample = [values[random.randint(0, n - 1)] for _ in range(n)]
        boot_stats.append(stat_fn(sample))

    boot_stats.sort()
    alpha = 1.0 - confidence
    lower_idx = int(n_bootstrap * alpha / 2)
    upper_idx = int(n_bootstrap * (1 - alpha / 2))
    lower_idx = max(0, min(lower_idx, n_bootstrap - 1))
    upper_idx = max(0, min(upper_idx, n_bootstrap - 1))

    return point, boot_stats[lower_idx], boot_stats[upper_idx]


def bootstrap_profit_factor_ci(
    pnls: List[float],
    n_bootstrap: int = BOOTSTRAP_N,
    confidence: float = BOOTSTRAP_CONFIDENCE,
    block_size: int = 5,
) -> BootstrapResult:
    """Bootstrap CI for profit factor.

    Uses block bootstrap (block_size=5) because trades from the same
    strategy are NOT independent — they share signal logic.

    Returns:
        BootstrapResult with PF CI and significance flag
    """
    if len(pnls) < 5:
        return BootstrapResult(
            metric_name="profit_factor",
            point_estimate=0.0, ci_lower=0.0, ci_upper=0.0,
            confidence=confidence, n_samples=len(pnls),
            n_bootstrap=n_bootstrap, is_significant=False,
        )

    point, lower, upper = bootstrap_ci(
        pnls, stat_fn=_compute_pf, n_bootstrap=n_bootstrap,
        confidence=confidence, block_size=block_size,
    )

    # Significant if CI lower bound > 1.0 (profitable) or upper bound < 1.0 (consistently losing)
    is_sig = lower > 1.0 or upper < 1.0

    return BootstrapResult(
        metric_name="profit_factor",
        point_estimate=point, ci_lower=lower, ci_upper=upper,
        confidence=confidence, n_samples=len(pnls),
        n_bootstrap=n_bootstrap, is_significant=is_sig,
    )


def bootstrap_win_rate_ci(
    pnls: List[float],
    n_bootstrap: int = BOOTSTRAP_N,
    confidence: float = BOOTSTRAP_CONFIDENCE,
) -> BootstrapResult:
    """Bootstrap CI for win rate.

    Uses Wilson score interval for small samples, bootstrap for larger.
    """
    n = len(pnls)
    if n < 3:
        return BootstrapResult(
            metric_name="win_rate",
            point_estimate=0.0, ci_lower=0.0, ci_upper=0.0,
            confidence=confidence, n_samples=n,
            n_bootstrap=n_bootstrap, is_significant=False,
        )

    wins = sum(1 for p in pnls if p > 0)
    wr = wins / n

    # Wilson score interval (better for small n)
    z = 1.96  # 95%
    denom = 1 + z**2 / n
    center = (wr + z**2 / (2 * n)) / denom
    spread = z * math.sqrt((wr * (1 - wr) + z**2 / (4 * n)) / n) / denom
    wilson_lower = max(0.0, center - spread)
    wilson_upper = min(1.0, center + spread)

    # Also bootstrap for consistency
    point, boot_lower, boot_upper = bootstrap_ci(
        pnls, stat_fn=_compute_wr, n_bootstrap=n_bootstrap,
        confidence=confidence, block_size=3,
    )

    # Use the more conservative (wider) CI
    final_lower = min(wilson_lower, boot_lower)
    final_upper = max(wilson_upper, boot_upper)

    # Significant if CI does not include 0.5 (random chance)
    is_sig = final_lower > 0.5 or final_upper < 0.5

    return BootstrapResult(
        metric_name="win_rate",
        point_estimate=wr, ci_lower=final_lower, ci_upper=final_upper,
        confidence=confidence, n_samples=n,
        n_bootstrap=n_bootstrap, is_significant=is_sig,
    )


def bootstrap_sharpe_ci(
    pnls: List[float],
    n_bootstrap: int = BOOTSTRAP_N,
    confidence: float = BOOTSTRAP_CONFIDENCE,
    risk_free_rate: float = 0.0,
    annualization_factor: float = 252.0,
) -> BootstrapResult:
    """Bootstrap CI for annualized Sharpe ratio."""
    n = len(pnls)
    if n < 10:
        return BootstrapResult(
            metric_name="sharpe_ratio",
            point_estimate=0.0, ci_lower=0.0, ci_upper=0.0,
            confidence=confidence, n_samples=n,
            n_bootstrap=n_bootstrap, is_significant=False,
        )

    def sharpe_fn(vals):
        mean_ret = sum(vals) / len(vals) - risk_free_rate
        var = sum((v - mean_ret) ** 2 for v in vals) / (len(vals) - 1)
        std = math.sqrt(var) if var > 0 else 0.0001
        daily_sharpe = mean_ret / std
        return daily_sharpe * math.sqrt(annualization_factor)

    point, lower, upper = bootstrap_ci(
        pnls, stat_fn=sharpe_fn, n_bootstrap=n_bootstrap,
        confidence=confidence, block_size=5,
    )

    is_sig = lower > 0 or upper < 0

    return BootstrapResult(
        metric_name="sharpe_ratio",
        point_estimate=point, ci_lower=lower, ci_upper=upper,
        confidence=confidence, n_samples=n,
        n_bootstrap=n_bootstrap, is_significant=is_sig,
    )


# ── MINIMUM SAMPLE CHECKS ────────────────────────────────────────────

def minimum_sample_met(n_trades: int, min_trades: int = MIN_TRADES_FOR_CLAIM) -> bool:
    """Check if we have enough trades for a statistical claim."""
    return n_trades >= min_trades


def is_statistically_significant(
    pnls: List[float],
    metric: str = "profit_factor",
    min_trades: int = MIN_TRADES_FOR_CLAIM,
) -> Tuple[bool, str]:
    """Check if a strategy's performance is statistically significant.

    Returns (is_significant, reason).
    """
    n = len(pnls)
    if n < min_trades:
        return False, f"insufficient_trades: n={n} < min={min_trades}"

    if metric == "profit_factor":
        result = bootstrap_profit_factor_ci(pnls)
    elif metric == "win_rate":
        result = bootstrap_win_rate_ci(pnls)
    elif metric == "sharpe":
        result = bootstrap_sharpe_ci(pnls)
    else:
        return False, f"unknown_metric: {metric}"

    if not result.is_significant:
        return False, f"ci_includes_null: {result.ci_lower:.2f}-{result.ci_upper:.2f}"

    return True, f"significant: {result.metric_name}={result.point_estimate:.2f} CI=[{result.ci_lower:.2f}, {result.ci_upper:.2f}]"


# ── WALK-FORWARD VALIDATION ──────────────────────────────────────────

def walk_forward_split(
    picks: List[Dict[str, Any]],
    n_folds: int = 5,
    train_ratio: float = WALK_FORWARD_TRAIN_RATIO,
    min_train: int = WALK_FORWARD_MIN_TRAIN,
) -> WalkForwardResult:
    """Walk-forward validation: train on [0, T], test on [T, T+δ].

    Returns WalkForwardResult with per-fold metrics and overall robustness.
    """
    # Sort by timestamp
    sorted_picks = sorted(
        [p for p in picks if isinstance(p, dict)],
        key=lambda p: str(p.get("timestamp") or p.get("entry_time") or p.get("closed_at") or ""),
    )

    pnls = _extract_pnls(sorted_picks)
    n = len(pnls)

    if n < min_train + 5:
        return WalkForwardResult(
            train_wr=0, test_wr=0, train_pf=0, test_pf=0,
            train_n=0, test_n=0, decay_ratio=0, is_robust=False,
            folds=[{"error": f"insufficient data: n={n} < min={min_train + 5}"}],
        )

    # Compute walk-forward folds
    step_size = max(1, int(n * WALK_FORWARD_STEP_RATIO))
    folds = []
    all_train_pf = []
    all_test_pf = []

    for fold_idx in range(n_folds):
        # Sliding window
        train_end = min_train + fold_idx * step_size
        test_start = train_end
        test_end = min(train_end + step_size, n)

        if train_end >= n or test_start >= n:
            break
        if test_end - test_start < 3:
            break

        train_pnls = pnls[:train_end]
        test_pnls = pnls[test_start:test_end]

        train_wr = _compute_wr(train_pnls)
        test_wr = _compute_wr(test_pnls)
        train_pf = _compute_pf(train_pnls)
        test_pf = _compute_pf(test_pnls)

        folds.append({
            "fold": fold_idx,
            "train_n": len(train_pnls),
            "test_n": len(test_pnls),
            "train_wr": round(train_wr, 4),
            "test_wr": round(test_wr, 4),
            "train_pf": round(train_pf, 4),
            "test_pf": round(test_pf, 4),
        })

        all_train_pf.append(train_pf)
        all_test_pf.append(test_pf)

    if not folds:
        return WalkForwardResult(
            train_wr=0, test_wr=0, train_pf=0, test_pf=0,
            train_n=0, test_n=0, decay_ratio=0, is_robust=False,
            folds=[{"error": "could not create any folds"}],
        )

    # Aggregate
    avg_train_pf = sum(all_train_pf) / len(all_train_pf)
    avg_test_pf = sum(all_test_pf) / len(all_test_pf)
    decay = avg_test_pf / max(0.01, avg_train_pf)

    # Overall metrics
    full_train_n = int(n * train_ratio)
    full_train_pnls = pnls[:full_train_n]
    full_test_pnls = pnls[full_train_n:]

    return WalkForwardResult(
        train_wr=_compute_wr(full_train_pnls),
        test_wr=_compute_wr(full_test_pnls),
        train_pf=_compute_pf(full_train_pnls),
        test_pf=_compute_pf(full_test_pnls),
        train_n=len(full_train_pnls),
        test_n=len(full_test_pnls),
        decay_ratio=decay,
        is_robust=(decay > 0.5 and avg_test_pf > 1.0),
        folds=folds,
    )


# ── MULTIPLE TESTING CORRECTION ──────────────────────────────────────

def multiple_testing_correction(
    p_values: List[float],
    method: str = "bonferroni",
) -> List[float]:
    """Apply multiple testing correction to a list of p-values.

    Methods:
    - bonferroni: p_adj = p * n_tests (most conservative)
    - holm: step-down procedure (less conservative)
    - fdr_bh: Benjamini-Hochberg FDR (least conservative, controls false discovery rate)
    """
    n = len(p_values)
    if n == 0:
        return []

    if method == "bonferroni":
        return [min(1.0, p * n) for p in p_values]

    elif method == "holm":
        indexed = sorted(enumerate(p_values), key=lambda x: x[1])
        adjusted = [0.0] * n
        for rank, (idx, p) in enumerate(indexed):
            adjusted[idx] = min(1.0, p * (n - rank))
        # Ensure monotonicity
        for i in range(n - 2, -1, -1):
            if adjusted[i] > adjusted[i + 1]:
                adjusted[i] = adjusted[i + 1]
        return adjusted

    elif method == "fdr_bh":
        indexed = sorted(enumerate(p_values), key=lambda x: x[1])
        adjusted = [0.0] * n
        prev = 1.0
        for rank in range(n - 1, -1, -1):
            idx, p = indexed[rank]
            val = min(1.0, p * n / (rank + 1))
            adjusted[idx] = min(prev, val)
            prev = adjusted[idx]
        return adjusted

    else:
        raise ValueError(f"Unknown method: {method}")


def strategy_significance_report(
    closed_picks: List[Dict[str, Any]],
    min_trades: int = MIN_TRADES_FOR_CLAIM,
) -> Dict[str, Dict[str, Any]]:
    """Generate a significance report for all strategies in closed picks.

    Returns:
        {strategy_name: {
            n_trades, wr, pf, pf_ci, wr_ci, sharpe_ci,
            is_significant, sufficient_sample, walks_forward_robust
        }}
    """
    by_strategy: Dict[str, List[Dict]] = defaultdict(list)
    for pick in closed_picks:
        if not isinstance(pick, dict):
            continue
        strat = str(pick.get("strategy") or "unknown")
        by_strategy[strat].append(pick)

    report = {}
    for strat, picks in by_strategy.items():
        pnls = _extract_pnls(picks)
        n = len(pnls)
        sufficient = n >= min_trades

        result = {
            "n_trades": n,
            "sufficient_sample": sufficient,
            "win_rate": round(_compute_wr(pnls), 4),
            "profit_factor": round(_compute_pf(pnls), 4),
            "total_pnl": round(sum(pnls), 4),
        }

        if sufficient:
            pf_ci = bootstrap_profit_factor_ci(pnls)
            wr_ci = bootstrap_win_rate_ci(pnls)
            sharpe_ci = bootstrap_sharpe_ci(pnls)
            result["pf_ci"] = pf_ci.to_dict()
            result["wr_ci"] = wr_ci.to_dict()
            result["sharpe_ci"] = sharpe_ci.to_dict()
            result["is_significant"] = pf_ci.is_significant or wr_ci.is_significant

            # Walk-forward robustness
            wf = walk_forward_split(picks)
            result["walk_forward"] = wf.to_dict()
        else:
            result["is_significant"] = False
            result["pf_ci"] = None
            result["wr_ci"] = None
            result["sharpe_ci"] = None
            result["walk_forward"] = None

        report[strat] = result

    return report
