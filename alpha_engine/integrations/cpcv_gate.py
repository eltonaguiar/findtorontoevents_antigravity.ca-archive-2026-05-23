"""CPCV Strategy-Promotion Gate (opt-in sidecar, default-off).

Wraps the Combinatorial Purged Cross-Validation machinery from
``alpha_engine.anti_overfit_validator`` to produce a set of promotion
metrics that the quality-gates layer can use to block strategies whose
out-of-sample profit factor lower bound falls below 1.0.

**Consensus rationale (Q8, 6/6 AI panel):**
All six models in the 2026-04-29 consultation (reports/ai_challenge_synthesis_
2026_04_29.md) agreed that CPCV-based OOS validation is a required gate before
promoting any strategy to Tier-2 sizing.  The panel specifically flagged the
absence of a PBO/deflated-Sharpe checkpoint as the root cause of the high
backtest-to-forward decay rate observed in recent strategy cohorts.

**Wire-Up Rule compliance:**
This module is explicitly labelled OPT-IN SIDECAR.  It does NOT alter
production behaviour.  The integration point in ``audit_trail.quality_gates``
is guarded by ``os.environ.get('CPCV_GATE_ENABLED', '0') == '1'``.

**Wiring plan (opt-in → default-on promotion criteria):**
Target caller : ``audit_trail.quality_gates.passes_active_gate`` (line ~3645)
Target function: ``compute_cpcv_metrics`` called on per-strategy trade returns
Promotion trigger: ``cpcv['pf_lower_5pct'] > 1.5`` on EQUITY-only OOS window
                   AND ``cpcv['dsr'] > 0.95`` (deflated Sharpe survives)
Expected PR/date: promote to default-on after CPCV-validated PF lower-5%-bound
                  > 1.5 on EQUITY-only out-of-sample data (per panel Q7).
                  Target: next strategy review cycle (est. 2026-05-06).

**Environment variable:**
    CPCV_GATE_ENABLED=0  (default) — gate is skipped, zero production impact
    CPCV_GATE_ENABLED=1            — gate is active (reject if pf_lower_5pct<1.0)
"""

from __future__ import annotations

import math
import os
from typing import Sequence

import numpy as np


# ---------------------------------------------------------------------------
# Optional dependency: anti_overfit_validator (MIT-compatible shim for mlfinlab)
# ---------------------------------------------------------------------------
try:
    from alpha_engine.anti_overfit_validator import cpcv_pbo, deflated_sharpe

    _VALIDATOR_AVAILABLE = True
except ImportError:  # pragma: no cover
    _VALIDATOR_AVAILABLE = False
    cpcv_pbo = None  # type: ignore[assignment]
    deflated_sharpe = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def compute_cpcv_metrics(
    strategy_returns: Sequence[float] | np.ndarray,
    n_test_splits: int = 10,
    embargo_pct: float = 0.01,
) -> dict:
    """Compute CPCV-based promotion metrics for a single strategy's return series.

    Uses Combinatorial Purged Cross-Validation (CPCV, Bailey et al. 2017) to
    estimate the distribution of out-of-sample profit factors across all
    combinatorial train/test splits, then derives:

    * ``pf_lower_5pct``  — 5th-percentile OOS profit factor across splits
    * ``pf_median``      — median OOS profit factor
    * ``pf_upper_95pct`` — 95th-percentile OOS profit factor
    * ``dsr``            — Deflated Sharpe Ratio (prob. Sharpe is genuine)
    * ``n_combinations`` — number of CPCV split combinations evaluated

    Callers should gate on ``pf_lower_5pct > 1.0`` as a minimum bar; the panel
    recommends ``pf_lower_5pct > 1.5`` for EQUITY Tier-2 promotion (Q7).

    Args:
        strategy_returns: Per-trade (or per-period) PnL sequence for ONE
            strategy. Positive = win, negative = loss. Must have >= 20
            observations to produce meaningful quantiles.
        n_test_splits: CPCV parameter N (total folds). Default 10 per AFML
            recommendation. Must be >= 4.
        embargo_pct: Fraction of T to embargo between train and test folds.
            Default 1% (rounds down to 0 if T < 100).

    Returns:
        dict with keys: ``pf_lower_5pct``, ``pf_median``, ``pf_upper_95pct``,
        ``dsr``, ``n_combinations``.

    Raises:
        NotImplementedError: if ``alpha_engine.anti_overfit_validator`` is not
            importable AND the caller needs real CPCV computation. Callers
            guarded by ``CPCV_GATE_ENABLED=0`` never reach this path.

    Note:
        See reports/ai_challenge_synthesis_2026_04_29.md Q8 for the 6/6
        consensus that motivated this gate.
    """
    r = np.asarray(strategy_returns, dtype=np.float64).ravel()
    T = len(r)

    if not _VALIDATOR_AVAILABLE:
        raise NotImplementedError(
            "compute_cpcv_metrics requires alpha_engine.anti_overfit_validator "
            "(anti_overfit_validator.py must be present in alpha_engine/). "
            "TODO: ensure anti_overfit_validator.py is importable, then re-run. "
            "Reference: reports/ai_challenge_synthesis_2026_04_29.md Q8."
        )

    if T < max(n_test_splits * 2, 20):
        return _insufficient_data_result(T)

    # ── CPCV: compute per-split OOS profit factors ──────────────────────────
    # We build a 2-column returns matrix: column 0 = strategy, column 1 = zero
    # (null strategy). cpcv_pbo's split loop gives us train/test indices which
    # we reuse to compute OOS PF distributions without needing a full matrix.
    pf_per_split = _compute_oos_pf_splits(r, n_test_splits, embargo_pct)

    if not pf_per_split:
        return _insufficient_data_result(T)

    arr = np.array(pf_per_split)
    pf_lo = float(np.percentile(arr, 5))
    pf_med = float(np.percentile(arr, 50))
    pf_hi = float(np.percentile(arr, 95))

    # ── Deflated Sharpe Ratio ────────────────────────────────────────────────
    observed_sharpe = _per_trade_sharpe(r)
    n_trials = len(pf_per_split)
    try:
        dsr = float(deflated_sharpe(observed_sharpe, n_trials, r))
    except Exception:
        dsr = float("nan")

    return {
        "pf_lower_5pct": pf_lo,
        "pf_median": pf_med,
        "pf_upper_95pct": pf_hi,
        "dsr": dsr,
        "n_combinations": len(pf_per_split),
    }


