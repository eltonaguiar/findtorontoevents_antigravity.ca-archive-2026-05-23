"""
Baby Strategies Backtester v2 — Real Data Multi-Pair Sweep
============================================================

Backtests all baby strategies against real OHLCV data from crypto_data.db
for BTC/USDT, ETH/USDT, SOL/USDT with parameter variations.

Strategies that can't achieve Sharpe >= 1.0 on at least 2/3 pairs get eliminated.
Gives each strategy multiple chances with different TP/SL/regime parameters.
"""

import sys
import os
import sqlite3
import importlib
import importlib.util
import time
import json
import math
from datetime import datetime
from pathlib import Path

# Add project root
sys.path.insert(0, str(Path(__file__).parent))

# We need pandas/numpy — they should be available via the Python install
import numpy as np
import pandas as pd


# =============================================================================
# Data Loading
# =============================================================================

def load_real_data(db_path: str, pair: str) -> pd.DataFrame:
    """Load OHLCV data from SQLite."""
    conn = sqlite3.connect(db_path)
    df = pd.read_sql_query(
        "SELECT timestamp, open, high, low, close, volume FROM klines WHERE pair=? ORDER BY timestamp",
        conn, params=(pair,)
    )
    conn.close()
    if len(df) == 0:
        return df
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.set_index('timestamp')
    df = df.astype(float)
    return df


# =============================================================================
# Backtest Engine
# =============================================================================

def precompute_signals(strategy, data: pd.DataFrame, symbol: str,
                       warmup: int = 100, bar_step: int = 3) -> list:
    """Pre-compute signals for all bars (every bar_step bars to save time)."""
    signals_at_bar = [None] * len(data)
    for i in range(warmup, len(data), bar_step):
        try:
            window = data.iloc[:i+1]
            sigs = strategy.generate_signals(window, symbol=symbol)
            if sigs:
                signals_at_bar[i] = sigs[0]
        except Exception:
            pass
    return signals_at_bar


def backtest_from_signals(signals_at_bar: list, data: pd.DataFrame,
                          warmup: int = 100, max_hold_bars: int = 48,
                          commission_pct: float = 0.001, slippage_pct: float = 0.0005,
                          position_size: float = 0.1) -> dict:
    """
    Event-driven bar-by-bar backtest using pre-computed signals.
    """
    if len(data) < warmup + 20:
        return _empty_result()

    equity = 1.0
    peak_equity = 1.0
    max_dd = 0.0
    equity_curve = []
    trades = []
    position = None

    close = data['close'].values
    high = data['high'].values
    low = data['low'].values

    for i in range(warmup, len(data)):
        current_price = close[i]
        current_high = high[i]
        current_low = low[i]

        if position is not None:
            bars_held = i - position['entry_bar']
            exit_price = None
            exit_reason = None

            if position['direction'] == 'BUY':
                if current_low <= position['sl']:
                    exit_price = position['sl']
                    exit_reason = 'SL'
                elif current_high >= position['tp']:
                    exit_price = position['tp']
                    exit_reason = 'TP'
                elif bars_held >= max_hold_bars:
                    exit_price = current_price
                    exit_reason = 'TIME'
            else:
                if current_high >= position['sl']:
                    exit_price = position['sl']
                    exit_reason = 'SL'
                elif current_low <= position['tp']:
                    exit_price = position['tp']
                    exit_reason = 'TP'
                elif bars_held >= max_hold_bars:
                    exit_price = current_price
                    exit_reason = 'TIME'

            if exit_price is not None:
                if position['direction'] == 'BUY':
                    pnl_pct = (exit_price - position['entry_price']) / position['entry_price']
                else:
                    pnl_pct = (position['entry_price'] - exit_price) / position['entry_price']
                pnl_pct -= (commission_pct + slippage_pct)
                equity *= (1 + pnl_pct * position_size)
                trades.append({
                    'direction': position['direction'],
                    'entry': position['entry_price'],
                    'exit': exit_price,
                    'pnl_pct': pnl_pct,
                    'reason': exit_reason,
                    'bars_held': bars_held,
                })
                position = None

        if position is None and signals_at_bar[i] is not None:
            sig = signals_at_bar[i]
            if sig.entry_price > 0 and sig.stop_loss > 0 and sig.take_profit > 0:
                if sig.direction == 'BUY':
                    entry = sig.entry_price * (1 + slippage_pct)
                else:
                    entry = sig.entry_price * (1 - slippage_pct)
                position = {
                    'direction': sig.direction,
                    'entry_price': entry,
                    'tp': sig.take_profit,
                    'sl': sig.stop_loss,
                    'entry_bar': i,
                    'size': position_size,
                }

        equity_curve.append(equity)
        peak_equity = max(peak_equity, equity)
        dd = (peak_equity - equity) / peak_equity
        max_dd = max(max_dd, dd)

    if position is not None:
        final_price = close[-1]
        if position['direction'] == 'BUY':
            pnl_pct = (final_price - position['entry_price']) / position['entry_price']
        else:
            pnl_pct = (position['entry_price'] - final_price) / position['entry_price']
        pnl_pct -= (commission_pct + slippage_pct)
        equity *= (1 + pnl_pct * position_size)
        trades.append({
            'direction': position['direction'],
            'entry': position['entry_price'],
            'exit': final_price,
            'pnl_pct': pnl_pct,
            'reason': 'END',
            'bars_held': len(data) - 1 - position['entry_bar'],
        })

    return _compute_metrics(equity, equity_curve, trades, max_dd)


