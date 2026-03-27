"""
Master Backtest Runner - 8 Scalp Strategies
============================================

Backtests all 8 scalp strategies on synthetic March 24-26 data:
1. Volume-Weighted Microstructure Scalper
2. Multi-Timeframe Confluence Scalper
3. Adaptive Volatility Regime Filter
4. Ensemble Weighted Signal Combiner
5. Momentum Exhaustion Reversal Scalper
6. Session/Timing Filtered Breakout
7. Price Action Pattern Recognition
8. Dynamic Trailing Stop + Quick Scalp

Generates comparative results in JSON and CSV.
"""

import numpy as np
import pandas as pd
import json
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict

# Add parent dirs to path
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
for p in [str(SCRIPT_DIR), str(PROJECT_ROOT)]:
    if p not in sys.path:
        sys.path.insert(0, p)

# Import all 8 scalp strategies
import scalp_volume_microstructure as strat1
import scalp_mtf_confluence as strat2
import scalp_adaptive_vol_regime as strat3
import scalp_ensemble_signal_combiner as strat4
import scalp_momentum_exhaustion_reversal as strat5
import scalp_session_timing_breakout as strat6
import scalp_price_action_pattern as strat7
import scalp_dynamic_trailing_stop as strat8

ALL_STRATEGIES = [
    (strat1, "Volume Microstructure"),
    (strat2, "MTF Confluence"),
    (strat3, "Adaptive Vol Regime"),
    (strat4, "Ensemble Signal Combiner"),
    (strat5, "Momentum Exhaustion Reversal"),
    (strat6, "Session Timing Breakout"),
    (strat7, "Price Action Pattern"),
    (strat8, "Dynamic Trailing Stop"),
]


def generate_crypto_data(
    n_bars: int = 4320,  # 3 days of 1-min bars
    seed: int = 2026,
    start_date: str = "2026-03-24",
) -> pd.DataFrame:
    """Generate realistic synthetic 1-min crypto OHLCV data for March 24-26."""
    np.random.seed(seed)
    base_price = 87000  # BTC ~87k area

    # Regime-based returns for realistic price action
    returns = []
    regime = 0
    regime_duration = 0

    for i in range(n_bars):
        if regime_duration <= 0:
            regime = np.random.choice([0, 1, 2, 3], p=[0.45, 0.20, 0.20, 0.15])
            regime_duration = np.random.randint(30, 120)  # 30 min to 2 hr regimes
        regime_duration -= 1

        # Regime parameters (1-min scale)
        if regime == 0:  # Range/chop
            drift, vol = 0.0, 0.002
        elif regime == 1:  # Uptrend
            drift, vol = 0.0003, 0.0025
        elif regime == 2:  # Downtrend
            drift, vol = -0.0002, 0.003
        else:  # High volatility (news/liquidation)
            drift, vol = 0.0, 0.006

        ret = np.random.normal(drift, vol)
        returns.append(ret)

    returns = np.array(returns)
    prices = base_price * np.exp(np.cumsum(returns))
    n = len(prices)

    # Generate OHLCV
    daily_range = np.abs(returns) + np.random.exponential(0.001, n)
    dates = pd.date_range(start=start_date, periods=n, freq="1min")

    open_prices = prices * (1 + np.random.normal(0, 0.0005, n))
    high_prices = prices * (1 + daily_range * np.random.uniform(0.3, 0.8, n))
    low_prices = prices * (1 - daily_range * np.random.uniform(0.3, 0.8, n))

    # Volume with session patterns (higher during London/US)
    base_vol = np.random.lognormal(10, 0.5, n)
    hours = dates.hour
    # Boost volume during active sessions
    session_mult = np.where(
        ((hours >= 7) & (hours <= 10)) | ((hours >= 13) & (hours <= 16)),
        1.8,
        np.where((hours >= 0) & (hours <= 6), 0.6, 1.0),
    )
    volume = base_vol * session_mult

    df = pd.DataFrame(
        {
            "open": open_prices,
            "high": high_prices,
            "low": low_prices,
            "close": prices,
            "volume": volume,
        },
        index=dates,
    )
    # Ensure OHLC consistency
    df["high"] = df[["high", "open", "close"]].max(axis=1) * 1.0001
    df["low"] = df[["low", "open", "close"]].min(axis=1) * 0.9999

    return df


