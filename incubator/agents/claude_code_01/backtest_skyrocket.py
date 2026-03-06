"""
Backtest runner for Skyrocket Detection strategies.

Tests ALL 11 strategies across 8 symbols and 3 timeframes with parameter variations.
Fetches data from Binance public API, runs sliding-window signal generation, and
evaluates TP/SL outcomes.

Usage: python backtest_skyrocket.py
"""

import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import json
import math
import time
import traceback
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError

SCRIPT_DIR = Path(__file__).parent
DATA_DIR = SCRIPT_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "ADAUSDT", "DOGEUSDT", "AVAXUSDT"]
TIMEFRAMES = [
    ("1h", 500),
    ("4h", 500),
    ("1d", 500),
]
KLINE_LIMIT = 500
MAX_HOLD_BARS = 30


# ---------------------------------------------------------------------------
# Data fetching
# ---------------------------------------------------------------------------

def fetch_binance_klines(symbol: str, interval: str = "1d", limit: int = KLINE_LIMIT):
    """Fetch OHLCV data from Binance public API with retry."""
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=20) as resp:
                raw = json.loads(resp.read().decode())
            rows = []
            for k in raw:
                rows.append({
                    "timestamp": k[0],
                    "open": float(k[1]),
                    "high": float(k[2]),
                    "low": float(k[3]),
                    "close": float(k[4]),
                    "volume": float(k[5]),
                })
            return rows
        except (HTTPError, URLError) as e:
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
            else:
                print(f"  [ERROR] Failed to fetch {symbol} {interval}: {e}")
                return None
    return None


# ---------------------------------------------------------------------------
# Backtesting engine
# ---------------------------------------------------------------------------

def backtest_signals(signals_history, prices, max_hold=MAX_HOLD_BARS):
    """
    For each signal, walk forward to check TP or SL hit.
    Returns detailed stats including max drawdown and profit factor.
    """
    wins = 0
    losses = 0
    total_pnl = 0.0
    pnls = []
    equity_curve = [0.0]
    peak_equity = 0.0
    max_dd = 0.0
    gross_profit = 0.0
    gross_loss = 0.0

    for sig_idx, sig in signals_history:
        entry = sig.entry_price
        tp = sig.take_profit
        sl = sig.stop_loss
        direction = sig.direction

        outcome = None
        exit_price = entry
        for j in range(sig_idx + 1, min(sig_idx + max_hold, len(prices))):
            bar = prices[j]
            if direction == "BUY":
                if bar["high"] >= tp:
                    outcome = "WIN"
                    exit_price = tp
                    break
                if bar["low"] <= sl:
                    outcome = "LOSS"
                    exit_price = sl
                    break
            else:
                if bar["low"] <= tp:
                    outcome = "WIN"
                    exit_price = tp
                    break
                if bar["high"] >= sl:
                    outcome = "LOSS"
                    exit_price = sl
                    break

        if outcome is None:
            exit_price = prices[min(sig_idx + max_hold - 1, len(prices) - 1)]["close"]
            if direction == "BUY":
                outcome = "WIN" if exit_price > entry else "LOSS"
            else:
                outcome = "WIN" if exit_price < entry else "LOSS"

        if direction == "BUY":
            pnl_pct = (exit_price - entry) / entry * 100
        else:
            pnl_pct = (entry - exit_price) / entry * 100

        if outcome == "WIN":
            wins += 1
            gross_profit += pnl_pct
        else:
            losses += 1
            gross_loss += abs(pnl_pct)

        total_pnl += pnl_pct
        pnls.append(pnl_pct)

        # Equity tracking
        equity_curve.append(equity_curve[-1] + pnl_pct)
        if equity_curve[-1] > peak_equity:
            peak_equity = equity_curve[-1]
        dd = peak_equity - equity_curve[-1]
        if dd > max_dd:
            max_dd = dd

    total = wins + losses
    win_rate = (wins / total * 100) if total > 0 else 0
    avg_pnl = (total_pnl / total) if total > 0 else 0

    # Sharpe
    if len(pnls) >= 2:
        mean_pnl = sum(pnls) / len(pnls)
        var_pnl = sum((p - mean_pnl) ** 2 for p in pnls) / (len(pnls) - 1)
        std_pnl = math.sqrt(var_pnl) if var_pnl > 0 else 0.001
        sharpe_per_trade = mean_pnl / std_pnl
        trades_per_year = max(len(pnls) * (365 / 500), 1)
        sharpe_annual = sharpe_per_trade * math.sqrt(trades_per_year)
    else:
        sharpe_annual = 0

    # Profit factor
    profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)

    return {
        "total_trades": total,
        "wins": wins,
        "losses": losses,
        "win_rate": round(win_rate, 1),
        "total_pnl_pct": round(total_pnl, 2),
        "avg_pnl_pct": round(avg_pnl, 3),
        "sharpe_est": round(sharpe_annual, 2),
        "max_dd_pct": round(max_dd, 2),
        "profit_factor": round(profit_factor, 2),
        "gross_profit": round(gross_profit, 2),
        "gross_loss": round(gross_loss, 2),
    }


