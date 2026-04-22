#!/usr/bin/env python3
"""Walk-Forward Validation + Mercury 2 Scoring Framework.

Implements:
1. Rolling-window walk-forward validation from closed trades
2. Performance score (Sharpe, CAGR, WR, PF, drawdown, beta)
3. Proof score (p-value, bootstrap CI, feature drift)
4. Composite final_score for strategy ranking
5. Exports ranked_strategies.json for dashboard consumption

Usage:
    python -m alpha_engine.walkforward_validator
"""
from __future__ import annotations

import json
import math
import logging
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 1. Data loading
# ---------------------------------------------------------------------------

def _load_payload() -> dict:
    path = ROOT / "audit_trail" / "data" / "dashboard_payload.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _float(v: Any) -> float:
    try:
        return float(v) if v is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------
# 2. Per-strategy trade extraction
# ---------------------------------------------------------------------------

def extract_strategy_trades(payload: dict, min_trades: int = 5) -> dict[str, list[dict]]:
    """Group closed picks by strategy, return only strategies with enough trades."""
    closed = payload.get("picks", {}).get("recent_closed", [])
    strats: dict[str, list[dict]] = defaultdict(list)

    for p in closed:
        strategy = p.get("strategy") or "unknown"
        pnl = _float(p.get("pnl_pct"))
        if pnl == 0 and p.get("_outcome") == "FLAT":
            continue  # skip flat trades
        strats[strategy].append({
            "symbol": p.get("symbol", "?"),
            "direction": p.get("direction", "?"),
            "pnl_pct": min(100, max(-100, pnl)),  # cap at ±100%
            "entry_price": _float(p.get("entry_price")),
            "confidence": _float(p.get("confidence")),
            "score": _float(p.get("score")),
            "timestamp": p.get("timestamp", ""),
            "source_system": p.get("source_system", "?"),
            "asset_class": p.get("asset_class", "CRYPTO"),
            "age_hours": _float(p.get("age_hours")),
        })

    return {s: trades for s, trades in strats.items() if len(trades) >= min_trades}


# ---------------------------------------------------------------------------
# 3. Walk-forward validation (rolling window on trade sequence)
# ---------------------------------------------------------------------------