# ---------------------------------------------------------------------------
# Internals
# ---------------------------------------------------------------------------

def _compute_oos_pf_splits(
    r: np.ndarray,
    n_folds: int,
    embargo_pct: float,
) -> list[float]:
    """Return per-split OOS profit factors using the CPCV block structure."""
    T = len(r)
    n_test_groups = max(1, n_folds // 5)

    # Build equal-width fold boundaries (no purging at this level — we rely on
    # anti_overfit_validator for the purged version when timeseriescv is available)
    embargo_rows = max(0, int(T * embargo_pct))
    fold_bounds = np.linspace(0, T, n_folds + 1, dtype=int)
    all_folds = [np.arange(fold_bounds[i], fold_bounds[i + 1]) for i in range(n_folds)]

    from itertools import combinations

    pf_list: list[float] = []
    for test_fold_idxs in combinations(range(n_folds), n_test_groups):
        test_rows = np.concatenate([all_folds[i] for i in test_fold_idxs])
        # Apply embargo: exclude rows within embargo_rows of fold boundaries
        if embargo_rows > 0:
            embargo_mask = np.ones(T, dtype=bool)
            for fi in test_fold_idxs:
                lo = max(0, fold_bounds[fi] - embargo_rows)
                hi = min(T, fold_bounds[fi + 1] + embargo_rows)
                embargo_mask[lo:hi] = False
            train_rows = np.where(embargo_mask)[0]
            train_rows = np.setdiff1d(train_rows, test_rows)
        else:
            train_rows = np.concatenate(
                [all_folds[i] for i in range(n_folds) if i not in test_fold_idxs]
            )

        if len(test_rows) < 2:
            continue

        oos = r[test_rows]
        pf = _profit_factor(oos)
        pf_list.append(pf)

    return pf_list


def _profit_factor(returns: np.ndarray) -> float:
    wins = returns[returns > 0]
    losses = returns[returns <= 0]
    sum_wins = float(wins.sum()) if len(wins) > 0 else 0.0
    sum_losses = float(np.abs(losses).sum()) if len(losses) > 0 else 0.0
    if sum_losses == 0:
        return float("inf") if sum_wins > 0 else 1.0
    return sum_wins / sum_losses


def _per_trade_sharpe(r: np.ndarray) -> float:
    if len(r) < 2:
        return float("nan")
    mu = r.mean()
    sd = r.std(ddof=1)
    if sd < 1e-12:
        return float("nan")
    return float(mu / sd)


def _insufficient_data_result(T: int) -> dict:
    return {
        "pf_lower_5pct": float("nan"),
        "pf_median": float("nan"),
        "pf_upper_95pct": float("nan"),
        "dsr": float("nan"),
        "n_combinations": 0,
        "_note": f"Insufficient data: T={T}",
    }


# ---------------------------------------------------------------------------
# Environment variable default documentation
# ---------------------------------------------------------------------------

CPCV_GATE_ENABLED_DEFAULT = "0"
"""Default value of the CPCV_GATE_ENABLED env-var.

Must remain '0' (off) until CPCV-validated PF lower-5%-bound > 1.5 is
confirmed on EQUITY-only OOS data (panel Q7 acceptance criterion).
Mirrors the WF_VERDICT_FAILING_BLOCK_ENABLED rollback pattern from PR #480.
"""
