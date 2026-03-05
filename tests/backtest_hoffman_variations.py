"""
Backtest all 8 Hoffman IRB variation strategies from baby_strategies/hoffman_variations.py.

Fetches 500 bars of 15-minute data from Binance for 5 symbols, walks through
each bar generating signals, and simulates TP/SL hit using future bars.

Run from repo root:
    python tests/backtest_hoffman_variations.py
"""

import sys
import os
import traceback

# Ensure repo root is on sys.path so baby_strategies is importable
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

try:
    import requests
except ImportError:
    print("ERROR: 'requests' not installed. Run: pip install requests")
    sys.exit(1)

from baby_strategies.hoffman_irb_ema_angle import Signal
from baby_strategies.hoffman_variations import (
    hoffman_adaptive_atr_signals,
    hoffman_kalman_trend_signals,
    hoffman_trailing_atr_signals,
    hoffman_momentum_tp_signals,
    hoffman_kelly_sized_signals,
    hoffman_htf_confluence_signals,
    hoffman_45_degree_relaxed_signals,
    hoffman_scalper_signals,
)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT"]

STRATEGIES = [
    ("hoffman_adaptive_atr_signals",       hoffman_adaptive_atr_signals,       20),
    ("hoffman_kalman_trend_signals",       hoffman_kalman_trend_signals,       20),
    ("hoffman_trailing_atr_signals",       hoffman_trailing_atr_signals,       20),
    ("hoffman_momentum_tp_signals",        hoffman_momentum_tp_signals,        20),
    ("hoffman_kelly_sized_signals",        hoffman_kelly_sized_signals,        20),
    ("hoffman_htf_confluence_signals",     hoffman_htf_confluence_signals,     20),
    ("hoffman_45_degree_relaxed_signals",  hoffman_45_degree_relaxed_signals,  20),
    ("hoffman_scalper_signals",            hoffman_scalper_signals,             5),
]

MIN_WARMUP = 200  # minimum bars before we start generating signals


# ---------------------------------------------------------------------------
# Data fetching
# ---------------------------------------------------------------------------

def fetch_binance_klines(symbol: str, interval: str = "15m", limit: int = 500) -> pd.DataFrame:
    """Fetch kline data from Binance public API."""
    url = (
        f"https://api.binance.com/api/v3/klines"
        f"?symbol={symbol}&interval={interval}&limit={limit}"
    )
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    rows = resp.json()
    df = pd.DataFrame(rows, columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "qav", "trades", "tbbav", "tbqav", "ignore",
    ])
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    return df


# ---------------------------------------------------------------------------
# Backtest engine
# ---------------------------------------------------------------------------

def simulate_trade(signal: Signal, future_highs: np.ndarray, future_lows: np.ndarray) -> str:
    """
    Check if TP or SL is hit first in the future bars.
    Returns 'win', 'loss', or 'timeout'.
    """
    tp = signal.take_profit
    sl = signal.stop_loss
    entry = signal.entry_price

    for j in range(len(future_highs)):
        hi = future_highs[j]
        lo = future_lows[j]

        if signal.direction == "BUY":
            # SL hit if low <= sl
            sl_hit = lo <= sl
            # TP hit if high >= tp
            tp_hit = hi >= tp
        else:  # SELL
            # SL hit if high >= sl
            sl_hit = hi >= sl
            # TP hit if low <= tp
            tp_hit = lo <= tp

        # If both hit on same bar, check which is closer to open of that bar
        if tp_hit and sl_hit:
            # Pessimistic: assume SL hit first
            return "loss"
        if tp_hit:
            return "win"
        if sl_hit:
            return "loss"

    return "timeout"


def calc_pnl_pct(signal: Signal, outcome: str) -> float:
    """Calculate PnL % for a trade outcome."""
    entry = signal.entry_price
    if entry == 0:
        return 0.0

    if outcome == "win":
        if signal.direction == "BUY":
            return (signal.take_profit - entry) / entry * 100
        else:
            return (entry - signal.take_profit) / entry * 100
    elif outcome == "loss":
        if signal.direction == "BUY":
            return (signal.stop_loss - entry) / entry * 100
        else:
            return (entry - signal.stop_loss) / entry * 100
    else:  # timeout
        return 0.0