def backtest_strategy(
    strategy_module,
    data: pd.DataFrame,
    symbol: str = "BTCUSDT",
    initial_capital: float = 10000,
    fee_rate: float = 0.001,
    slippage: float = 0.0005,
) -> Dict:
    """
    Walk-forward backtest: slide a window through data, generate signals,
    simulate trades with TP/SL resolution.
    """
    trades = []
    equity = initial_capital
    position = None  # {"direction", "entry_price", "tp", "sl", "entry_bar", "size"}
    equity_curve = []
    lookback = 120  # bars of history for indicator computation

    for bar_idx in range(lookback, len(data)):
        window = data.iloc[max(0, bar_idx - lookback) : bar_idx + 1]
        current = data.iloc[bar_idx]
        price = current["close"]
        high = current["high"]
        low = current["low"]

        # Check if existing position hits TP/SL
        if position is not None:
            hit_tp = False
            hit_sl = False

            if position["direction"] == "BUY":
                if low <= position["sl"]:
                    hit_sl = True
                    exit_price = position["sl"]
                elif high >= position["tp"]:
                    hit_tp = True
                    exit_price = position["tp"]
            else:  # SELL
                if high >= position["sl"]:
                    hit_sl = True
                    exit_price = position["sl"]
                elif low <= position["tp"]:
                    hit_tp = True
                    exit_price = position["tp"]

            # Max hold: 12 bars
            max_hold = bar_idx - position["entry_bar"] >= 12

            if hit_tp or hit_sl or max_hold:
                if max_hold and not (hit_tp or hit_sl):
                    exit_price = price

                # Calculate PnL
                if position["direction"] == "BUY":
                    pnl_pct = (exit_price - position["entry_price"]) / position["entry_price"]
                else:
                    pnl_pct = (position["entry_price"] - exit_price) / position["entry_price"]

                pnl_pct -= fee_rate * 2  # entry + exit fees
                pnl_pct -= slippage * 2  # entry + exit slippage

                trade_pnl = position["size"] * pnl_pct
                equity += trade_pnl

                trades.append({
                    "direction": position["direction"],
                    "entry_price": position["entry_price"],
                    "exit_price": round(exit_price, 2),
                    "pnl_pct": round(pnl_pct * 100, 4),
                    "pnl_usd": round(trade_pnl, 2),
                    "bars_held": bar_idx - position["entry_bar"],
                    "result": "TP" if hit_tp else ("SL" if hit_sl else "TIMEOUT"),
                })
                position = None

        # Generate new signals if flat
        if position is None:
            try:
                sigs = strategy_module.generate_signals(window, symbol)
            except Exception:
                sigs = []

            if sigs:
                sig = sigs[0]  # take first signal
                size = equity * 0.02  # risk 2% per trade
                position = {
                    "direction": sig.direction,
                    "entry_price": sig.entry_price,
                    "tp": sig.take_profit,
                    "sl": sig.stop_loss,
                    "entry_bar": bar_idx,
                    "size": size,
                }

        equity_curve.append(equity)

    # Close any open position at last bar price
    if position is not None:
        last_price = data.iloc[-1]["close"]
        if position["direction"] == "BUY":
            pnl_pct = (last_price - position["entry_price"]) / position["entry_price"]
        else:
            pnl_pct = (position["entry_price"] - last_price) / position["entry_price"]
        pnl_pct -= fee_rate * 2 + slippage * 2
        trade_pnl = position["size"] * pnl_pct
        equity += trade_pnl
        trades.append({
            "direction": position["direction"],
            "entry_price": position["entry_price"],
            "exit_price": round(last_price, 2),
            "pnl_pct": round(pnl_pct * 100, 4),
            "pnl_usd": round(trade_pnl, 2),
            "bars_held": len(data) - 1 - position["entry_bar"],
            "result": "OPEN_CLOSE",
        })
        equity_curve.append(equity)

    return _compute_stats(trades, equity_curve, initial_capital)


