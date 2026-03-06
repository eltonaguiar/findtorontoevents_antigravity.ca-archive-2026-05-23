"""Backtest all 6 TV Discovery strategies on historical Binance data.

Fetches real OHLCV from Binance public API (no auth needed), runs each strategy,
and reports signal quality metrics.

Two modes:
  1. FULL MODE: Use entire 1000-bar dataset, evaluate signals from sliding windows
     against future bars for TP/SL outcome tracking.
  2. RELAXED MODE: Run each strategy on full dataset to count total signals generated
     across all sliding positions (diagnostic for signal frequency).

Usage:
    python incubator/agents/claude_code_01/backtest_tv_discovery.py
"""
import json
import time
import urllib.request
from datetime import datetime, timedelta

# -- Binance OHLCV fetcher (no auth, public API) --

def fetch_binance_ohlcv(symbol: str, interval: str = "4h", limit: int = 1000):
    """Fetch historical klines from Binance public API."""
    url = (
        f"https://api.binance.com/api/v3/klines"
        f"?symbol={symbol}&interval={interval}&limit={limit}"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        return data  # List of [ts, O, H, L, C, V, ...]
    except Exception as e:
        print(f"  [WARN] Failed to fetch {symbol}: {e}")
        return []


def klines_to_lists(klines):
    """Convert Binance klines to (opens, highs, lows, closes, volumes) lists."""
    opens = [float(k[1]) for k in klines]
    highs = [float(k[2]) for k in klines]
    lows = [float(k[3]) for k in klines]
    closes = [float(k[4]) for k in klines]
    volumes = [float(k[5]) for k in klines]
    return opens, highs, lows, closes, volumes


# -- Strategy runner (imports from incubator) --

def run_incubator_backtest():
    """Run backtest on all 6 TV Discovery strategies using full dataset + relaxed mode."""
    import sys
    import os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

    try:
        import pandas as pd
        import numpy as np
    except ImportError:
        print("ERROR: pandas/numpy required for incubator strategies. Install with: pip install pandas numpy")
        return

    from incubator.agents.claude_code_01.crypto_supertrend_ai_adaptive_v1 import SuperTrendAIAdaptiveStrategy
    from incubator.agents.claude_code_01.crypto_vcp_minervini_breakout_v1 import VCPMinerviniBreakoutStrategy
    from incubator.agents.claude_code_01.crypto_hmm_regime_detector_v1 import HMMRegimeDetectorStrategy
    from incubator.agents.claude_code_01.crypto_liquidity_cluster_orderflow_v1 import LiquidityClusterOrderFlowStrategy
    from incubator.agents.claude_code_01.crypto_consecutive_candle_streak_v1 import ConsecutiveCandleStreakStrategy
    from incubator.agents.claude_code_01.crypto_central_bank_liquidity_v1 import CentralBankLiquidityStrategy

    strategies = [
        ("SuperTrend AI Adaptive", SuperTrendAIAdaptiveStrategy()),
        ("VCP Minervini Breakout", VCPMinerviniBreakoutStrategy()),
        ("HMM Regime Detector", HMMRegimeDetectorStrategy()),
        ("Liquidity Cluster+Flow", LiquidityClusterOrderFlowStrategy()),
        ("Candle Streak Reversion", ConsecutiveCandleStreakStrategy()),
        ("Central Bank Liquidity", CentralBankLiquidityStrategy()),
    ]

    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    intervals = {"SuperTrend AI Adaptive": "4h", "VCP Minervini Breakout": "4h",
                 "HMM Regime Detector": "4h", "Liquidity Cluster+Flow": "4h",
                 "Candle Streak Reversion": "4h", "Central Bank Liquidity": "1d"}

    print("=" * 78)
    print("TV DISCOVERY STRATEGIES -- BACKTEST REPORT (1000 bars)")
    print("Date: %s" % datetime.now().strftime('%Y-%m-%d %H:%M'))
    print("=" * 78)

    all_results = {}

    for strat_name, strat in strategies:
        print("\n" + "-" * 58)
        print("Strategy: %s" % strat_name)
        print("-" * 58)

        interval = intervals[strat_name]
        strat_signals = []
        strat_trades = []
        relaxed_signal_count = 0

        for symbol in symbols:
            print("  Fetching %s (%s)..." % (symbol, interval), end=" ")
            klines = fetch_binance_ohlcv(symbol, interval=interval, limit=1000)
            if len(klines) < 100:
                print("insufficient data (%d bars)" % len(klines))
                continue
            print("%d bars" % len(klines))

            opens, highs, lows, closes, volumes = klines_to_lists(klines)
            full_df = pd.DataFrame({
                "open": opens, "high": highs, "low": lows,
                "close": closes, "volume": volumes
            })

            # === RELAXED MODE: Slide through data to count total signals ===
            window_size = 300
            step = 10
            for start in range(0, max(1, len(klines) - window_size), step):
                end = start + window_size
                window_df = full_df.iloc[start:end].reset_index(drop=True)
                sigs = strat.generate_signals(window_df, symbol=symbol)
                relaxed_signal_count += len(sigs)

            # === FULL MODE: Use full dataset, evaluate last bar signals ===
            signals = strat.generate_signals(full_df, symbol=symbol)
            for sig in signals:
                sig_dict = {
                    "symbol": sig.symbol, "direction": sig.direction,
                    "confidence": sig.confidence, "entry_price": sig.entry_price,
                    "take_profit": sig.take_profit, "stop_loss": sig.stop_loss,
                    "reason": sig.reason,
                }
                strat_signals.append(sig_dict)

            # === SLIDING EVALUATION: slide window and evaluate against future bars ===
            eval_window = 500
            eval_step = 25
            future_bars = 50
            for start in range(0, max(1, len(klines) - eval_window - future_bars), eval_step):
                end = start + eval_window
                window_df = full_df.iloc[start:end].reset_index(drop=True)
                future_klines = klines[end:end + future_bars]

                sigs = strat.generate_signals(window_df, symbol=symbol)
                for sig in sigs:
                    entry = sig.entry_price
                    tp = sig.take_profit
                    sl = sig.stop_loss
                    outcome = "OPEN"
                    exit_price = entry

                    for bar in future_klines:
                        h, l = float(bar[2]), float(bar[3])
                        if sig.direction in ("BUY", "LONG"):
                            if h >= tp:
                                outcome = "TP_HIT"
                                exit_price = tp
                                break
                            if l <= sl:
                                outcome = "SL_HIT"
                                exit_price = sl
                                break
                        else:
                            if l <= tp:
                                outcome = "TP_HIT"
                                exit_price = tp
                                break
                            if h >= sl:
                                outcome = "SL_HIT"
                                exit_price = sl
                                break

                    if sig.direction in ("BUY", "LONG"):
                        pnl = (exit_price - entry) / entry * 100
                    else:
                        pnl = (entry - exit_price) / entry * 100

                    strat_trades.append({
                        "symbol": symbol, "direction": sig.direction,
                        "outcome": outcome, "pnl_pct": round(pnl, 2),
                        "confidence": sig.confidence, "reason": sig.reason,
                    })

            time.sleep(0.5)  # Rate limit

        # Report
        total_signals = len(strat_signals)
        total_trades = len(strat_trades)
        tp_hits = sum(1 for t in strat_trades if t["outcome"] == "TP_HIT")
        sl_hits = sum(1 for t in strat_trades if t["outcome"] == "SL_HIT")
        still_open = sum(1 for t in strat_trades if t["outcome"] == "OPEN")

        print("\n  Full-data signals (last bar): %d" % total_signals)
        print("  Relaxed-mode signals (all windows): %d" % relaxed_signal_count)
        print("  Sliding eval trades: %d" % total_trades)

        if total_trades > 0:
            closed = tp_hits + sl_hits
            win_rate = tp_hits / closed * 100 if closed > 0 else 0
            avg_pnl = sum(t["pnl_pct"] for t in strat_trades) / total_trades
            wins = [t["pnl_pct"] for t in strat_trades if t["pnl_pct"] > 0]
            losses = [t["pnl_pct"] for t in strat_trades if t["pnl_pct"] < 0]
            avg_win = sum(wins) / len(wins) if wins else 0
            avg_loss = sum(losses) / len(losses) if losses else 0
            profit_factor = abs(sum(wins) / sum(losses)) if losses and sum(losses) != 0 else float("inf")
            expectancy = (win_rate / 100 * avg_win) - ((1 - win_rate / 100) * abs(avg_loss))

            print("  TP hits: %d | SL hits: %d | Open: %d" % (tp_hits, sl_hits, still_open))
            print("  Win rate: %.1f%%" % win_rate)
            print("  Avg PnL: %+.2f%%" % avg_pnl)
            print("  Avg Win: %+.2f%% | Avg Loss: %+.2f%%" % (avg_win, avg_loss))
            print("  Profit Factor: %.2f" % profit_factor)
            print("  Expectancy: %+.3f%%" % expectancy)
            print("  Avg confidence: %.2f" % (sum(t['confidence'] for t in strat_trades) / total_trades))

            all_results[strat_name] = {
                "signals_full": total_signals,
                "signals_relaxed": relaxed_signal_count,
                "trades": total_trades,
                "win_rate": round(win_rate, 1),
                "avg_pnl": round(avg_pnl, 2),
                "profit_factor": round(profit_factor, 2),
                "expectancy": round(expectancy, 3),
                "tp_hits": tp_hits,
                "sl_hits": sl_hits,
            }
        else:
            print("  No trades evaluated (relaxed count: %d)" % relaxed_signal_count)
            all_results[strat_name] = {
                "signals_full": total_signals,
                "signals_relaxed": relaxed_signal_count,
                "trades": 0,
            }

    # Summary table
    print("\n" + "=" * 78)
    print("SUMMARY")
    print("=" * 78)
    header = "%-26s %7s %7s %7s %6s %8s %6s %8s" % (
        "Strategy", "FullSig", "RelaxSg", "Trades", "WR%", "AvgPnL", "PF", "Expect")
    print(header)
    print("-" * 78)
    for name, r in all_results.items():
        if r["trades"] > 0:
            line = "%-26s %7d %7d %7d %5.1f%% %+7.2f%% %5.2f %+7.3f%%" % (
                name, r['signals_full'], r['signals_relaxed'], r['trades'],
                r['win_rate'], r['avg_pnl'], r['profit_factor'], r['expectancy'])
        else:
            line = "%-26s %7d %7d %7s %6s %8s %6s %8s" % (
                name, r['signals_full'], r['signals_relaxed'], "N/A",
                "N/A", "N/A", "N/A", "N/A")
        print(line)

    # Save results
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backtest_tv_discovery_results.json")
    with open(output_path, "w") as f:
        json.dump({"timestamp": datetime.now().isoformat(), "results": all_results}, f, indent=2)
    print("\nResults saved to: %s" % output_path)


if __name__ == "__main__":
    run_incubator_backtest()