def _compute_metrics(final_equity, equity_curve, trades, max_dd):
    total_return = (final_equity - 1.0) * 100
    num_trades = len(trades)

    if num_trades == 0:
        return _empty_result()

    wins = [t for t in trades if t['pnl_pct'] > 0]
    losses = [t for t in trades if t['pnl_pct'] <= 0]
    win_rate = len(wins) / num_trades * 100

    gross_profit = sum(t['pnl_pct'] for t in wins) if wins else 0
    gross_loss = abs(sum(t['pnl_pct'] for t in losses)) if losses else 0.0001
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 999

    avg_trade = np.mean([t['pnl_pct'] for t in trades]) * 100

    # Sharpe (annualized from hourly)
    if len(equity_curve) > 1:
        returns = np.diff(equity_curve) / np.array(equity_curve[:-1])
        if np.std(returns) > 0:
            sharpe = np.mean(returns) / np.std(returns) * np.sqrt(8760)  # hourly -> annual
        else:
            sharpe = 0
    else:
        sharpe = 0

    return {
        'total_return': round(total_return, 2),
        'sharpe': round(sharpe, 2),
        'max_drawdown': round(max_dd * 100, 2),
        'win_rate': round(win_rate, 1),
        'profit_factor': round(profit_factor, 2),
        'num_trades': num_trades,
        'avg_trade_pct': round(avg_trade, 3),
        'tp_count': sum(1 for t in trades if t['reason'] == 'TP'),
        'sl_count': sum(1 for t in trades if t['reason'] == 'SL'),
        'time_count': sum(1 for t in trades if t['reason'] == 'TIME'),
    }


def _empty_result():
    return {
        'total_return': 0, 'sharpe': 0, 'max_drawdown': 0,
        'win_rate': 0, 'profit_factor': 0, 'num_trades': 0,
        'avg_trade_pct': 0, 'tp_count': 0, 'sl_count': 0, 'time_count': 0,
    }


# =============================================================================
# Strategy Loading
# =============================================================================

def load_strategy_class(filepath: str):
    """Dynamically load strategy class from file."""
    spec = importlib.util.spec_from_file_location("strat_module", filepath)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # Find class ending with 'Strategy'
    for name in dir(module):
        obj = getattr(module, name)
        if isinstance(obj, type) and name.endswith('Strategy') and name != 'Signal':
            return obj
    return None


# =============================================================================
# Parameter Sweep Configurations
# =============================================================================

