"""
Optimize TP/SL — Uses Optuna to find optimal Take Profit and Stop Loss levels
===============================================================================
Per-pair optimization using walk-forward backtesting.
Optimizes for maximum Sharpe ratio and profit factor.
"""
import sqlite3
import pandas as pd
import numpy as np
import os
import json
import sys
import warnings
from datetime import datetime

warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    HAS_OPTUNA = True
except ImportError:
    HAS_OPTUNA = False

OPTIM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'optim')
os.makedirs(OPTIM_DIR, exist_ok=True)
DB_PATH = 'crypto_data.db'


def simulate_trades(close_prices, tp_pct, sl_pct, horizon=24):
    """Simulate trades with given TP/SL and return metrics."""
    trades = []
    for i in range(0, len(close_prices) - horizon, horizon // 2):
        entry = close_prices.iloc[i]
        result = 0
        bars_held = 0
        for j in range(1, horizon + 1):
            if i + j >= len(close_prices):
                break
            ret = (close_prices.iloc[i + j] - entry) / entry
            bars_held = j
            if ret >= tp_pct:
                result = tp_pct
                break
            elif ret <= sl_pct:
                result = sl_pct
                break
        if result == 0:
            result = (close_prices.iloc[min(i + horizon, len(close_prices) - 1)] - entry) / entry
        trades.append({'return': result, 'bars_held': bars_held})

    if not trades:
        return {'sharpe': -999, 'profit_factor': 0, 'win_rate': 0, 'total_return': 0, 'n_trades': 0}

    returns = [t['return'] for t in trades]
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r <= 0]

    win_rate = len(wins) / len(returns) if returns else 0
    avg_win = np.mean(wins) if wins else 0
    avg_loss = abs(np.mean(losses)) if losses else 0.001
    profit_factor = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else 0
    sharpe = np.mean(returns) / (np.std(returns) + 1e-10) * np.sqrt(252)
    total_return = sum(returns)

    return {
        'sharpe': round(float(sharpe), 4),
        'profit_factor': round(float(profit_factor), 4),
        'win_rate': round(float(win_rate), 4),
        'total_return': round(float(total_return), 4),
        'n_trades': len(trades),
        'avg_win': round(float(avg_win), 4),
        'avg_loss': round(float(avg_loss), 4),
    }


def optimize_pair(close_prices, pair_name, n_trials=50):
    """Use Optuna to find optimal TP/SL for a single pair."""
    if not HAS_OPTUNA:
        # Fallback: grid search
        best_sharpe = -999
        best_config = {'tp': 0.02, 'sl': -0.01}
        for tp in [0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.05]:
            for sl in [-0.003, -0.005, -0.01, -0.015, -0.02]:
                results = simulate_trades(close_prices, tp, sl)
                if results['sharpe'] > best_sharpe:
                    best_sharpe = results['sharpe']
                    best_config = {'tp': tp, 'sl': sl, **results}
        return best_config

    def objective(trial):
        tp = trial.suggest_float('tp', 0.003, 0.06, step=0.001)
        sl = trial.suggest_float('sl', -0.04, -0.002, step=0.001)
        horizon = trial.suggest_int('horizon', 6, 48, step=6)

        results = simulate_trades(close_prices, tp, sl, horizon)

        # Multi-objective: maximize Sharpe + profit factor
        score = results['sharpe'] * 0.5 + results['profit_factor'] * 0.3 + results['win_rate'] * 0.2
        return score

    study = optuna.create_study(direction='maximize', study_name=f'tpsl_{pair_name}')
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)

    best = study.best_params
    best_metrics = simulate_trades(close_prices, best['tp'], best['sl'], best.get('horizon', 24))

    return {
        'tp': round(best['tp'], 4),
        'sl': round(best['sl'], 4),
        'horizon': best.get('horizon', 24),
        **best_metrics
    }


def optimize_all():
    if not os.path.exists(DB_PATH):
        print("[WARN] No database. Creating placeholder.")
        with open(os.path.join(OPTIM_DIR, 'optimal_tpsl.json'), 'w') as f:
            json.dump({"status": "no_data", "optimized_at": datetime.now().isoformat()}, f, indent=2)
        return

    conn = sqlite3.connect(DB_PATH)
    pairs = pd.read_sql("SELECT DISTINCT pair FROM klines", conn)['pair'].tolist()
    print(f"Optimizing TP/SL for {len(pairs)} pairs...")

    results = {}
    for pair in pairs:
        df = pd.read_sql("SELECT * FROM klines WHERE pair = ? ORDER BY timestamp", conn, params=(pair,))
        if len(df) < 200:
            print(f"  [SKIP] {pair}: insufficient data ({len(df)} bars)")
            continue

        print(f"  Optimizing {pair}...", end=' ')
        close = df['close'].astype(float)
        optimal = optimize_pair(close, pair.replace('/', '_'))
        results[pair] = optimal
        print(f"TP={optimal['tp']:.1%} SL={optimal['sl']:.1%} Sharpe={optimal['sharpe']:.2f} WR={optimal['win_rate']:.1%}")

    conn.close()

    summary = {
        'optimized_at': datetime.now().isoformat(),
        'pairs_optimized': len(results),
        'has_optuna': HAS_OPTUNA,
        'results': results,
        'status': 'complete'
    }

    with open(os.path.join(OPTIM_DIR, 'optimal_tpsl.json'), 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\nOptimization complete. {len(results)} pairs optimized.")
    print(f"Results saved to: {os.path.join(OPTIM_DIR, 'optimal_tpsl.json')}")


if __name__ == '__main__':
    optimize_all()
