"""
Baby Portfolio Optimizer
========================

Correlation-aware portfolio weighting for the ``ag_vt_*`` baby strategies
shipped in ``alpha_engine/antigravity_strategies.py``.

This is a **standalone config / research tool** — it is intentionally NOT
wired into ``scanner.py``, ``production_scanner.py`` or any live pipeline.
Operators run ``python alpha_engine/baby_portfolio_optimizer.py`` and copy
the recommended weights into config by hand.

Design
------
Inputs: a ``{strategy_name: equity_curve_df}`` dict where each df has columns
``timestamp, equity`` (the vibe-trading mega_v2 / validation-mcp format).

Steps:
    1. Inner-join on timestamp, compute daily pct returns.
    2. Build a Ledoit-Wolf-shrunk covariance matrix (handles singular cases).
    3. Run three optimizers:
         - equal_weight            (baseline)
         - risk_parity             (inverse-vol, correlation adjusted)
         - mean_variance           (max Sharpe, long-only, weight cap)
    4. Build a "blended" recommendation as a 40/40/20 mix of the three
       (MVO tends to concentrate, risk parity over-diversifies — blend
       averages that bias).

Shrinkage
---------
We use a tiny hand-rolled Ledoit-Wolf-style shrinkage toward a diagonal
target. This keeps the module dependency-light (numpy / pandas / scipy only)
and avoids pulling in sklearn.

Usage
-----
    from alpha_engine.baby_portfolio_optimizer import (
        optimize_portfolio, load_vt_equity_curves
    )
    curves = load_vt_equity_curves()
    result = optimize_portfolio(curves)
    print(result["weights"]["blended"])
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

try:
    from scipy.optimize import minimize
    _HAS_SCIPY = True
except Exception:  # pragma: no cover - scipy is available in repo venv
    _HAS_SCIPY = False


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

# Map of logical strategy name -> equity.csv path.
# The non-vt strategies (ag_vwap_rsi_institutional, ag_liquidation_cascade_*,
# ag_regime_sentinel_*, ag_rsi_pairs_arbitrage) do not have exported equity
# curves, so we exclude them rather than invent data (per research spec).
_HOME = Path(os.path.expanduser("~"))
_MEGA = _HOME / ".vibe-trading" / "mega_v2"
_REPO = Path(__file__).resolve().parents[1]
_TMP = _REPO / ".tmp-validation-mcp"

VT_STRATEGY_SOURCES: Dict[str, Path] = {
    "ag_vt_donchian_gold":
        _TMP / "donchian_gold" / "artifacts" / "equity.csv",
    "ag_vt_dual_ma_volfilter_etf":
        _MEGA / "dual_ma_volfilter__etf" / "artifacts" / "equity.csv",
    "ag_vt_adx_rsi2_commodity":
        _MEGA / "adx_rsi2__commodity_etf" / "artifacts" / "equity.csv",
    "ag_vt_adx_rsi2_etf":
        _MEGA / "adx_rsi2__etf" / "artifacts" / "equity.csv",
    "ag_vt_adx_rsi2_equity":
        _MEGA / "adx_rsi2__equity" / "artifacts" / "equity.csv",
    "ag_vt_bb_volume_mr_etf":
        _MEGA / "bb_volume_mr__etf" / "artifacts" / "equity.csv",
    "ag_vt_rsi_etf_overlay":
        _TMP / "rsi_etf_long_only" / "artifacts" / "equity.csv",
}


def load_vt_equity_curves(
    sources: Optional[Dict[str, Path]] = None,
) -> Dict[str, pd.DataFrame]:
    """Load available equity curves. Missing files are skipped with a warning."""
    sources = sources or VT_STRATEGY_SOURCES
    out: Dict[str, pd.DataFrame] = {}
    missing: List[str] = []
    for name, path in sources.items():
        if not path.exists():
            missing.append(f"{name} -> {path}")
            continue
        df = pd.read_csv(path)
        if "timestamp" not in df.columns or "equity" not in df.columns:
            missing.append(f"{name} (bad columns: {list(df.columns)})")
            continue
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df[["timestamp", "equity"]].set_index("timestamp").sort_index()
        out[name] = df
    if missing:
        print("[baby_portfolio_optimizer] NOTE: missing curves:")
        for m in missing:
            print("  -", m)
    return out


# ---------------------------------------------------------------------------
# Returns + covariance
# ---------------------------------------------------------------------------

def build_returns_matrix(curves: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Inner-join equity curves and return daily pct-change matrix."""
    if not curves:
        raise ValueError("no equity curves provided")
    merged = None
    for name, df in curves.items():
        s = df["equity"].rename(name)
        merged = s if merged is None else pd.concat([merged, s], axis=1)
    merged = merged.dropna(how="any")
    if len(merged) < 30:
        raise ValueError(
            f"too few overlapping rows after inner-join: {len(merged)}"
        )
    returns = merged.pct_change().dropna()
    return returns