PARAM_SWEEPS = {
    'default': {},
    'tight_sl': {'sl_atr_mult': 1.0, 'tp_atr_mult': 2.0},
    'wide_tp': {'sl_atr_mult': 1.5, 'tp_atr_mult': 4.0},
    'aggressive': {'sl_atr_mult': 1.0, 'tp_atr_mult': 3.5},
    'conservative': {'sl_atr_mult': 2.0, 'tp_atr_mult': 2.0},
    'scalp': {'sl_atr_mult': 0.8, 'tp_atr_mult': 1.5},
}

MAX_HOLD_BARS_OPTIONS = [24, 48, 96]  # 1 day, 2 days, 4 days


# =============================================================================
# Main Runner
# =============================================================================

def main():
    db_path = os.path.join(os.path.dirname(__file__), 'crypto_data.db')
    strat_dir = os.path.join(os.path.dirname(__file__), 'baby_strategies')

    # Target strategies (the 10 new ones)
    new_strategies = [
        'heikin_ashi_trend_rider.py',
        'keltner_momentum_squeeze.py',
        'volume_imbalance_reversal.py',
        'ehlers_fisher_transform.py',
        'pivot_point_bounce.py',
        'price_action_engulfing.py',
        'dema_crossover_momentum.py',
        'chaikin_money_flow_trend.py',
        'donchian_trend_filter.py',
        'mean_reversion_zscore.py',
        'elder_ray_power.py',
        'vwap_reclaim_volume_surge.py',
    ]

    pairs = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT']
    pair_symbols = {'BTC/USDT': 'BTCUSDT', 'ETH/USDT': 'ETHUSDT', 'SOL/USDT': 'SOLUSDT'}

    # Load data
    print("=" * 80)
    print("BABY STRATEGIES BACKTESTER v2 — Real Data Multi-Pair Sweep")
    print("=" * 80)
    print()

    data_cache = {}
    for pair in pairs:
        df = load_real_data(db_path, pair)
        print(f"Loaded {pair}: {len(df)} bars ({df.index[0]} to {df.index[-1]})")
        data_cache[pair] = df

    print()

    # Results storage
    all_results = {}  # strat_name -> {pair -> best_result}
    detailed_results = []

    for strat_file in new_strategies:
        filepath = os.path.join(strat_dir, strat_file)
        if not os.path.exists(filepath):
            print(f"  SKIP: {strat_file} not found")
            continue

        strat_class = load_strategy_class(filepath)
        if strat_class is None:
            print(f"  SKIP: {strat_file} — no Strategy class found")
            continue

        strat_name = strat_class.__name__.replace('Strategy', '')
        print(f"{'='*60}")
        print(f"TESTING: {strat_name} ({strat_file})")
        print(f"{'='*60}")

        best_per_pair = {}

        for pair in pairs:
            df = data_cache[pair]
            symbol = pair_symbols[pair]
            best_for_pair = None

            for sweep_name, sweep_params in PARAM_SWEEPS.items():
                try:
                    strategy = strat_class(params=sweep_params)
                    t0 = time.time()
                    signals_at_bar = precompute_signals(strategy, df, symbol, warmup=100, bar_step=2)
                    sig_count = sum(1 for s in signals_at_bar if s is not None)
                    elapsed = time.time() - t0
                    if elapsed > 60:
                        print(f"  WARNING: {sweep_name} took {elapsed:.1f}s to precompute, skipping remaining")
                        break
                except Exception as e:
                    continue

                for max_hold in MAX_HOLD_BARS_OPTIONS:
                    try:
                        result = backtest_from_signals(
                            signals_at_bar, df,
                            warmup=100, max_hold_bars=max_hold,
                        )
                        result['sweep'] = sweep_name
                        result['max_hold'] = max_hold
                        result['pair'] = pair
                        result['strategy'] = strat_name

                        detailed_results.append(result)

                        if result['num_trades'] >= 3:
                            if best_for_pair is None or result['sharpe'] > best_for_pair['sharpe']:
                                best_for_pair = result
                    except Exception as e:
                        pass

            if best_for_pair:
                best_per_pair[pair] = best_for_pair
                r = best_for_pair
                status = "PASS" if r['sharpe'] >= 1.0 and r['win_rate'] >= 45 and r['max_drawdown'] <= 25 else "FAIL"
                print(f"  {pair}: Sharpe={r['sharpe']:>6.2f} | WR={r['win_rate']:>5.1f}% | "
                      f"Trades={r['num_trades']:>3} | DD={r['max_drawdown']:>5.1f}% | "
                      f"Ret={r['total_return']:>7.2f}% | PF={r['profit_factor']:>5.2f} | "
                      f"[{r['sweep']}/hold={r['max_hold']}] [{status}]")
            else:
                print(f"  {pair}: NO TRADES generated with any parameter set")

        all_results[strat_name] = best_per_pair
        print()

    # ==========================================================================
    # Final Summary — Elimination
    # ==========================================================================
    print("\n" + "=" * 80)
    print("FINAL RESULTS — MULTI-PAIR ELIMINATION")
    print("=" * 80)
    print()
    print(f"Rule: Strategy must achieve Sharpe >= 1.0 on at least 2 of 3 pairs")
    print(f"      OR Sharpe >= 0.5 on all 3 pairs (consistent but modest)")
    print()

    survivors = []
    eliminated = []

    for strat_name, pair_results in all_results.items():
        pairs_passing = 0
        pairs_moderate = 0
        avg_sharpe = 0
        avg_wr = 0
        total_trades = 0
        details = []

        for pair in pairs:
            if pair in pair_results:
                r = pair_results[pair]
                if r['sharpe'] >= 1.0 and r['win_rate'] >= 45 and r['max_drawdown'] <= 25:
                    pairs_passing += 1
                if r['sharpe'] >= 0.5:
                    pairs_moderate += 1
                avg_sharpe += r['sharpe']
                avg_wr += r['win_rate']
                total_trades += r['num_trades']
                details.append(f"{pair}: S={r['sharpe']:.2f} WR={r['win_rate']:.0f}%")
            else:
                details.append(f"{pair}: NO DATA")

        n = max(len(pair_results), 1)
        avg_sharpe /= n
        avg_wr /= n

        entry = {
            'name': strat_name,
            'pairs_passing': pairs_passing,
            'pairs_moderate': pairs_moderate,
            'avg_sharpe': round(avg_sharpe, 2),
            'avg_wr': round(avg_wr, 1),
            'total_trades': total_trades,
            'details': details,
            'pair_results': pair_results,
        }

        if pairs_passing >= 2 or pairs_moderate >= 3:
            survivors.append(entry)
        else:
            eliminated.append(entry)

    # Print survivors
    print("SURVIVORS:")
    print("-" * 80)
    if not survivors:
        print("  (none — all strategies eliminated)")
    for s in sorted(survivors, key=lambda x: -x['avg_sharpe']):
        print(f"  PASS {s['name']:<35} Avg Sharpe={s['avg_sharpe']:>6.2f} | "
              f"Avg WR={s['avg_wr']:>5.1f}% | Trades={s['total_trades']:>3} | "
              f"Pairs passing: {s['pairs_passing']}/3")
        for d in s['details']:
            print(f"      {d}")

    print()
    print("ELIMINATED:")
    print("-" * 80)
    if not eliminated:
        print("  (none — all survived!)")
    for s in sorted(eliminated, key=lambda x: -x['avg_sharpe']):
        print(f"  FAIL {s['name']:<35} Avg Sharpe={s['avg_sharpe']:>6.2f} | "
              f"Avg WR={s['avg_wr']:>5.1f}% | Trades={s['total_trades']:>3} | "
              f"Pairs passing: {s['pairs_passing']}/3")
        for d in s['details']:
            print(f"      {d}")

    # Save detailed results
    output_path = os.path.join(os.path.dirname(__file__), 'baby_strategies_v2_results.json')
    with open(output_path, 'w') as f:
        json.dump({
            'timestamp': datetime.utcnow().isoformat(),
            'pairs': pairs,
            'survivors': [s['name'] for s in survivors],
            'eliminated': [s['name'] for s in eliminated],
            'details': [{k: v for k, v in r.items()} for r in detailed_results],
        }, f, indent=2, default=str)
    print(f"\nDetailed results saved to {output_path}")

    return survivors, eliminated


if __name__ == "__main__":
    main()