def backtest_strategy(name: str, fn, lookahead: int, all_data: dict) -> dict:
    """
    Walk through all bars for all symbols, generate signals at each bar,
    and simulate TP/SL resolution.

    Returns a results dict.
    """
    wins = 0
    losses = 0
    timeouts = 0
    total_signals = 0
    pnl_list = []
    errors = []

    for symbol, df in all_data.items():
        n = len(df)
        highs = df["high"].values.astype(float)
        lows = df["low"].values.astype(float)

        for i in range(MIN_WARMUP, n - lookahead):
            # Feed bars [0..i] to the strategy
            window = df.iloc[: i + 1].copy()

            try:
                signals = fn(window, symbol)
            except Exception as e:
                errors.append(f"{symbol} bar {i}: {e}")
                if len(errors) <= 3:
                    traceback.print_exc()
                continue

            if not signals:
                continue

            # Simulate each signal using future bars [i+1 .. i+lookahead]
            future_hi = highs[i + 1: i + 1 + lookahead]
            future_lo = lows[i + 1: i + 1 + lookahead]

            for sig in signals:
                total_signals += 1
                outcome = simulate_trade(sig, future_hi, future_lo)
                pnl = calc_pnl_pct(sig, outcome)

                if outcome == "win":
                    wins += 1
                elif outcome == "loss":
                    losses += 1
                else:
                    timeouts += 1

                pnl_list.append(pnl)

    # Compute stats
    total_resolved = wins + losses
    wr = (wins / total_resolved * 100) if total_resolved > 0 else 0.0

    gross_profit = sum(p for p in pnl_list if p > 0)
    gross_loss = abs(sum(p for p in pnl_list if p < 0))
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else float("inf") if gross_profit > 0 else 0.0

    avg_pnl = (sum(pnl_list) / len(pnl_list)) if pnl_list else 0.0

    return {
        "name": name,
        "total_signals": total_signals,
        "wins": wins,
        "losses": losses,
        "timeouts": timeouts,
        "win_rate": wr,
        "profit_factor": profit_factor,
        "avg_pnl_pct": avg_pnl,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 80)
    print("  Hoffman IRB Variations Backtest")
    print("  500 bars x 15m | Symbols:", ", ".join(SYMBOLS))
    print("=" * 80)

    # Fetch data
    all_data = {}
    for sym in SYMBOLS:
        print(f"  Fetching {sym} ...", end=" ", flush=True)
        try:
            df = fetch_binance_klines(sym, "15m", 500)
            all_data[sym] = df
            print(f"{len(df)} bars OK")
        except Exception as e:
            print(f"FAILED: {e}")

    if not all_data:
        print("ERROR: No data fetched. Exiting.")
        sys.exit(1)

    print()

    # Run backtests
    results = []
    for name, fn, lookahead in STRATEGIES:
        print(f"  Backtesting {name} (lookahead={lookahead}) ...", end=" ", flush=True)
        try:
            res = backtest_strategy(name, fn, lookahead, all_data)
            results.append(res)
            print(f"signals={res['total_signals']} W={res['wins']} L={res['losses']} "
                  f"T/O={res['timeouts']} WR={res['win_rate']:.1f}%")
            if res["errors"]:
                print(f"    ** {len(res['errors'])} errors (first: {res['errors'][0]})")
        except Exception as e:
            print(f"ERROR: {e}")
            traceback.print_exc()
            results.append({
                "name": name,
                "total_signals": 0, "wins": 0, "losses": 0, "timeouts": 0,
                "win_rate": 0.0, "profit_factor": 0.0, "avg_pnl_pct": 0.0,
                "gross_profit": 0.0, "gross_loss": 0.0,
                "errors": [str(e)],
            })

    # Print summary table
    print()
    print("=" * 80)
    print("  RESULTS SUMMARY")
    print("=" * 80)
    print()

    hdr = f"{'Strategy':<40} {'Signals':>7} {'Wins':>5} {'Loss':>5} {'T/O':>5} {'WR%':>7} {'PF':>7} {'AvgPnL%':>9}"
    print(hdr)
    print("-" * len(hdr))

    for r in results:
        pf_str = f"{r['profit_factor']:.2f}" if r['profit_factor'] != float("inf") else "inf"
        print(
            f"{r['name']:<40} {r['total_signals']:>7} {r['wins']:>5} {r['losses']:>5} "
            f"{r['timeouts']:>5} {r['win_rate']:>6.1f}% {pf_str:>7} {r['avg_pnl_pct']:>8.4f}%"
        )

    print()

    # Print any strategies that had errors
    error_strategies = [r for r in results if r["errors"]]
    if error_strategies:
        print("STRATEGIES WITH ERRORS:")
        for r in error_strategies:
            print(f"  {r['name']}: {len(r['errors'])} error(s)")
            for e in r["errors"][:5]:
                print(f"    - {e}")
        print()

    # Best strategy
    resolved = [r for r in results if r["wins"] + r["losses"] > 0]
    if resolved:
        best = max(resolved, key=lambda r: r["win_rate"])
        print(f"  Best WR:  {best['name']} ({best['win_rate']:.1f}%)")
        best_pf = max(resolved, key=lambda r: r["profit_factor"] if r["profit_factor"] != float("inf") else 0)
        print(f"  Best PF:  {best_pf['name']} ({best_pf['profit_factor']:.2f})")
        best_pnl = max(resolved, key=lambda r: r["avg_pnl_pct"])
        print(f"  Best PnL: {best_pnl['name']} ({best_pnl['avg_pnl_pct']:.4f}%)")

    print()
    print("Done.")


if __name__ == "__main__":
    main()
