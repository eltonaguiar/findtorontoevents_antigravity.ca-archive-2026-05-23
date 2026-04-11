"""
Protocol-aligned futures baseline runner.

Runs:
- Cost-aware event backtest (micro futures supported via canonical mapping)
- Layer 2 split diagnostics (IS/OOS/Holdout)
- Layer 3 walk-forward (trade-level validator)
- Layer 4 statistical gates
- Layer 5 stationary block bootstrap Monte Carlo
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# Allow both module execution and direct script execution.
if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from alpha_engine.backtest.futures_event_backtester import (
    FuturesBacktestConfig,
    backtest_on_ohlcv,
    download_futures_ohlcv,
)
from alpha_engine.validation.monte_carlo import MonteCarloSimulator
from alpha_engine.validation.statistical_gates import run_all_gates
from alpha_engine.validation.walk_forward import TradeWalkForwardValidator


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "alpha_engine" / "data"


def _split_layer2_metrics(returns: pd.Series) -> dict[str, Any]:
    clean = returns.dropna().copy()
    n = len(clean)
    if n < 40:
        return {"error": "insufficient_returns_for_split", "n_returns": n}

    i1 = int(n * 0.70)
    i2 = int(n * 0.85)
    parts = {
        "is_70pct": clean.iloc[:i1],
        "oos_15pct": clean.iloc[i1:i2],
        "holdout_15pct": clean.iloc[i2:],
    }

    out: dict[str, Any] = {}
    for name, seg in parts.items():
        if len(seg) < 5:
            out[name] = {"n": len(seg), "error": "too_few_points"}
            continue
        std = float(seg.std())
        sharpe = float((seg.mean() / std) * np.sqrt(252)) if std > 0 else 0.0
        out[name] = {
            "n": int(len(seg)),
            "mean_return": float(seg.mean()),
            "sharpe": sharpe,
            "total_return": float((1.0 + seg).prod() - 1.0),
        }
    return out


def _build_trial_family(
    ohlcv: pd.DataFrame,
    symbol: str,
    cfg: FuturesBacktestConfig,
) -> dict[str, Any]:
    variants = [(10, 30), (12, 48), (15, 60), (20, 50), (30, 90)]
    trials: list[dict[str, Any]] = []
    p_values: list[float] = []
    for short_w, long_w in variants:
        bt = backtest_on_ohlcv(ohlcv, symbol=symbol, cfg=cfg, short_window=short_w, long_window=long_w)
        if bt.get("error"):
            continue
        daily_returns = bt["daily_returns"]
        if isinstance(daily_returns, pd.Series):
            r = daily_returns.dropna()
        else:
            r = pd.Series(daily_returns).dropna()
        if len(r) < 20:
            continue
        gates = run_all_gates(
            strategy_returns=r.tolist(),
            num_trials=max(len(variants), 1),
            p_value=0.5,
            p_values_family=[0.5],
            annualization_factor=252,
        )
        nw_p = float(gates["gates"]["newey_west"]["p_value"])
        p_values.append(nw_p)
        trials.append(
            {
                "short_window": short_w,
                "long_window": long_w,
                "n_trades": int(bt["summary"]["n_trades"]),
                "sharpe": float(bt["summary"]["sharpe"]),
                "total_return_pct": float(bt["summary"]["total_return_pct"]),
                "newey_west_p": nw_p,
            }
        )
    return {"trials": trials, "p_values": p_values}


def run_symbol_baseline(
    symbol: str,
    start: str,
    end: str,
    n_monte_carlo: int,
    risk_pct: float,
    tp_atr: float,
    sl_atr: float,
) -> dict[str, Any]:
    cfg = FuturesBacktestConfig(
        risk_pct=risk_pct,
        tp_atr_mult=tp_atr,
        sl_atr_mult=sl_atr,
    )
    ohlcv = download_futures_ohlcv(symbol=symbol, start=start, end=end, interval="1d")
    if ohlcv is None or ohlcv.empty:
        return {"symbol": symbol, "error": "no_data"}

    base = backtest_on_ohlcv(ohlcv, symbol=symbol, cfg=cfg, short_window=20, long_window=50)
    if base.get("error"):
        return {"symbol": symbol, "error": base["error"]}

    daily_returns = base["daily_returns"]
    if not isinstance(daily_returns, pd.Series):
        daily_returns = pd.Series(daily_returns)
    daily_returns = daily_returns.dropna()

    trial_family = _build_trial_family(ohlcv=ohlcv, symbol=symbol, cfg=cfg)
    family_pvals = trial_family.get("p_values", [])
    if not family_pvals:
        family_pvals = [0.5]

    gates = run_all_gates(
        strategy_returns=daily_returns.tolist(),
        num_trials=max(len(trial_family.get("trials", [])), 1),
        p_value=float(family_pvals[0]),
        p_values_family=family_pvals,
        annualization_factor=252,
        fdr_alpha=0.05,
        nw_significance=0.05,
        dsr_threshold=0.95,
        power_threshold=0.80,
    )

    mc = MonteCarloSimulator(n_simulations=n_monte_carlo, random_seed=42).stationary_block_bootstrap(
        daily_returns,
        avg_block_size=20,
        n_sims=n_monte_carlo,
    )

    trades = base.get("trades", [])
    for t in trades:
        t["asset_class"] = "futures"
    wf = TradeWalkForwardValidator(asset_class="futures", min_trades=5, step_months=1).validate(
        trades=trades,
        strategy_name=f"futures_ma_{symbol}",
    )

    return {
        "symbol": symbol,
        "summary": base["summary"],
        "layer2_split": _split_layer2_metrics(daily_returns),
        "layer3_walk_forward": {
            "overall_passed": bool(wf.overall_passed),
            "avg_is_sharpe": float(wf.avg_is_sharpe),
            "avg_oos_sharpe": float(wf.avg_oos_sharpe),
            "avg_sharpe_decay_pct": float(wf.avg_sharpe_decay_pct),
            "pct_windows_passed": float(wf.pct_windows_passed),
            "summary": wf.summary,
            "n_windows": int(len(wf.windows)),
        },
        "layer4_statistical_gates": gates,
        "layer5_monte_carlo": mc,
        "trial_family": trial_family,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run protocol-aligned futures baseline validation.")
    parser.add_argument(
        "--symbols",
        type=str,
        default="MES=F,MNQ=F",
        help="Comma-separated futures symbols (micro and/or standard).",
    )
    parser.add_argument("--start", type=str, default="2015-01-01")
    parser.add_argument("--end", type=str, default="2024-12-31")
    parser.add_argument("--mc-sims", type=int, default=2000)
    parser.add_argument("--risk-pct", type=float, default=0.01)
    parser.add_argument("--tp-atr", type=float, default=2.0)
    parser.add_argument("--sl-atr", type=float, default=1.0)
    parser.add_argument(
        "--output",
        type=str,
        default=str(DATA_DIR / "futures_protocol_baseline.json"),
    )
    args = parser.parse_args()

    symbols = [s.strip().upper() for s in str(args.symbols).split(",") if s.strip()]
    results = []
    for symbol in symbols:
        results.append(
            run_symbol_baseline(
                symbol=symbol,
                start=args.start,
                end=args.end,
                n_monte_carlo=args.mc_sims,
                risk_pct=args.risk_pct,
                tp_atr=args.tp_atr,
                sl_atr=args.sl_atr,
            )
        )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "protocol_reference": "TESTING_PROTOCOL.MD",
        "symbols": symbols,
        "results": results,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    print(json.dumps({"output": str(out_path), "symbols": symbols, "count": len(results)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
