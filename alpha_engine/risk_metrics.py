#!/usr/bin/env python3
"""
Tail Risk & Concentration Metrics for the Alpha Engine.

Computes:
  1. Value-at-Risk (VaR) at 95%
  2. Expected Shortfall (ES) at 95%
  3. Gini coefficient (profit concentration)
  4. Sortino ratio (downside-only risk-adjusted return)
  5. Calmar ratio (annual return / max drawdown)

Data sources (in order):
  - audit_trail/data/dashboard_payload.json  (picks.recent_closed)
  - alpha_engine/data/closed_picks.json      (fallback)

Output:
  - alpha_engine/data/risk_metrics.json
  - Formatted console summary
"""

import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# ── Windows UTF-8 fix ──────────────────────────────────────────────────────────
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"


# ── Data Loading ───────────────────────────────────────────────────────────────

def _load_pnl_values() -> list[float]:
    """Load pnl_pct from closed picks.  Try dashboard payload first, then fallback."""
    pnl_values: list[float] = []

    # Primary: dashboard_payload.json -> picks.recent_closed
    payload_path = ROOT / "audit_trail" / "data" / "dashboard_payload.json"
    if payload_path.exists():
        try:
            with open(payload_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            closed = data.get("picks", {}).get("recent_closed", [])
            pnl_values = [
                float(p["pnl_pct"])
                for p in closed
                if p.get("pnl_pct") is not None
                and not p.get("_auto_expired", False)
            ]
            if pnl_values:
                print(f"[risk_metrics] Loaded {len(pnl_values)} closed picks from dashboard_payload.json")
                return pnl_values
        except Exception as e:
            print(f"[risk_metrics] Warning: failed to read dashboard_payload.json: {e}")

    # Fallback: closed_picks.json
    fallback_path = DATA_DIR / "closed_picks.json"
    if fallback_path.exists():
        try:
            with open(fallback_path, "r", encoding="utf-8") as f:
                picks = json.load(f)
            pnl_values = [
                float(p["pnl_pct"])
                for p in picks
                if p.get("pnl_pct") is not None
            ]
            if pnl_values:
                print(f"[risk_metrics] Loaded {len(pnl_values)} closed picks from closed_picks.json (fallback)")
                return pnl_values
        except Exception as e:
            print(f"[risk_metrics] Warning: failed to read closed_picks.json: {e}")

    return pnl_values


# ── Metric Computations (stdlib only) ─────────────────────────────────────────

def _percentile(sorted_vals: list[float], pct: float) -> float:
    """Linear-interpolation percentile on a pre-sorted list."""
    if not sorted_vals:
        return 0.0
    n = len(sorted_vals)
    k = (pct / 100.0) * (n - 1)
    lo = int(math.floor(k))
    hi = min(lo + 1, n - 1)
    frac = k - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def compute_var(pnl: list[float], confidence: float = 0.95) -> float:
    """Value-at-Risk: the loss threshold at the given confidence level.

    Returns a positive number representing the worst-case daily loss
    at the (1 - confidence) tail.  For 95% VaR we look at the 5th percentile.
    """
    if not pnl:
        return 0.0
    sorted_pnl = sorted(pnl)
    cutoff_pct = (1.0 - confidence) * 100.0  # e.g. 5.0
    var_value = _percentile(sorted_pnl, cutoff_pct)
    return -var_value  # convention: VaR is positive when there is a loss


def compute_es(pnl: list[float], confidence: float = 0.95) -> float:
    """Expected Shortfall (CVaR): average loss beyond VaR.

    Returns a positive number.
    """
    if not pnl:
        return 0.0
    sorted_pnl = sorted(pnl)
    cutoff_pct = (1.0 - confidence) * 100.0
    var_value = _percentile(sorted_pnl, cutoff_pct)
    tail = [v for v in sorted_pnl if v <= var_value]
    if not tail:
        return -var_value
    return -(sum(tail) / len(tail))


def compute_gini(values: list[float]) -> float:
    """Gini coefficient of *absolute* PnL contributions.

    0 = perfectly equal, 1 = one pick holds all profit.
    Uses absolute values so both wins and losses contribute.
    """
    if not values:
        return 0.0
    abs_vals = sorted(abs(v) for v in values)
    n = len(abs_vals)
    total = sum(abs_vals)
    if total == 0:
        return 0.0
    # Mean absolute difference formula
    cumsum = 0.0
    weighted_sum = 0.0
    for i, v in enumerate(abs_vals):
        cumsum += v
        weighted_sum += (2 * (i + 1) - n - 1) * v
    return weighted_sum / (n * total)


def compute_sortino(pnl: list[float], target: float = 0.0) -> float:
    """Sortino ratio: mean excess return / downside deviation.

    Only penalises returns below *target* (default 0).
    """
    if len(pnl) < 2:
        return 0.0
    mean_ret = sum(pnl) / len(pnl)
    downside_sq = [((r - target) ** 2) for r in pnl if r < target]
    if not downside_sq:
        return float("inf") if mean_ret > 0 else 0.0
    downside_dev = math.sqrt(sum(downside_sq) / len(downside_sq))
    if downside_dev == 0:
        return 0.0
    return (mean_ret - target) / downside_dev


def compute_max_drawdown(pnl: list[float]) -> float:
    """Max drawdown from cumulative PnL curve.  Returns a positive number."""
    if not pnl:
        return 0.0
    cum = 0.0
    peak = 0.0
    max_dd = 0.0
    for r in pnl:
        cum += r
        if cum > peak:
            peak = cum
        dd = peak - cum
        if dd > max_dd:
            max_dd = dd
    return max_dd


def compute_calmar(pnl: list[float], trading_days: int = 365) -> float:
    """Calmar ratio: annualised return / max drawdown.

    Assumes each PnL entry ~ one trade-day for annualisation.
    """
    if not pnl:
        return 0.0
    total_return = sum(pnl)
    n = len(pnl)
    annual_return = (total_return / n) * trading_days if n > 0 else 0.0
    max_dd = compute_max_drawdown(pnl)
    if max_dd == 0:
        return float("inf") if annual_return > 0 else 0.0
    return annual_return / max_dd


# ── Orchestration ──────────────────────────────────────────────────────────────

def run() -> dict:
    """Compute all risk metrics and save to JSON.  Returns the metrics dict."""
    pnl = _load_pnl_values()
    if not pnl:
        print("[risk_metrics] ERROR: No closed picks found — cannot compute risk metrics.")
        return {}

    n = len(pnl)
    mean_pnl = sum(pnl) / n
    total_pnl = sum(pnl)

    var_95 = compute_var(pnl, 0.95)
    es_95 = compute_es(pnl, 0.95)
    gini = compute_gini(pnl)
    sortino = compute_sortino(pnl)
    max_dd = compute_max_drawdown(pnl)
    calmar = compute_calmar(pnl)

    # Annualised Sortino (sqrt-of-time scaling)
    sortino_annual = sortino * math.sqrt(365) if math.isfinite(sortino) else sortino

    metrics = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_closed_picks": n,
        "total_pnl_pct": round(total_pnl, 4),
        "mean_pnl_pct": round(mean_pnl, 4),
        "var_95_pct": round(var_95, 4),
        "es_95_pct": round(es_95, 4),
        "gini_coefficient": round(gini, 4),
        "sortino_ratio": round(sortino, 4),
        "sortino_ratio_annual": round(sortino_annual, 4) if math.isfinite(sortino_annual) else "inf",
        "max_drawdown_pct": round(max_dd, 4),
        "calmar_ratio": round(calmar, 4) if math.isfinite(calmar) else "inf",
    }

    # ── Save ───────────────────────────────────────────────────────────────────
    os.makedirs(DATA_DIR, exist_ok=True)
    out_path = DATA_DIR / "risk_metrics.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"[risk_metrics] Saved to {out_path}")

    # ── Console summary ───────────────────────────────────────────────────────
    print()
    print("=" * 60)
    print("  TAIL RISK & CONCENTRATION REPORT")
    print("=" * 60)
    print(f"  Closed picks analysed : {n}")
    print(f"  Total PnL             : {total_pnl:+.2f}%")
    print(f"  Mean PnL per pick     : {mean_pnl:+.4f}%")
    print("-" * 60)
    print(f"  VaR (95%)             : {var_95:.4f}%")
    print(f"      Interpretation    : 95% of days, loss < {var_95:.2f}%")
    print(f"  Expected Shortfall    : {es_95:.4f}%")
    print(f"      Interpretation    : When VaR is breached, avg loss = {es_95:.2f}%")
    print("-" * 60)
    print(f"  Gini coefficient      : {gini:.4f}")
    if gini > 0.6:
        print(f"      WARNING: High concentration — few picks drive most PnL")
    elif gini > 0.4:
        print(f"      Moderate concentration")
    else:
        print(f"      PnL is well-distributed across picks")
    print("-" * 60)
    print(f"  Sortino ratio         : {sortino:.4f}")
    print(f"  Sortino (annualised)  : {sortino_annual:.4f}" if math.isfinite(sortino_annual) else f"  Sortino (annualised)  : inf")
    print(f"  Max drawdown          : {max_dd:.2f}%")
    print(f"  Calmar ratio          : {calmar:.4f}" if math.isfinite(calmar) else f"  Calmar ratio          : inf")
    print("=" * 60)

    return metrics


if __name__ == "__main__":
    run()
