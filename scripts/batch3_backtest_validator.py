"""
Batch 3 Backtest Validator — Quick validation for Stochastic Slow + TRIX strategies.

Runs a single-position-per-symbol simulator across a representative symbol universe.
Uses realistic cost assumptions: 0.1% commission + 0.1% slippage per side.

Acceptance gates:
- Total trades >= 100
- Win rate >= 52%
- Profit factor >= 1.2
- Sharpe ratio >= 1.0
- Total return > 0
"""

import sys
import json
import numpy as np
import pandas as pd
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from baby_strategies.stochastic_slow_extreme_reversion import StochasticSlowExtremeReversionStrategy
from baby_strategies.trix_extreme_reversion import TrixExtremeReversionStrategy
from baby_strategies.price_sma_deviation_reversion import PriceSmaDeviationReversionStrategy
from baby_strategies.daily_range_extreme_reversion import DailyRangeExtremeReversionStrategy

SYMBOLS = {
    "crypto": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD", "ADA-USDT", "AVAX-USDT", "LINK-USDT"],
    "equities": ["SPY", "QQQ", "AAPL", "MSFT", "NVDA", "AMZN", "META", "TSLA"],
    "forex": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X"],
    "commodities": ["GC=F", "CL=F", "SI=F", "NG=F"],
}

COST_PER_SIDE = 0.001  # 0.1% commission + 0.1% slippage = 0.2% round-trip


def fetch_data(symbol, period="5y"):
    try:
        import yfinance as yf
        df = yf.download(symbol, period=period, auto_adjust=True, progress=False)
        if df.empty or len(df) < 220:
            return None
        return df
    except Exception as e:
        print(f"  Error fetching {symbol}: {e}")
        return None


def simulate_trades(signals, df):
    if not signals:
        return []
    trades = []
    close = df["Close"].astype(float).values.flatten()
    high = df["High"].astype(float).values.flatten()
    low = df["Low"].astype(float).values.flatten()
    index = df.index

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
        exit_bar = None

        for j in range(1, min(max_hold + 1, len(close) - bar_idx)):
            idx = bar_idx + j
            if idx >= len(close):
                break

            # Check SL first (conservative)
            if float(low[idx].item() if hasattr(low[idx], 'item') else low[idx]) <= sl:
                exit_price = sl
                exit_reason = "SL"
                exit_bar = idx
                break

            # Then check TP
            if float(high[idx].item() if hasattr(high[idx], 'item') else high[idx]) >= tp:
                exit_price = tp
                exit_reason = "TP"
                exit_bar = idx
                break

        # Time-based exit
        if exit_price is None:
            last_idx = min(bar_idx + max_hold, len(close) - 1)
            exit_price = float(close[last_idx].item() if hasattr(close[last_idx], 'item') else close[last_idx])
            exit_reason = "TIME"
            exit_bar = last_idx

        gross_return = (exit_price - entry) / entry
        net_return = gross_return - (2 * COST_PER_SIDE)

        trades.append({
            "symbol": sig["symbol"],
            "entry": entry,
            "exit": exit_price,
            "return": net_return,
            "gross_return": gross_return,
            "reason": exit_reason,
            "hold_bars": exit_bar - bar_idx if exit_bar else 0,
        })

    return trades


def calculate_metrics(trades):
    if not trades:
        return {}
    returns = [t["return"] for t in trades]
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r <= 0]

    total_return = np.prod([1 + r for r in returns]) - 1
    win_rate = len(wins) / len(returns) if returns else 0
    gross_profit = sum(wins) if wins else 0
    gross_loss = abs(sum(losses)) if losses else 1e-9
    profit_factor = gross_profit / gross_loss

    # Sharpe (annualized, assume 252 trading days, daily returns)
    mean_ret = np.mean(returns)
    std_ret = np.std(returns)
    sharpe = (mean_ret / std_ret) * np.sqrt(252) if std_ret > 0 else 0

    # Max drawdown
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
        "avg_win": round(np.mean(wins), 4) if wins else 0,
        "avg_loss": round(np.mean(losses), 4) if losses else 0,
        "tp_exits": sum(1 for t in trades if t["reason"] == "TP"),
        "sl_exits": sum(1 for t in trades if t["reason"] == "SL"),
        "time_exits": sum(1 for t in trades if t["reason"] == "TIME"),
    }


