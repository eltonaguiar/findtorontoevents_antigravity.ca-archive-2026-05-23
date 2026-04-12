#!/usr/bin/env python3
"""
Backtest new incubator rehab/scarcity strategies with TESTING_PROTOCOL splits.

Implements:
- IS/OOS/Holdout split: 70% / 15% / 15%
- Profit factor + win rate + trade count metrics
- Monte Carlo significance via alpha_engine.monte_carlo.MonteCarloValidator
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import random

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alpha_engine import incubator_strategies as inc
from alpha_engine.monte_carlo import MonteCarloValidator

TARGET_STRATEGIES = [
    "williams_r_sma_expansion_v2",
    "macd_crossover_inverse_regime_v1",
    "volume_spike_exhaustion_reversal_v1",
]

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "AVAXUSDT", "LINKUSDT"]
INTERVAL = "4h"
KLINE_LIMIT = 500
MAX_HOLD_BARS = 10
OUT_PATH = Path("battleground/data/mimo_strategy_backtest_report.json")


@dataclass
class Trade:
    strategy: str
    symbol: str
    direction: str
    entry_idx: int
    exit_idx: int
    pnl_pct: float
    exit_reason: str


def _profit_factor(pnls: List[float]) -> float:
    gross_profit = sum(p for p in pnls if p > 0)
    gross_loss = -sum(p for p in pnls if p < 0)
    if gross_loss <= 1e-12:
        return 0.0 if gross_profit <= 1e-12 else 99.0
    return gross_profit / gross_loss


def _stats(trades: List[Trade]) -> Dict[str, float]:
    if not trades:
        return {
            "trades": 0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
            "avg_pnl_pct": 0.0,
            "total_pnl_pct": 0.0,
        }
    pnls = [t.pnl_pct for t in trades]
    wins = sum(1 for p in pnls if p > 0)
    return {
        "trades": len(trades),
        "win_rate": wins / len(trades),
        "profit_factor": _profit_factor(pnls),
        "avg_pnl_pct": sum(pnls) / len(pnls),
        "total_pnl_pct": sum(pnls),
    }


def _split_stats(trades: List[Trade], n_bars: int) -> Dict[str, Dict[str, float]]:
    is_cut = int(0.70 * n_bars)
    oos_cut = int(0.85 * n_bars)
    is_trades = [t for t in trades if t.entry_idx < is_cut]
    oos_trades = [t for t in trades if is_cut <= t.entry_idx < oos_cut]
    holdout_trades = [t for t in trades if t.entry_idx >= oos_cut]
    return {
        "is_70": _stats(is_trades),
        "oos_15": _stats(oos_trades),
        "holdout_15": _stats(holdout_trades),
    }


def _bootstrap_monte_carlo(pnls_pct: List[float], sims: int = 5000) -> Dict[str, float]:
    if len(pnls_pct) < 5:
        return {
            "simulations": sims,
            "n_trades": len(pnls_pct),
            "total_return_mean_pct": 0.0,
            "total_return_p5_pct": 0.0,
            "total_return_p95_pct": 0.0,
            "probability_positive_return": 0.0,
            "p_value_vs_zero_edge": 1.0,
            "verdict": "INSUFFICIENT_DATA",
        }
    rng = random.Random(42)
    n = len(pnls_pct)
    sampled_returns: List[float] = []
    positive = 0
    for _ in range(sims):
        sample = [pnls_pct[rng.randrange(n)] / 100.0 for _ in range(n)]
        equity = 1.0
        for r in sample:
            equity *= (1.0 + r)
        total_return = (equity - 1.0) * 100.0
        sampled_returns.append(total_return)
        if total_return > 0:
            positive += 1
    sampled_returns.sort()
    p5 = sampled_returns[int(0.05 * (sims - 1))]
    p95 = sampled_returns[int(0.95 * (sims - 1))]
    p_positive = positive / sims
    p_value = 1.0 - p_positive
    verdict = "LIKELY_VALID" if p_value < 0.05 else "INCONCLUSIVE"
    return {
        "simulations": sims,
        "n_trades": n,
        "total_return_mean_pct": sum(sampled_returns) / len(sampled_returns),
        "total_return_p5_pct": p5,
        "total_return_p95_pct": p95,
        "probability_positive_return": p_positive,
        "p_value_vs_zero_edge": p_value,
        "verdict": verdict,
    }


def _simulate_strategy(
    evaluator: Callable[[Dict[str, List[float]], str, float, float], Optional[Dict[str, Any]]],
    strategy_name: str,
    symbol: str,
    ohlcv: Dict[str, List[float]],
) -> List[Trade]:
    closes = ohlcv["close"]
    highs = ohlcv["high"]
    lows = ohlcv["low"]
    opens = ohlcv["open"]
    n = len(closes)
    trades: List[Trade] = []
    in_pos = False
    pos: Dict[str, Any] = {}

    start_idx = 60
    for i in range(start_idx, n - 1):
        if in_pos:
            direction = pos["direction"]
            tp = pos["tp"]
            sl = pos["sl"]
            entry_price = pos["entry_price"]
            entry_idx = pos["entry_idx"]
            bars_held = i - entry_idx
            hit_tp = highs[i] >= tp if direction == "LONG" else lows[i] <= tp
            hit_sl = lows[i] <= sl if direction == "LONG" else highs[i] >= sl
            exit_reason = None
            exit_price = closes[i]

            if hit_tp and hit_sl:
                # Conservative tie-breaker for intrabar ambiguity.
                exit_reason = "SL_HIT"
                exit_price = sl
            elif hit_sl:
                exit_reason = "SL_HIT"
                exit_price = sl
            elif hit_tp:
                exit_reason = "TP_HIT"
                exit_price = tp
            elif bars_held >= MAX_HOLD_BARS:
                exit_reason = "EXPIRED"
                exit_price = closes[i]

            if exit_reason:
                signed = (exit_price / entry_price - 1.0) * (1 if direction == "LONG" else -1)
                trades.append(
                    Trade(
                        strategy=strategy_name,
                        symbol=symbol,
                        direction=direction,
                        entry_idx=entry_idx,
                        exit_idx=i,
                        pnl_pct=signed * 100.0,
                        exit_reason=exit_reason,
                    )
                )
                in_pos = False
                pos = {}
            continue

        sliced = {
            "open": opens[: i + 1],
            "high": highs[: i + 1],
            "low": lows[: i + 1],
            "close": closes[: i + 1],
            "volume": ohlcv["volume"][: i + 1],
        }
        price = closes[i]
        atr_val = inc._atr(sliced["high"], sliced["low"], sliced["close"], 14)
        signal = evaluator(sliced, symbol, price, atr_val)
        if not signal or signal.get("strategy") != strategy_name:
            continue

        next_open = opens[i + 1]
        sig_entry = float(signal["entry_price"])
        sig_tp = float(signal["take_profit"])
        sig_sl = float(signal["stop_loss"])
        direction = signal["direction"]
        tp_delta = (sig_tp - sig_entry) / sig_entry if sig_entry > 0 else 0.0
        sl_delta = (sig_sl - sig_entry) / sig_entry if sig_entry > 0 else 0.0
        tp = next_open * (1.0 + tp_delta)
        sl = next_open * (1.0 + sl_delta)

        in_pos = True
        pos = {
            "direction": direction,
            "entry_price": next_open,
            "entry_idx": i + 1,
            "tp": tp,
            "sl": sl,
        }

    return trades


def run() -> Dict[str, Any]:
    evaluators = {fn.__name__: fn for fn in inc._EVALUATORS if fn.__name__ in TARGET_STRATEGIES}
    results: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "protocol_alignment": {
            "is_oos_holdout_split": "70/15/15",
            "monte_carlo_simulations": 3000,
            "max_hold_bars": MAX_HOLD_BARS,
            "interval": INTERVAL,
            "symbols": SYMBOLS,
        },
        "strategies": {},
    }

    mc = MonteCarloValidator(n_simulations=3000, confidence_level=0.95)

    for strategy_name, evaluator in evaluators.items():
        strat_trades: List[Trade] = []
        bars_used = 0
        symbol_breakdown = {}
        for symbol in SYMBOLS:
            klines = inc._fetch_klines(symbol, interval=INTERVAL, limit=KLINE_LIMIT)
            if not klines:
                continue
            ohlcv = inc._parse_ohlcv(klines)
            bars_used = max(bars_used, len(ohlcv["close"]))
            trades = _simulate_strategy(evaluator, strategy_name, symbol, ohlcv)
            strat_trades.extend(trades)
            symbol_breakdown[symbol] = _stats(trades)

        closed_for_mc = [{"strategy": strategy_name, "pnl_pct": t.pnl_pct / 100.0} for t in strat_trades]
        mc_result = mc.validate_strategy(closed_for_mc, strategy_name=strategy_name)
        bootstrap_mc = _bootstrap_monte_carlo([t.pnl_pct for t in strat_trades], sims=5000)

        results["strategies"][strategy_name] = {
            "overall": _stats(strat_trades),
            "split_metrics": _split_stats(strat_trades, bars_used) if bars_used else {},
            "symbol_breakdown": symbol_breakdown,
            "monte_carlo": mc_result,
            "bootstrap_monte_carlo": bootstrap_mc,
        }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2))