def _compute_stats(trades: List[Dict], equity_curve: List[float], initial_capital: float) -> Dict:
    """Compute performance statistics from trade list."""
    if not trades:
        return {
            "total_trades": 0,
            "win_rate": 0,
            "total_return_pct": 0,
            "profit_factor": 0,
            "max_drawdown_pct": 0,
            "avg_pnl_pct": 0,
            "avg_win_pct": 0,
            "avg_loss_pct": 0,
            "sharpe": 0,
            "best_trade_pct": 0,
            "worst_trade_pct": 0,
            "avg_bars_held": 0,
            "tp_hits": 0,
            "sl_hits": 0,
            "timeouts": 0,
            "long_trades": 0,
            "short_trades": 0,
            "final_equity": initial_capital,
            "trades": [],
        }

    pnls = [t["pnl_pct"] for t in trades]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]

    # Drawdown from equity curve
    eq = np.array(equity_curve) if equity_curve else np.array([initial_capital])
    peak = np.maximum.accumulate(eq)
    drawdown = (peak - eq) / (peak + 1e-10) * 100

    # Sharpe (annualized from per-trade returns, assuming ~100 trades/month)
    pnl_arr = np.array(pnls)
    sharpe = (pnl_arr.mean() / (pnl_arr.std() + 1e-10)) * np.sqrt(252) if len(pnls) > 1 else 0

    gross_profit = sum(wins) if wins else 0
    gross_loss = abs(sum(losses)) if losses else 0.001

    return {
        "total_trades": len(trades),
        "win_rate": round(len(wins) / len(trades) * 100, 1),
        "total_return_pct": round((eq[-1] - initial_capital) / initial_capital * 100, 2),
        "profit_factor": round(gross_profit / gross_loss, 2),
        "max_drawdown_pct": round(drawdown.max(), 2),
        "avg_pnl_pct": round(np.mean(pnls), 4),
        "avg_win_pct": round(np.mean(wins), 4) if wins else 0,
        "avg_loss_pct": round(np.mean(losses), 4) if losses else 0,
        "sharpe": round(sharpe, 2),
        "best_trade_pct": round(max(pnls), 4),
        "worst_trade_pct": round(min(pnls), 4),
        "avg_bars_held": round(np.mean([t["bars_held"] for t in trades]), 1),
        "tp_hits": sum(1 for t in trades if t["result"] == "TP"),
        "sl_hits": sum(1 for t in trades if t["result"] == "SL"),
        "timeouts": sum(1 for t in trades if t["result"] == "TIMEOUT"),
        "long_trades": sum(1 for t in trades if t["direction"] == "BUY"),
        "short_trades": sum(1 for t in trades if t["direction"] == "SELL"),
        "final_equity": round(eq[-1], 2),
        "trades": trades,
    }


def print_results(name: str, stats: Dict):
    """Print formatted results for one strategy."""
    print(f"\n{'='*60}")
    print(f"  {name}")
    print(f"{'='*60}")
    print(f"  Trades: {stats['total_trades']:>6}  |  Win Rate: {stats['win_rate']:>6.1f}%")
    print(f"  Return: {stats['total_return_pct']:>6.2f}% |  P/F:      {stats['profit_factor']:>6.2f}")
    print(f"  MaxDD:  {stats['max_drawdown_pct']:>6.2f}% |  Sharpe:   {stats['sharpe']:>6.2f}")
    print(f"  AvgPnL: {stats['avg_pnl_pct']:>6.4f}% |  AvgBars:  {stats['avg_bars_held']:>6.1f}")
    print(f"  AvgWin: {stats['avg_win_pct']:>6.4f}% |  AvgLoss:  {stats['avg_loss_pct']:>6.4f}%")
    print(f"  Best:   {stats['best_trade_pct']:>6.4f}% |  Worst:    {stats['worst_trade_pct']:>6.4f}%")
    print(f"  TP: {stats['tp_hits']}  SL: {stats['sl_hits']}  Timeout: {stats['timeouts']}")
    print(f"  Longs: {stats['long_trades']}  Shorts: {stats['short_trades']}")
    print(f"  Final Equity: ${stats['final_equity']:,.2f}")