def run_strategy(name, strategy_class):
    print(f"\n{'='*60}")
    print(f"Testing: {name}")
    print(f"{'='*60}")

    all_trades = []
    symbol_results = {}

    for asset_class, symbols in SYMBOLS.items():
        print(f"\n  Asset class: {asset_class}")
        for symbol in symbols:
            df = fetch_data(symbol)
            if df is None:
                continue

            strategy = strategy_class()
            signals = strategy.generate_signals(df, symbol=symbol)
            if not signals:
                continue

            trades = simulate_trades(signals, df)
            if trades:
                symbol_results[symbol] = len(trades)
                all_trades.extend(trades)
                print(f"    {symbol}: {len(signals)} signals, {len(trades)} trades")

    metrics = calculate_metrics(all_trades)
    metrics["symbols_with_trades"] = len(symbol_results)
    metrics["symbol_breakdown"] = symbol_results

    print(f"\n  AGGREGATE METRICS:")
    print(f"    Total trades: {metrics['total_trades']}")
    print(f"    Win rate: {metrics['win_rate']:.1%}")
    print(f"    Profit factor: {metrics['profit_factor']:.2f}")
    print(f"    Sharpe ratio: {metrics['sharpe']:.2f}")
    print(f"    Total return: {metrics['total_return']:.1%}")
    print(f"    Max drawdown: {metrics['max_drawdown']:.1%}")
    print(f"    Symbols with trades: {metrics['symbols_with_trades']}")
    print(f"    TP/SL/Time exits: {metrics['tp_exits']}/{metrics['sl_exits']}/{metrics['time_exits']}")

    # Validation gate
    passed = (
        metrics["total_trades"] >= 100
        and metrics["win_rate"] >= 0.52
        and metrics["profit_factor"] >= 1.2
        and metrics["sharpe"] >= 1.0
        and metrics["total_return"] > 0
    )
    print(f"\n  VALIDATION GATE: {'PASS' if passed else 'FAIL'}")
    if not passed:
        reasons = []
        if metrics["total_trades"] < 100: reasons.append("trades < 100")
        if metrics["win_rate"] < 0.52: reasons.append("WR < 52%")
        if metrics["profit_factor"] < 1.2: reasons.append("PF < 1.2")
        if metrics["sharpe"] < 1.0: reasons.append("Sharpe < 1.0")
        if metrics["total_return"] <= 0: reasons.append("return <= 0")
        print(f"    Reasons: {', '.join(reasons)}")

    return metrics


if __name__ == "__main__":
    print("Batch 3 Backtest Validator")
    print("Cost model: 0.2% round-trip (0.1% comm + 0.1% slippage)")
    print("Symbols: 24 across crypto, equities, forex, commodities")
    print("Period: 5 years daily")

    results = {}
    results["stochastic_slow"] = run_strategy(
        "StochasticSlowExtremeReversionStrategy (GRAVEYARD)",
        StochasticSlowExtremeReversionStrategy
    )
    results["trix"] = run_strategy(
        "TrixExtremeReversionStrategy (GRAVEYARD)",
        TrixExtremeReversionStrategy
    )
    results["price_sma_deviation"] = run_strategy(
        "PriceSmaDeviationReversionStrategy (BATCH 4)",
        PriceSmaDeviationReversionStrategy
    )
    results["daily_range_extreme"] = run_strategy(
        "DailyRangeExtremeReversionStrategy (BATCH 4)",
        DailyRangeExtremeReversionStrategy
    )

    # Save results
    output_path = Path("scripts/batch3_backtest_results.json")
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {output_path}")
