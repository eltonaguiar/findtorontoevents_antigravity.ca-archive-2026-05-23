"""
Comprehensive Strategy Audit — All Kimi strategies vs baseline.
Tests every strategy with the same simulator and cost model for fair comparison.
"""

import sys
import json
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from baby_strategies.mfi_extreme_reversion import MfiExtremeReversionStrategy
from baby_strategies.cmo_extreme_reversion import CmoExtremeReversionStrategy
from baby_strategies.keltner_fresh_break_reversion import KeltnerFreshBreakReversionStrategy
from baby_strategies.aroon_oscillator_reversal import AroonOscillatorReversalStrategy
from baby_strategies.crypto_elders_ray_bear_power import CryptoEldersRayBearPowerStrategy
from baby_strategies.equity_rsi2_volume_confirmed import EquityRsi2VolumeConfirmedStrategy
from baby_strategies.price_sma_deviation_reversion import PriceSmaDeviationReversionStrategy
from baby_strategies.stochastic_slow_extreme_reversion import StochasticSlowExtremeReversionStrategy
from baby_strategies.trix_extreme_reversion import TrixExtremeReversionStrategy
from baby_strategies.daily_range_extreme_reversion import DailyRangeExtremeReversionStrategy

SYMBOLS = {
    "crypto": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD"],
    "equities": ["SPY", "QQQ", "AAPL", "MSFT", "NVDA", "AMZN", "META", "TSLA"],
    "forex": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
    "commodities": ["GC=F", "CL=F", "SI=F", "NG=F"],
}

COST_PER_SIDE = 0.001


def fetch_data(symbol, period="5y"):
    try:
        import yfinance as yf
        df = yf.download(symbol, period=period, auto_adjust=True, progress=False)
        if df.empty or len(df) < 220:
            return None
        return df
    except Exception:
        return None


def simulate_trades(signals, df):
    if not signals:
        return []
    close = df["Close"].astype(float).values.flatten()
    high = df["High"].astype(float).values.flatten()
    low = df["Low"].astype(float).values.flatten()

    trades = []
    for sig in signals:
        entry = sig["entry_price"]
        tp = sig["take_profit"]
        sl = sig["stop_loss"]
        max_hold = sig.get("max_hold_days", 10)
        bar_idx = sig["bar_index"]

        if bar_idx >= len(close) - 1:
            continue

        exit_price = None
        exit_reason = None
        for j in range(1, min(max_hold + 1, len(close) - bar_idx)):
            idx = bar_idx + j
            if low[idx] <= sl:
                exit_price = sl
                exit_reason = "SL"
                break
            if high[idx] >= tp:
                exit_price = tp
                exit_reason = "TP"
                break

        if exit_price is None:
            last_idx = min(bar_idx + max_hold, len(close) - 1)
            exit_price = float(close[last_idx])
            exit_reason = "TIME"

        gross_return = (exit_price - entry) / entry
        net_return = gross_return - (2 * COST_PER_SIDE)
        trades.append({
            "symbol": sig["symbol"],
            "return": net_return,
            "gross_return": gross_return,
            "reason": exit_reason,
        })
    return trades


def calculate_metrics(trades):
    if not trades:
        return {"total_trades": 0, "win_rate": 0, "profit_factor": 0, "sharpe": 0, "total_return": 0, "max_drawdown": 0}
    returns = [t["return"] for t in trades]
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r <= 0]
    total_return = np.prod([1 + r for r in returns]) - 1
    win_rate = len(wins) / len(returns)
    gross_profit = sum(wins) if wins else 0
    gross_loss = abs(sum(losses)) if losses else 1e-9
    profit_factor = gross_profit / gross_loss
    mean_ret = np.mean(returns)
    std_ret = np.std(returns)
    sharpe = (mean_ret / std_ret) * np.sqrt(252) if std_ret > 0 else 0
    equity = np.cumprod([1 + r for r in returns])
    peak = np.maximum.accumulate(equity)
    dd = (peak - equity) / peak
    max_dd = np.max(dd)
    return {
        "total_trades": len(trades),
        "win_rate": round(win_rate, 4),
        "profit_factor": round(profit_factor, 4),
        "sharpe": round(sharpe, 4),
        "total_return": round(total_return, 4),
        "max_drawdown": round(max_dd, 4),
    }


def run_strategy(name, strategy_class):
    print(f"\nTesting: {name}")
    all_trades = []
    symbol_count = 0
    for asset_class, symbols in SYMBOLS.items():
        for symbol in symbols:
            df = fetch_data(symbol)
            if df is None:
                continue
            strategy = strategy_class()
            signals = strategy.generate_signals(df, symbol=symbol)
            if signals:
                trades = simulate_trades(signals, df)
                if trades:
                    all_trades.extend(trades)
                    symbol_count += 1
    metrics = calculate_metrics(all_trades)
    metrics["symbols_with_trades"] = symbol_count
    print(f"  Trades: {metrics['total_trades']}, WR: {metrics['win_rate']:.1%}, PF: {metrics['profit_factor']:.2f}, Sharpe: {metrics['sharpe']:.2f}, Return: {metrics['total_return']:.1%}")
    return metrics


if __name__ == "__main__":
    strategies = [
        ("MfiExtremeReversion", MfiExtremeReversionStrategy),
        ("CmoExtremeReversion", CmoExtremeReversionStrategy),
        ("KeltnerFreshBreakReversion", KeltnerFreshBreakReversionStrategy),
        ("AroonOscillatorReversal", AroonOscillatorReversalStrategy),
        ("CryptoEldersRayBearPower", CryptoEldersRayBearPowerStrategy),
        ("EquityRsi2VolumeConfirmed", EquityRsi2VolumeConfirmedStrategy),
        ("PriceSmaDeviationReversion", PriceSmaDeviationReversionStrategy),
        ("StochasticSlowExtremeReversion", StochasticSlowExtremeReversionStrategy),
        ("TrixExtremeReversion", TrixExtremeReversionStrategy),
        ("DailyRangeExtremeReversion", DailyRangeExtremeReversionStrategy),
    ]

    results = {}
    for name, cls in strategies:
        results[name] = run_strategy(name, cls)

    with open("scripts/comprehensive_audit_results.json", "w") as f:
        json.dump(results, f, indent=2)

    print("\n" + "="*80)
    print("COMPREHENSIVE AUDIT RESULTS")
    print("="*80)
    print(f"{'Strategy':<35} {'Trades':>8} {'WR%':>8} {'PF':>8} {'Sharpe':>8} {'Return':>10}")
    print("-"*80)
    for name, m in sorted(results.items(), key=lambda x: x[1]["sharpe"], reverse=True):
        status = "PASS" if (m["total_trades"] >= 100 and m["win_rate"] >= 0.52 and m["profit_factor"] >= 1.2 and m["sharpe"] >= 1.0 and m["total_return"] > 0) else "FAIL"
        print(f"{name:<35} {m['total_trades']:>8} {m['win_rate']:>7.1%} {m['profit_factor']:>8.2f} {m['sharpe']:>8.2f} {m['total_return']:>9.1%} {status}")