def ledoit_wolf_shrink(
    cov: np.ndarray, ridge: float = 1e-6
) -> Tuple[np.ndarray, float]:
    """Hand-rolled shrinkage toward a scaled-identity target.

    Returns (shrunk_cov, shrinkage_intensity). Also adds a tiny ridge to
    guarantee positive-definiteness for strategies whose covariance matrix
    may be singular (e.g. rarely-trading donchian gold).
    """
    n = cov.shape[0]
    mu = np.trace(cov) / n
    target = mu * np.eye(n)
    # Simple shrinkage intensity based on off-diagonal magnitude.
    off = cov - np.diag(np.diag(cov))
    num = np.sum(off ** 2)
    den = np.sum((cov - target) ** 2) + 1e-12
    alpha = float(np.clip(num / den, 0.0, 1.0))
    shrunk = alpha * target + (1.0 - alpha) * cov
    shrunk = shrunk + ridge * np.eye(n)
    return shrunk, alpha


# ---------------------------------------------------------------------------
# Optimizers
# ---------------------------------------------------------------------------

TRADING_DAYS = 252


def _annualized_stats(returns: pd.DataFrame) -> Tuple[pd.Series, pd.Series]:
    mu = returns.mean() * TRADING_DAYS
    sig = returns.std(ddof=1) * math.sqrt(TRADING_DAYS)
    return mu, sig


def equal_weight(names: List[str]) -> Dict[str, float]:
    w = 1.0 / len(names)
    return {n: w for n in names}


def risk_parity(cov: np.ndarray, names: List[str]) -> Dict[str, float]:
    """Inverse-volatility weights, correlation-adjusted.

    Computes naive inverse-vol weights then divides by the sum of each
    strategy's correlation row (so highly-correlated clusters share a
    single budget).
    """
    vol = np.sqrt(np.diag(cov))
    inv_vol = 1.0 / np.maximum(vol, 1e-8)
    # Correlation matrix from cov
    D = np.diag(1.0 / np.maximum(vol, 1e-8))
    corr = D @ cov @ D
    # Sum of |corr| per row acts as a "redundancy" penalty.
    red = np.sum(np.abs(corr), axis=1)
    raw = inv_vol / np.maximum(red, 1e-8)
    w = raw / raw.sum()
    return dict(zip(names, w.tolist()))


def mean_variance_max_sharpe(
    mu: np.ndarray,
    cov: np.ndarray,
    names: List[str],
    max_weight: float = 0.40,
    rf: float = 0.0,
) -> Dict[str, float]:
    """Long-only max-Sharpe MVO with per-strategy cap.

    Falls back to risk parity if scipy is unavailable or solver fails.
    """
    n = len(names)
    if not _HAS_SCIPY:
        return risk_parity(cov, names)

    def neg_sharpe(w: np.ndarray) -> float:
        port_ret = float(np.dot(w, mu)) - rf
        port_vol = float(math.sqrt(max(w @ cov @ w, 1e-12)))
        return -port_ret / port_vol

    w0 = np.full(n, 1.0 / n)
    bounds = [(0.0, max_weight) for _ in range(n)]
    cons = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
    try:
        res = minimize(
            neg_sharpe, w0, method="SLSQP", bounds=bounds, constraints=cons,
            options={"maxiter": 500, "ftol": 1e-9},
        )
        if not res.success:
            raise RuntimeError(res.message)
        w = np.clip(res.x, 0.0, None)
        w = w / w.sum()
    except Exception as e:
        print(f"[baby_portfolio_optimizer] MVO solver failed ({e}); falling back to risk parity")
        return risk_parity(cov, names)
    return dict(zip(names, w.tolist()))