def print_comparison_table(all_results: List[tuple]):
    """Print side-by-side comparison ranked by return."""
    print(f"\n\n{'#'*70}")
    print(f"  SCALP STRATEGY COMPARISON — March 24-26, 2026 (Synthetic)")
    print(f"{'#'*70}")

    # Sort by total return
    ranked = sorted(all_results, key=lambda x: x[1]["total_return_pct"], reverse=True)

    header = f"{'Rank':<5} {'Strategy':<30} {'Trades':>6} {'WR%':>6} {'Ret%':>8} {'PF':>6} {'DD%':>7} {'Sharpe':>7}"
    print(f"\n{header}")
    print("-" * len(header))

    for rank, (name, stats) in enumerate(ranked, 1):
        print(
            f"{rank:<5} {name:<30} {stats['total_trades']:>6} "
            f"{stats['win_rate']:>5.1f}% {stats['total_return_pct']:>7.2f}% "
            f"{stats['profit_factor']:>5.2f} {stats['max_drawdown_pct']:>6.2f}% "
            f"{stats['sharpe']:>6.2f}"
        )

    print(f"\n  Legend: WR=Win Rate, Ret=Total Return, PF=Profit Factor, DD=Max Drawdown")


def main():
    print("=" * 70)
    print("  MASTER SCALP BACKTEST RUNNER")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # Generate data
    print("\nGenerating 3 days of synthetic 1-min BTC data (Mar 24-26)...")
    data = generate_crypto_data(n_bars=4320, seed=2026, start_date="2026-03-24")
    print(f"  Bars: {len(data)}, Range: {data.index[0]} -> {data.index[-1]}")
    print(f"  Price: ${data['close'].iloc[0]:,.0f} -> ${data['close'].iloc[-1]:,.0f}")

    # Run all strategies
    all_results = []
    for strat_module, name in ALL_STRATEGIES:
        print(f"\nBacktesting: {name}...")
        try:
            stats = backtest_strategy(strat_module, data, symbol="BTCUSDT")
            all_results.append((name, stats))
            print_results(name, stats)
        except Exception as e:
            print(f"  ERROR: {e}")
            import traceback
            traceback.print_exc()

    # Comparison table
    print_comparison_table(all_results)

    # Save results
    output_dir = SCRIPT_DIR / "data"
    output_dir.mkdir(exist_ok=True)

    # JSON (without individual trades for brevity)
    json_results = {}
    for name, stats in all_results:
        summary = {k: v for k, v in stats.items() if k != "trades"}
        summary["sample_trades"] = stats["trades"][:5]  # first 5 trades only
        json_results[name] = summary

    json_path = output_dir / "scalp_backtest_results.json"
    with open(json_path, "w") as f:
        json.dump(json_results, f, indent=2, default=str)
    print(f"\nResults saved: {json_path}")

    # CSV
    csv_rows = []
    for name, stats in all_results:
        row = {k: v for k, v in stats.items() if k != "trades"}
        row["strategy"] = name
        csv_rows.append(row)

    csv_df = pd.DataFrame(csv_rows)
    cols = ["strategy"] + [c for c in csv_df.columns if c != "strategy"]
    csv_df = csv_df[cols]
    csv_path = output_dir / "scalp_backtest_results.csv"
    csv_df.to_csv(csv_path, index=False)
    print(f"CSV saved: {csv_path}")

    return all_results


if __name__ == "__main__":
    main()