# ---------------------------------------------------------------------------
# Parameter variation configs
# ---------------------------------------------------------------------------

PARAM_VARIATIONS = {
    "SkyrocketVolumeSurge1h": [
        {"vol_mult": vm, "rsi_threshold": rt}
        for vm in [2.0, 2.5, 3.0, 4.0]
        for rt in [50, 55, 60, 65]
    ],
    "SkyrocketMomentumIgnition1h": [{}],  # No key tunable params
    "SkyrocketSqueezeBreak1h": [
        {"vol_mult": vm} for vm in [1.5, 2.0, 2.5, 3.0]
    ],
    "SkyrocketOrderFlowProxy1h": [
        {"vol_mult": vm, "body_pct": bp}
        for vm in [2.0, 2.5, 3.0]
        for bp in [0.70, 0.80, 0.90]
    ],
    "SkyrocketAcceleration1h": [
        {"vel_threshold": vt} for vt in [0.005, 0.01, 0.015, 0.02]
    ],
    "SkyrocketBreakoutAccum24h": [
        {"vol_mult": vm, "rsi_low": rl}
        for vm in [1.5, 2.0, 2.5]
        for rl in [55, 60, 65]
    ],
    "SkyrocketTrendIgnition24h": [
        {"adx_threshold": at} for at in [20, 25, 30, 35]
    ],
    "SkyrocketVolumeProfile24h": [{}],
    "SkyrocketMomentumStack24h": [
        {"rsi_threshold": rt} for rt in [50, 55, 60, 65]
    ],
    "SkyrocketComposite1h": [
        {"score_threshold": st} for st in [5, 6, 7]
    ],
    "SkyrocketComposite24h": [
        {"score_threshold": st} for st in [5, 6, 7]
    ],
}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    try:
        import pandas as pd
        import numpy as np
    except ImportError:
        print("ERROR: pandas/numpy required. Install: pip install pandas numpy")
        sys.exit(1)

    # Import strategies
    from crypto_skyrocket_detector_v1 import ALL_STRATEGIES

    print(f"\n{'='*80}")
    print(f"SKYROCKET DETECTION BACKTEST")
    print(f"{'='*80}")
    print(f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"Strategies: {len(ALL_STRATEGIES)}")
    print(f"Symbols: {', '.join(SYMBOLS)}")
    print(f"Timeframes: {', '.join(tf for tf, _ in TIMEFRAMES)}")
    print(f"Max hold: {MAX_HOLD_BARS} bars")
    print()

    # ----- Fetch all data -----
    print("FETCHING MARKET DATA...")
    market_data = {}  # (symbol, interval) -> rows
    for sym in SYMBOLS:
        for interval, limit in TIMEFRAMES:
            key = (sym, interval)
            print(f"  {sym} {interval}...", end=" ", flush=True)
            rows = fetch_binance_klines(sym, interval, limit)
            if rows:
                market_data[key] = rows
                print(f"{len(rows)} bars")
            else:
                print("FAILED")
            time.sleep(0.15)  # Rate limit courtesy

    print(f"\nFetched {len(market_data)} datasets total.\n")

    if not market_data:
        print("No market data fetched. Exiting.")
        sys.exit(1)

    # ----- Run backtests -----
    all_results = []
    param_results = []

    for strat_name, strat_info in ALL_STRATEGIES.items():
        StratClass = strat_info["class"]
        horizon = strat_info["horizon"]

        print(f"\n{'─'*80}")
        print(f"STRATEGY: {strat_name} (horizon: {horizon})")
        print(f"{'─'*80}")

        # Default params backtest
        strategy = StratClass()

        for (sym, interval), rows in market_data.items():
            try:
                df = pd.DataFrame(rows)
                start_bar = min(60, len(df) - 20)
                signals_with_idx = []

                for i in range(start_bar, len(df)):
                    window = df.iloc[:i + 1].copy().reset_index(drop=True)
                    sigs = strategy.generate_signals(window, sym)
                    if sigs:
                        signals_with_idx.append((i, sigs[-1]))

                if not signals_with_idx:
                    continue

                stats = backtest_signals(signals_with_idx, rows)
                result = {
                    "strategy": strat_name,
                    "horizon": horizon,
                    "symbol": sym,
                    "interval": interval,
                    "params": "default",
                    **stats,
                }
                all_results.append(result)

                flag = ""
                if stats['sharpe_est'] >= 1.5 and stats['win_rate'] >= 55:
                    flag = " ***"
                elif stats['sharpe_est'] >= 1.0 and stats['win_rate'] >= 50:
                    flag = " **"
                elif stats['sharpe_est'] >= 0.5:
                    flag = " *"

                print(f"  {sym:>10} {interval:>3} | {stats['total_trades']:>4} trades | "
                      f"WR {stats['win_rate']:>5.1f}% | PnL {stats['total_pnl_pct']:>+8.1f}% | "
                      f"Sharpe {stats['sharpe_est']:>6.2f} | DD {stats['max_dd_pct']:>5.1f}% | "
                      f"PF {stats['profit_factor']:>5.2f}{flag}")

            except Exception as e:
                print(f"  {sym:>10} {interval:>3} | ERROR: {e}")

        # Parameter variations
        variations = PARAM_VARIATIONS.get(strat_name, [{}])
        if len(variations) > 1:
            print(f"\n  Parameter variations ({len(variations)} combos):")
            for params in variations:
                if not params:
                    continue
                try:
                    strat_var = StratClass(**params)
                except TypeError:
                    continue

                param_str = ",".join(f"{k}={v}" for k, v in params.items())

                for (sym, interval), rows in market_data.items():
                    try:
                        df = pd.DataFrame(rows)
                        start_bar = min(60, len(df) - 20)
                        signals_with_idx = []

                        for i in range(start_bar, len(df)):
                            window = df.iloc[:i + 1].copy().reset_index(drop=True)
                            sigs = strat_var.generate_signals(window, sym)
                            if sigs:
                                signals_with_idx.append((i, sigs[-1]))

                        if not signals_with_idx:
                            continue

                        stats = backtest_signals(signals_with_idx, rows)
                        pr = {
                            "strategy": strat_name,
                            "horizon": horizon,
                            "symbol": sym,
                            "interval": interval,
                            "params": param_str,
                            **stats,
                        }
                        param_results.append(pr)
                        all_results.append(pr)

                    except Exception:
                        pass

                # Print best param variation per strategy (by PnL across all symbols)
            # Summarize param variations
            if param_results:
                by_param = {}
                for pr in param_results:
                    if pr['strategy'] == strat_name:
                        p = pr['params']
                        if p not in by_param:
                            by_param[p] = []
                        by_param[p].append(pr)

                print(f"\n  Best parameter combos for {strat_name}:")
                param_scores = []
                for p, items in by_param.items():
                    avg_pnl = sum(it['total_pnl_pct'] for it in items) / len(items)
                    avg_wr = sum(it['win_rate'] for it in items) / len(items)
                    total_trades = sum(it['total_trades'] for it in items)
                    param_scores.append((p, avg_pnl, avg_wr, total_trades))
                param_scores.sort(key=lambda x: x[1], reverse=True)
                for p, apnl, awr, tt in param_scores[:5]:
                    print(f"    {p:<40} | Trades {tt:>4} | AvgWR {awr:>5.1f}% | AvgPnL {apnl:>+7.2f}%")

    # ----- SUMMARY -----
    # Filter to default-param results for the main summary
    default_results = [r for r in all_results if r['params'] == 'default']

    print(f"\n\n{'='*80}")
    print("TOP 20 STRATEGY-SYMBOL-TIMEFRAME COMBOS BY PnL%")
    print(f"{'='*80}")
    default_results.sort(key=lambda x: x['total_pnl_pct'], reverse=True)
    print(f"{'Strategy':<30} {'Sym':>10} {'TF':>3} {'Trades':>6} {'WR%':>6} {'PnL%':>9} {'Sharpe':>7} {'DD%':>6} {'PF':>6}")
    print("-" * 90)
    for r in default_results[:20]:
        star = ""
        if r['sharpe_est'] >= 1.5 and r['win_rate'] >= 55:
            star = " ***"
        elif r['sharpe_est'] >= 1.0:
            star = " **"
        print(f"{r['strategy']:<30} {r['symbol']:>10} {r['interval']:>3} "
              f"{r['total_trades']:>6} {r['win_rate']:>5.1f}% {r['total_pnl_pct']:>+8.1f}% "
              f"{r['sharpe_est']:>6.2f} {r['max_dd_pct']:>5.1f}% {r['profit_factor']:>5.2f}{star}")

    print(f"\n\n{'='*80}")
    print("TOP 10 BY SHARPE RATIO")
    print(f"{'='*80}")
    by_sharpe = sorted(default_results, key=lambda x: x['sharpe_est'], reverse=True)
    print(f"{'Strategy':<30} {'Sym':>10} {'TF':>3} {'Trades':>6} {'WR%':>6} {'PnL%':>9} {'Sharpe':>7}")
    print("-" * 80)
    for r in by_sharpe[:10]:
        print(f"{r['strategy']:<30} {r['symbol']:>10} {r['interval']:>3} "
              f"{r['total_trades']:>6} {r['win_rate']:>5.1f}% {r['total_pnl_pct']:>+8.1f}% "
              f"{r['sharpe_est']:>6.2f}")

    # Symbol-specific recommendations
    print(f"\n\n{'='*80}")
    print("SYMBOL-SPECIFIC BEST STRATEGIES")
    print(f"{'='*80}")
    by_symbol = {}
    for r in default_results:
        sym = r['symbol']
        if sym not in by_symbol:
            by_symbol[sym] = []
        by_symbol[sym].append(r)

    for sym in SYMBOLS:
        if sym not in by_symbol:
            continue
        bests = sorted(by_symbol[sym], key=lambda x: x['total_pnl_pct'], reverse=True)
        top = bests[0] if bests else None
        if top and top['total_trades'] > 0:
            print(f"\n  {sym}:")
            for b in bests[:3]:
                if b['total_trades'] > 0:
                    print(f"    {b['strategy']:<30} {b['interval']:>3} | "
                          f"WR {b['win_rate']:>5.1f}% | PnL {b['total_pnl_pct']:>+7.1f}% | "
                          f"Sharpe {b['sharpe_est']:>5.2f} | PF {b['profit_factor']:>5.2f}")

    # Generic strategies (positive PnL across >= 6 symbols)
    print(f"\n\n{'='*80}")
    print("GENERIC STRATEGIES (positive PnL on >= 6 of 8 symbols)")
    print(f"{'='*80}")
    strat_sym_pnl = {}
    for r in default_results:
        key = (r['strategy'], r['interval'])
        if key not in strat_sym_pnl:
            strat_sym_pnl[key] = {}
        sym = r['symbol']
        if sym not in strat_sym_pnl[key] or r['total_pnl_pct'] > strat_sym_pnl[key][sym]:
            strat_sym_pnl[key][sym] = r['total_pnl_pct']

    generic_found = False
    for (strat, tf), sym_pnls in strat_sym_pnl.items():
        pos_count = sum(1 for p in sym_pnls.values() if p > 0)
        if pos_count >= 6:
            avg_pnl = sum(sym_pnls.values()) / len(sym_pnls)
            print(f"  {strat:<30} {tf:>3} | {pos_count}/{len(sym_pnls)} positive | AvgPnL {avg_pnl:>+6.2f}%")
            generic_found = True

    # Also check 5/8
    if not generic_found:
        print("  None found at 6/8. Checking 5/8:")
        for (strat, tf), sym_pnls in strat_sym_pnl.items():
            pos_count = sum(1 for p in sym_pnls.values() if p > 0)
            if pos_count >= 5:
                avg_pnl = sum(sym_pnls.values()) / len(sym_pnls)
                print(f"  {strat:<30} {tf:>3} | {pos_count}/{len(sym_pnls)} positive | AvgPnL {avg_pnl:>+6.2f}%")
                generic_found = True
        if not generic_found:
            print("  None found at 5/8 either. Strategies are symbol-specific.")

    # Best parameter variations overall
    all_param = [r for r in all_results if r['params'] != 'default' and r['total_trades'] >= 5]
    if all_param:
        print(f"\n\n{'='*80}")
        print("TOP 10 PARAMETER VARIATIONS (min 5 trades)")
        print(f"{'='*80}")
        all_param.sort(key=lambda x: x['total_pnl_pct'], reverse=True)
        print(f"{'Strategy':<28} {'Params':<35} {'Sym':>8} {'TF':>3} {'Tr':>4} {'WR%':>6} {'PnL%':>8} {'Sharpe':>7}")
        print("-" * 105)
        for r in all_param[:10]:
            print(f"{r['strategy']:<28} {r['params']:<35} {r['symbol']:>8} {r['interval']:>3} "
                  f"{r['total_trades']:>4} {r['win_rate']:>5.1f}% {r['total_pnl_pct']:>+7.1f}% {r['sharpe_est']:>6.2f}")

    # Overall stats
    total_combos = len(default_results)
    profitable = sum(1 for r in default_results if r['total_pnl_pct'] > 0)
    with_trades = sum(1 for r in default_results if r['total_trades'] > 0)

    print(f"\n\n{'='*80}")
    print("OVERALL SUMMARY")
    print(f"{'='*80}")
    print(f"  Total strategy-symbol-timeframe combos tested: {total_combos}")
    print(f"  Combos that generated signals: {with_trades}")
    print(f"  Profitable combos: {profitable} ({profitable/max(with_trades,1)*100:.0f}%)")
    if default_results:
        best = max(default_results, key=lambda x: x['total_pnl_pct'])
        print(f"  Best overall: {best['strategy']} on {best['symbol']} {best['interval']} "
              f"-> PnL {best['total_pnl_pct']:+.1f}%, WR {best['win_rate']}%, Sharpe {best['sharpe_est']}")
    print(f"{'='*80}\n")

    # Save results
    output = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "config": {
            "symbols": SYMBOLS,
            "timeframes": [tf for tf, _ in TIMEFRAMES],
            "max_hold_bars": MAX_HOLD_BARS,
            "kline_limit": KLINE_LIMIT,
        },
        "default_results": default_results,
        "param_variation_results": [r for r in all_results if r['params'] != 'default'],
        "summary": {
            "total_combos": total_combos,
            "combos_with_trades": with_trades,
            "profitable_combos": profitable,
            "profitable_pct": round(profitable / max(with_trades, 1) * 100, 1),
        },
    }

    output_path = DATA_DIR / "skyrocket_backtest_results.json"
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)
    print(f"Results saved to: {output_path}")


if __name__ == "__main__":
    main()