def blended(
    ew: Dict[str, float], rp: Dict[str, float], mvo: Dict[str, float],
    weights: Tuple[float, float, float] = (0.20, 0.40, 0.40),
) -> Dict[str, float]:
    a, b, c = weights
    out = {}
    for k in ew:
        out[k] = a * ew[k] + b * rp[k] + c * mvo[k]
    s = sum(out.values())
    return {k: v / s for k, v in out.items()}


# ---------------------------------------------------------------------------
# Portfolio diagnostics
# ---------------------------------------------------------------------------

def portfolio_sharpe(
    returns: pd.DataFrame, weights: Dict[str, float]
) -> float:
    w = np.array([weights[c] for c in returns.columns])
    port = returns.values @ w
    if port.std(ddof=1) < 1e-12:
        return 0.0
    return float(port.mean() / port.std(ddof=1) * math.sqrt(TRADING_DAYS))


# ---------------------------------------------------------------------------
# Top-level entry point
# ---------------------------------------------------------------------------

@dataclass
class OptimizationResult:
    names: List[str]
    returns: pd.DataFrame
    corr: pd.DataFrame
    cov: np.ndarray
    cov_shrunk: np.ndarray
    shrinkage_alpha: float
    weights: Dict[str, Dict[str, float]] = field(default_factory=dict)
    sharpe: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "strategies": self.names,
            "n_observations": int(len(self.returns)),
            "shrinkage_alpha": self.shrinkage_alpha,
            "correlation_matrix": self.corr.round(4).to_dict(),
            "weights": self.weights,
            "portfolio_sharpe": self.sharpe,
        }


def optimize_portfolio(
    curves: Dict[str, pd.DataFrame],
    max_weight: float = 0.40,
) -> OptimizationResult:
    returns = build_returns_matrix(curves)
    names = list(returns.columns)
    mu, _ = _annualized_stats(returns)
    raw_cov = returns.cov().values * TRADING_DAYS
    cov_shrunk, alpha = ledoit_wolf_shrink(raw_cov)
    corr = returns.corr()

    ew = equal_weight(names)
    rp = risk_parity(cov_shrunk, names)
    mvo = mean_variance_max_sharpe(
        mu.values, cov_shrunk, names, max_weight=max_weight
    )
    bl = blended(ew, rp, mvo)

    weights = {"equal": ew, "risk_parity": rp, "mvo": mvo, "blended": bl}
    sharpe = {k: portfolio_sharpe(returns, w) for k, w in weights.items()}

    return OptimizationResult(
        names=names,
        returns=returns,
        corr=corr,
        cov=raw_cov,
        cov_shrunk=cov_shrunk,
        shrinkage_alpha=alpha,
        weights=weights,
        sharpe=sharpe,
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _fmt_pct(x: float) -> str:
    return f"{x * 100:6.2f}%"


def main() -> int:
    print("Baby Portfolio Optimizer")
    print("=" * 60)
    curves = load_vt_equity_curves()
    if not curves:
        print("ERROR: no equity curves loaded")
        return 1
    print(f"Loaded {len(curves)} strategies:")
    for name, df in curves.items():
        print(f"  {name:36s}  {len(df):5d} rows "
              f"[{df.index.min().date()} .. {df.index.max().date()}]")
    print()

    result = optimize_portfolio(curves)
    print(f"Overlap window: {len(result.returns)} daily observations")
    print(f"Shrinkage intensity (alpha): {result.shrinkage_alpha:.3f}")
    print()

    print("Correlation matrix (pearson, daily returns):")
    print(result.corr.round(3).to_string())
    print()

    hdr = f"{'strategy':38s} {'equal':>8s} {'risk_par':>9s} {'mvo':>8s} {'blended':>9s}"
    print(hdr)
    print("-" * len(hdr))
    for n in result.names:
        row = (
            f"{n:38s} "
            f"{_fmt_pct(result.weights['equal'][n]):>8s} "
            f"{_fmt_pct(result.weights['risk_parity'][n]):>9s} "
            f"{_fmt_pct(result.weights['mvo'][n]):>8s} "
            f"{_fmt_pct(result.weights['blended'][n]):>9s}"
        )
        print(row)
    print()

    print("Annualized portfolio Sharpe:")
    for k, v in result.sharpe.items():
        print(f"  {k:14s} {v:6.3f}")

    # Write JSON recommendations.
    out_path = _TMP / "baby_portfolio_weights.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = result.to_dict()
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, default=str)
    print(f"\nWrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