def _sharpe_variance_cv(pnls: list[float], folds_detail: list[dict] | None = None) -> dict:
    """
    Compute cross-window Sharpe variance as an overfit / instability detector.

    Uses the ACTUAL OOS fold data from walk_forward_validate (folds_detail)
    to compute CV -- not a separate re-windowing. This ensures the Sharpe
    stability metric reflects the exact same windows as the WF validation.

    Metric: Coefficient of Variation (CV) of OOS Sharpe across windows.
    - CV < 0.30 -> STABLE (green)
    - CV 0.30-0.60 -> MODERATE (yellow)
    - CV > 0.60 -> UNSTABLE / OVERFIT (red)

    Also computes Kelly-fraction stability across windows (CV of Kelly %).

    Based on: Lopez de Prado "Advances in Financial Machine Learning" Ch.7
    "Cross-Validation Without Dancing the Waltz" -- monitors variance across
    OOS windows as a leak-detection proxy.
    """
    # Primary: use the fold-level test_sharpe values from walk_forward_validate
    if folds_detail and len(folds_detail) >= 2:
        test_sharpes = [f["test_sharpe"] for f in folds_detail if f.get("test_sharpe") is not None]
        test_pnls = [
            pnls[f["test_start"]:f["test_end"]]
            for f in folds_detail
            if f.get("test_start") is not None and f.get("test_end") is not None
        ]
        n_windows = len(test_sharpes)

        sharpe_std = float(np.std(test_sharpes))
        sharpe_mean = float(np.mean(test_sharpes))
        sharpe_cv = abs(sharpe_std / sharpe_mean) if abs(sharpe_mean) > 1e-9 else 999.0

        # Kelly CV per window
        kelly_results = []
        for pnl in test_pnls:
            if len(pnl) < 2:
                continue
            mean_p = np.mean(pnl)
            var_p = np.var(pnl)
            if var_p > 1e-9:
                kelly = mean_p / var_p
                kelly_results.append(max(0.0, min(1.0, kelly)))  # clamp

        kelly_cv = 0.0
        if len(kelly_results) >= 2:
            k_std = float(np.std(kelly_results))
            k_mean = float(np.mean(kelly_results))
            kelly_cv = abs(k_std / k_mean) if abs(k_mean) > 1e-9 else 999.0

        overfit_flag = sharpe_cv > 0.60 or (sharpe_mean < -0.5 and n_windows >= 3)

        if sharpe_cv < 0.30:
            stability = "STABLE"
        elif sharpe_cv < 0.60:
            stability = "MODERATE"
        else:
            stability = "UNSTABLE"

        kelly_stability = "N/A"
        if kelly_results:
            if kelly_cv < 0.25:
                kelly_stability = "STABLE"
            elif kelly_cv < 0.50:
                kelly_stability = "MODERATE"
            else:
                kelly_stability = "UNSTABLE"

        return {
            "oos_sharpe_std": round(sharpe_std, 3),
            "oos_sharpe_cv": round(sharpe_cv, 3),
            "sharpe_stability": stability,
            "kelly_cv": round(kelly_cv, 3),
            "kelly_stability": kelly_stability,
            "n_windows": n_windows,
            "overfit_flag": overfit_flag,
        }

    # Fallback: insufficient fold data -- use own rolling windows (requires >=25 trades)
    if len(pnls) < 25:
        return {
            "oos_sharpe_std": 0.0,
            "oos_sharpe_cv": 0.0,
            "sharpe_stability": "N/A",
            "kelly_cv": 0.0,
            "kelly_stability": "N/A",
            "n_windows": 0,
            "overfit_flag": False,
        }

    step = max(5, len(pnls) // 10)
    train_size = max(15, len(pnls) // 4)
    test_size = max(8, len(pnls) // 8)

    window_results = []
    kelly_results = []
    i = 0
    while i + train_size + test_size <= len(pnls):
        test_pnl = pnls[i + train_size:i + train_size + test_size]
        sharpe = _sharpe(test_pnl)
        window_results.append(sharpe)

        mean_p = np.mean(test_pnl)
        var_p = np.var(test_pnl)
        if var_p > 1e-9:
            kelly = mean_p / var_p
            kelly_results.append(max(0.0, min(1.0, kelly)))

        i += step

    if len(window_results) < 2:
        return {
            "oos_sharpe_std": float(np.std(window_results)) if window_results else 0.0,
            "oos_sharpe_cv": 0.0,
            "sharpe_stability": "INSUFFICIENT_WINDOWS",
            "kelly_cv": 0.0,
            "kelly_stability": "N/A",
            "n_windows": len(window_results),
            "overfit_flag": False,
        }

    sharpe_std = float(np.std(window_results))
    sharpe_mean = float(np.mean(window_results))
    sharpe_cv = abs(sharpe_std / sharpe_mean) if abs(sharpe_mean) > 1e-9 else 999.0

    kelly_cv = 0.0
    if len(kelly_results) >= 2:
        k_std = float(np.std(kelly_results))
        k_mean = float(np.mean(kelly_results))
        kelly_cv = abs(k_std / k_mean) if abs(k_mean) > 1e-9 else 999.0

    overfit_flag = sharpe_cv > 0.60 or sharpe_mean < -0.5

    if sharpe_cv < 0.30:
        stability = "STABLE"
    elif sharpe_cv < 0.60:
        stability = "MODERATE"
    else:
        stability = "UNSTABLE"

    kelly_stability = "N/A"
    if kelly_results:
        if kelly_cv < 0.25:
            kelly_stability = "STABLE"
        elif kelly_cv < 0.50:
            kelly_stability = "MODERATE"
        else:
            kelly_stability = "UNSTABLE"

    return {
        "oos_sharpe_std": round(sharpe_std, 3),
        "oos_sharpe_cv": round(sharpe_cv, 3),
        "sharpe_stability": stability,
        "kelly_cv": round(kelly_cv, 3),
        "kelly_stability": kelly_stability,
        "n_windows": len(window_results),
        "overfit_flag": overfit_flag,
    }


def walk_forward_validate(
    trades: list[dict],
    train_size: int = 20,
    test_size: int = 10,
    step: int = 5,
) -> dict:
    """Rolling-window walk-forward on a time-ordered sequence of trades.

    Returns per-fold metrics and aggregate out-of-sample performance.
    Also computes cross-window Sharpe CV (overfit detector) per Lopez de Prado AFML Ch.7.
    """
    # Sort by timestamp
    sorted_trades = sorted(trades, key=lambda t: t.get("timestamp", ""))
    pnls = [t["pnl_pct"] for t in sorted_trades]
    n = len(pnls)

    if n < train_size + test_size:
        return {"folds": 0, "oos_sharpe": None, "oos_wr": None, "decay": None}

    folds = []
    i = 0
    while i + train_size + test_size <= n:
        train_pnls = pnls[i : i + train_size]
        test_pnls = pnls[i + train_size : i + train_size + test_size]

        train_wr = sum(1 for x in train_pnls if x > 0) / len(train_pnls) * 100
        test_wr = sum(1 for x in test_pnls if x > 0) / len(test_pnls) * 100

        train_avg = np.mean(train_pnls)
        test_avg = np.mean(test_pnls)

        train_sharpe = _sharpe(train_pnls)
        test_sharpe = _sharpe(test_pnls)

        folds.append({
            "fold": len(folds) + 1,
            "train_start": i,
            "train_end": i + train_size,
            "test_start": i + train_size,
            "test_end": i + train_size + test_size,
            "train_wr": round(train_wr, 1),
            "test_wr": round(test_wr, 1),
            "train_avg_pnl": round(train_avg, 3),
            "test_avg_pnl": round(test_avg, 3),
            "train_sharpe": round(train_sharpe, 3),
            "test_sharpe": round(test_sharpe, 3),
            "decay": round(test_wr - train_wr, 1),
        })
        i += step

    if not folds:
        return {"folds": 0, "oos_sharpe": None, "oos_wr": None, "decay": None}

    # Aggregate out-of-sample metrics
    oos_wrs = [f["test_wr"] for f in folds]
    oos_sharpes = [f["test_sharpe"] for f in folds]
    decays = [f["decay"] for f in folds]

    # Cross-window Sharpe CV (overfit detector)
    # Uses the actual fold data so CV reflects the same windows as WF validation
    sharpe_cv_metrics = _sharpe_variance_cv(pnls, folds_detail=folds)

    return {
        "folds": len(folds),
        "oos_wr": round(np.mean(oos_wrs), 1),
        "oos_wr_std": round(np.std(oos_wrs), 1),
        "oos_sharpe": round(np.mean(oos_sharpes), 3),
        "oos_sharpe_std": round(np.std(oos_sharpes), 3),
        "decay": round(np.mean(decays), 1),
        "consistency": round(sum(1 for s in oos_sharpes if s > 0) / len(oos_sharpes) * 100, 1),
        "worst_fold_wr": round(min(oos_wrs), 1),
        "best_fold_wr": round(max(oos_wrs), 1),
        "folds_detail": folds,
        # Overfit detection (Lopez de Prado AFML Ch.7)
        "sharpe_cv": sharpe_cv_metrics.get("oos_sharpe_cv"),
        "sharpe_cv_std": sharpe_cv_metrics.get("oos_sharpe_std"),
        "sharpe_stability": sharpe_cv_metrics.get("sharpe_stability"),
        "kelly_cv": sharpe_cv_metrics.get("kelly_cv"),
        "kelly_stability": sharpe_cv_metrics.get("kelly_stability"),
        "overfit_flag": sharpe_cv_metrics.get("overfit_flag", False),
    }


# ---------------------------------------------------------------------------
# 4. Statistical tests
# ---------------------------------------------------------------------------

def _sharpe(pnls: list[float]) -> float:
    """Annualized Sharpe from trade-level PnL (assuming ~1 trade/day)."""
    if len(pnls) < 2:
        return 0.0
    arr = np.array(pnls)
    std = arr.std()
    if std < 1e-9:
        return 0.0
    return float(arr.mean() / std * math.sqrt(252))


def bootstrap_sharpe_ci(pnls: list[float], n_boot: int = 5000) -> tuple[float, float]:
    """95% confidence interval for Sharpe via bootstrap."""
    arr = np.array(pnls)
    if len(arr) < 5:
        return (0.0, 0.0)
    rng = np.random.RandomState(42)
    boot_sharpes = []
    for _ in range(n_boot):
        sample = rng.choice(arr, size=len(arr), replace=True)
        std = sample.std()
        if std > 1e-9:
            boot_sharpes.append(sample.mean() / std * math.sqrt(252))
    if not boot_sharpes:
        return (0.0, 0.0)
    return (round(float(np.percentile(boot_sharpes, 2.5)), 3),
            round(float(np.percentile(boot_sharpes, 97.5)), 3))


def ttest_pvalue(pnls: list[float]) -> float:
    """Two-sided t-test: is mean PnL significantly different from 0?"""
    if len(pnls) < 3:
        return 1.0
    arr = np.array(pnls)
    mean = arr.mean()
    std = arr.std(ddof=1)
    if std < 1e-9:
        return 1.0
    n = len(arr)
    t_stat = mean / (std / math.sqrt(n))
    # Approximate p-value using normal distribution for large n
    from math import erfc
    p = erfc(abs(t_stat) / math.sqrt(2))
    return round(float(p), 6)


def max_drawdown(pnls: list[float]) -> float:
    """Maximum drawdown from cumulative PnL series."""
    if not pnls:
        return 0.0
    cum = np.cumsum(pnls)
    peak = np.maximum.accumulate(cum)
    dd = peak - cum
    return round(float(dd.max()), 2)


# ---------------------------------------------------------------------------
# 5. Mercury 2 Scoring Framework
# ---------------------------------------------------------------------------

def perf_score(metrics: dict) -> float:
    """Performance score (0-1) based on Sharpe, WR, PF, drawdown."""
    sharpe = min(max(_float(metrics.get("sharpe")), -1), 3)
    wr = min(max(_float(metrics.get("win_rate")), 0), 100) / 100
    pf = min(max(_float(metrics.get("profit_factor")), 0), 10)
    mdd = min(max(_float(metrics.get("max_drawdown")), 0), 50)
    avg_pnl = _float(metrics.get("avg_pnl"))

    # Normalize to 0-1
    sharpe_norm = (sharpe + 1) / 4  # -1→0, 3→1
    wr_norm = max(0, (wr - 0.3) / 0.5)  # 30%→0, 80%→1
    pf_norm = min(1, max(0, (pf - 0.5) / 4.5))  # 0.5→0, 5→1
    dd_penalty = mdd / 30  # 0%→0, 30%→1 (penalty)
    pnl_norm = min(1, max(0, (avg_pnl + 2) / 6))  # -2%→0, 4%→1

    score = (
        0.30 * sharpe_norm
        + 0.20 * pnl_norm
        + 0.20 * wr_norm
        + 0.10 * pf_norm
        - 0.20 * dd_penalty
    )
    return round(max(0, min(1, score)), 4)


def proof_score(metrics: dict) -> float:
    """Statistical confidence score (0-1)."""
    p_val = _float(metrics.get("p_value", 1.0))
    confidence = max(0, 1 - p_val)

    ci_low = _float(metrics.get("sharpe_ci_low", 0))
    ci_high = _float(metrics.get("sharpe_ci_high", 0))
    ci_width = ci_high - ci_low
    ci_factor = max(0, 1 - ci_width / 2.0)

    consistency = _float(metrics.get("consistency", 50)) / 100
    n_trades = _float(metrics.get("trades", 0))
    sample_factor = min(1, n_trades / 100)  # 100+ trades = full confidence

    score = (
        0.35 * confidence
        + 0.25 * ci_factor
        + 0.20 * consistency
        + 0.20 * sample_factor
    )
    return round(max(0, min(1, score)), 4)


def final_score(perf: float, proof: float) -> float:
    """Composite score blending performance and statistical proof."""
    return round(0.65 * perf + 0.35 * proof, 4)


# ---------------------------------------------------------------------------
# 6. Main pipeline
# ---------------------------------------------------------------------------

def run_validation(min_trades: int = 10) -> dict:
    """Run full walk-forward validation and scoring on all strategies."""
    log.info("Loading payload...")
    payload = _load_payload()

    log.info("Extracting strategy trades...")
    strat_trades = extract_strategy_trades(payload, min_trades=min_trades)
    log.info("Found %d strategies with %d+ trades", len(strat_trades), min_trades)

    results = []
    for strategy, trades in sorted(strat_trades.items()):
        pnls = [t["pnl_pct"] for t in trades]
        n = len(trades)

        # Basic metrics
        wins = sum(1 for p in pnls if p > 0.001)
        losses = sum(1 for p in pnls if p < -0.001)
        wr = wins / (wins + losses) * 100 if (wins + losses) else 0
        total_pnl = sum(pnls)
        avg_pnl = np.mean(pnls)
        win_pnl = sum(p for p in pnls if p > 0)
        loss_pnl = sum(abs(p) for p in pnls if p < 0)
        pf = win_pnl / loss_pnl if loss_pnl > 0 else 99.9
        sharpe = _sharpe(pnls)
        mdd = max_drawdown(pnls)
        p_val = ttest_pvalue(pnls)

        # Bootstrap CI
        ci_low, ci_high = bootstrap_sharpe_ci(pnls)

        # Walk-forward
        wf = walk_forward_validate(trades, train_size=max(10, n // 4), test_size=max(5, n // 8))

        # Source systems
        systems = sorted(set(t["source_system"] for t in trades))
        asset_classes = sorted(set(t["asset_class"] for t in trades))

        # Mercury 2 scores
        metrics = {
            "sharpe": sharpe,
            "win_rate": wr,
            "profit_factor": pf,
            "max_drawdown": mdd,
            "avg_pnl": avg_pnl,
            "p_value": p_val,
            "sharpe_ci_low": ci_low,
            "sharpe_ci_high": ci_high,
            "consistency": wf.get("consistency", 50),
            "trades": n,
        }
        ps = perf_score(metrics)
        prs = proof_score(metrics)
        fs = final_score(ps, prs)

        # Determine verdict
        if fs >= 0.70:
            verdict = "ELITE"
        elif fs >= 0.55:
            verdict = "STRONG"
        elif fs >= 0.40:
            verdict = "VIABLE"
        elif fs >= 0.25:
            verdict = "MARGINAL"
        else:
            verdict = "FAILING"

        results.append({
            "strategy": strategy,
            "trades": n,
            "wins": wins,
            "losses": losses,
            "win_rate": round(wr, 1),
            "total_pnl": round(total_pnl, 2),
            "avg_pnl": round(avg_pnl, 3),
            "profit_factor": round(min(pf, 99.9), 2),
            "sharpe": round(sharpe, 3),
            "max_drawdown": round(mdd, 2),
            "p_value": p_val,
            "sharpe_ci_low": ci_low,
            "sharpe_ci_high": ci_high,
            "sharpe_ci_significant": ci_low > 0,
            "source_systems": systems,
            "asset_classes": asset_classes,
            # Walk-forward
            "wf_folds": wf.get("folds", 0),
            "wf_oos_wr": wf.get("oos_wr"),
            "wf_oos_sharpe": wf.get("oos_sharpe"),
            "wf_decay": wf.get("decay"),
            "wf_consistency": wf.get("consistency"),
            "wf_worst_fold": wf.get("worst_fold_wr"),
            "wf_sharpe_cv": wf.get("sharpe_cv"),
            "wf_sharpe_stability": wf.get("sharpe_stability"),
            "wf_kelly_cv": wf.get("kelly_cv"),
            "wf_overfit_flag": wf.get("overfit_flag", False),
            # Mercury 2 scores
            "perf_score": ps,
            "proof_score": prs,
            "final_score": fs,
            "verdict": verdict,
        })

    # Sort by final_score descending
    results.sort(key=lambda x: x["final_score"], reverse=True)

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_strategies": len(results),
        "elite_count": sum(1 for r in results if r["verdict"] == "ELITE"),
        "strong_count": sum(1 for r in results if r["verdict"] == "STRONG"),
        "viable_count": sum(1 for r in results if r["verdict"] == "VIABLE"),
        "marginal_count": sum(1 for r in results if r["verdict"] == "MARGINAL"),
        "failing_count": sum(1 for r in results if r["verdict"] == "FAILING"),
        "strategies": results,
    }

    # Save
    out_path = ROOT / "alpha_engine" / "data" / "walkforward_results.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str)
    log.info("Saved %d strategies to %s", len(results), out_path)

    # Print summary
    print(f"\n{'='*80}")
    print(f"WALK-FORWARD VALIDATION + MERCURY 2 SCORING")
    print(f"{'='*80}")
    print(f"Strategies analyzed: {len(results)}")
    print(f"  ELITE:    {output['elite_count']}")
    print(f"  STRONG:   {output['strong_count']}")
    print(f"  VIABLE:   {output['viable_count']}")
    print(f"  MARGINAL: {output['marginal_count']}")
    print(f"  FAILING:  {output['failing_count']}")
    print(f"\nTop 15 by final_score:")
    print(f"{'Strategy':<45} {'Trades':>6} {'WR':>5} {'PF':>5} {'Sharpe':>7} {'P-val':>7} {'WF-OOS':>7} {'Final':>6} {'Verdict':<8}")
    for r in results[:15]:
        wf_oos = r.get('wf_oos_wr')
        wf_str = f"{wf_oos:>5.1f}%" if wf_oos is not None else "  N/A"
        print(f"{r['strategy'][:44]:<45} {r['trades']:>6} {r['win_rate']:>4.1f}% {r['profit_factor']:>5.2f} {r['sharpe']:>6.3f} {r['p_value']:>7.4f} {wf_str:>7} {r['final_score']:>6.4f} {r['verdict']:<8}")

    return output


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    run_validation(min_trades=10)


if __name__ == "__main__":
    main()
