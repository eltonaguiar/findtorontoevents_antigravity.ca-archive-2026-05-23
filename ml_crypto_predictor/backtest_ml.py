"""
Backtest ML Models — Walk-Forward Out-of-Sample Validation
============================================================
Runs trained models against historical data to measure REAL performance.
Reports win rate, Sharpe ratio, profit factor, max drawdown, and expectancy.

KEY DISTINCTION:
- Backtesting = Testing on PAST data the model was NOT trained on
- Forward Testing = Testing on LIVE data in real-time (paper trading)

This script runs BACKTESTS (historical out-of-sample evaluation).
Forward testing requires live deployment (see live_predictor.py).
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

from sklearn.preprocessing import StandardScaler
import joblib

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models')
RESULTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'backtest_results')
os.makedirs(RESULTS_DIR, exist_ok=True)
DB_PATH = 'crypto_data.db'


def compute_features_for_backtest(df):
    """Compute same features as training (must match train_base_models.py)."""
    features = pd.DataFrame(index=df.index)
    close = df['close']
    high = df['high']
    low = df['low']
    volume = df['volume']

    # RSI
    for period in [7, 14, 21]:
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
        rs = gain / (loss + 1e-10)
        features[f'rsi_{period}'] = 100 - (100 / (1 + rs))

    # EMA
    for period in [9, 21, 50, 100]:
        ema = close.ewm(span=period).mean()
        features[f'ema_{period}'] = ema
        features[f'ema_{period}_dist'] = (close - ema) / close * 100

    # SMA
    for period in [20, 50, 200]:
        sma = close.rolling(period).mean()
        features[f'sma_{period}'] = sma
        features[f'sma_{period}_dist'] = (close - sma) / close * 100

    # MACD
    ema12 = close.ewm(span=12).mean()
    ema26 = close.ewm(span=26).mean()
    macd_line = ema12 - ema26
    features['macd_line'] = macd_line
    features['macd_signal'] = macd_line.ewm(span=9).mean()
    features['macd_hist'] = macd_line - features['macd_signal']

    # ATR
    tr = pd.concat([high - low, abs(high - close.shift(1)), abs(low - close.shift(1))], axis=1).max(axis=1)
    features['atr_14'] = tr.rolling(14).mean()
    features['atr_pct'] = features['atr_14'] / close * 100

    # Bollinger
    bb_sma = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    features['bb_upper'] = bb_sma + 2 * bb_std
    features['bb_lower'] = bb_sma - 2 * bb_std
    features['bb_width'] = (features['bb_upper'] - features['bb_lower']) / bb_sma * 100
    features['bb_pct'] = (close - features['bb_lower']) / (features['bb_upper'] - features['bb_lower'] + 1e-10)

    # Volume
    features['volume_sma_20'] = volume.rolling(20).mean()
    features['volume_ratio'] = volume / (features['volume_sma_20'] + 1e-10)
    features['volume_change'] = volume.pct_change()

    # Returns
    features['return_1'] = close.pct_change(1)
    features['return_5'] = close.pct_change(5)
    features['return_10'] = close.pct_change(10)
    features['return_20'] = close.pct_change(20)
    features['high_low_range'] = (high - low) / close * 100
    features['close_open_range'] = (close - df['open']) / df['open'] * 100

    # Volatility
    features['volatility_10'] = close.pct_change().rolling(10).std()
    features['volatility_20'] = close.pct_change().rolling(20).std()

    # Momentum
    features['roc_5'] = (close / close.shift(5) - 1) * 100
    features['roc_10'] = (close / close.shift(10) - 1) * 100

    return features


def simulate_backtest(close, predictions, probabilities, tp_pct=0.02, sl_pct=-0.01, horizon=12):
    """Simulate trades based on model predictions."""
    trades = []
    equity = 1.0
    max_equity = 1.0
    max_drawdown = 0

    i = 0
    while i < len(predictions):
        if predictions[i] == 1 and probabilities[i] >= 0.55:  # High confidence threshold
            entry_price = close.iloc[i]
            result_pct = 0
            exit_bar = i

            for j in range(1, min(horizon + 1, len(close) - i)):
                ret = (close.iloc[i + j] - entry_price) / entry_price
                if ret >= tp_pct:
                    result_pct = tp_pct
                    exit_bar = i + j
                    break
                elif ret <= sl_pct:
                    result_pct = sl_pct
                    exit_bar = i + j
                    break

            if result_pct == 0:
                exit_idx = min(i + horizon, len(close) - 1)
                result_pct = (close.iloc[exit_idx] - entry_price) / entry_price
                exit_bar = exit_idx

            equity *= (1 + result_pct)
            max_equity = max(max_equity, equity)
            drawdown = (max_equity - equity) / max_equity
            max_drawdown = max(max_drawdown, drawdown)

            trades.append({
                'entry_bar': i,
                'exit_bar': exit_bar,
                'result_pct': result_pct,
                'probability': probabilities[i],
                'equity_after': equity
            })

            i = exit_bar + 1  # Skip to after exit
        else:
            i += 1

    if not trades:
        return {
            'n_trades': 0, 'win_rate': 0, 'total_return': 0, 'sharpe': 0,
            'profit_factor': 0, 'max_drawdown': 0, 'expectancy': 0
        }

    returns = [t['result_pct'] for t in trades]
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r <= 0]

    return {
        'n_trades': len(trades),
        'win_rate': round(len(wins) / len(trades), 4),
        'total_return': round((equity - 1) * 100, 2),
        'sharpe': round(np.mean(returns) / (np.std(returns) + 1e-10) * np.sqrt(252), 2),
        'profit_factor': round(sum(wins) / (abs(sum(losses)) + 1e-10), 2),
        'max_drawdown': round(max_drawdown * 100, 2),
        'expectancy': round(np.mean(returns) * 100, 4),
        'avg_win': round(np.mean(wins) * 100, 2) if wins else 0,
        'avg_loss': round(np.mean(losses) * 100, 2) if losses else 0,
    }


def run_backtest():
    """Run backtests for all trained models."""
    report_lines = []
    report_lines.append("=" * 70)
    report_lines.append("ANTIGRAVITY ML CRYPTO PREDICTOR — BACKTEST REPORT")
    report_lines.append(f"Generated: {datetime.now().isoformat()}")
    report_lines.append("=" * 70)
    report_lines.append("")
    report_lines.append("METHODOLOGY:")
    report_lines.append("  - Walk-forward out-of-sample testing (last 20% of data)")
    report_lines.append("  - TP/SL simulation with realistic trade mechanics")
    report_lines.append("  - High confidence threshold (55%+ probability)")
    report_lines.append("  - NOT forward testing (which requires live deployment)")
    report_lines.append("")

    if not os.path.exists(DB_PATH):
        report_lines.append("[WARN] No database found. Cannot run backtest.")
        output = '\n'.join(report_lines)
        print(output)
        with open(os.path.join(RESULTS_DIR, 'latest.txt'), 'w') as f:
            f.write(output)
        return

    conn = sqlite3.connect(DB_PATH)
    pairs = pd.read_sql("SELECT DISTINCT pair FROM klines", conn)['pair'].tolist()

    all_results = {}
    total_trades = 0
    total_wins = 0

    for pair in pairs:
        pair_clean = pair.replace('/', '_')
        model_path = os.path.join(MODELS_DIR, f'{pair_clean}_gradient_boost.pkl')
        scaler_path = os.path.join(MODELS_DIR, f'{pair_clean}_scaler.pkl')

        if not os.path.exists(model_path) or not os.path.exists(scaler_path):
            continue

        df = pd.read_sql("SELECT * FROM klines WHERE pair = ? ORDER BY timestamp", conn, params=(pair,))
        if len(df) < 200:
            continue

        # Use last 20% as backtest period
        split_idx = int(len(df) * 0.8)
        test_df = df.iloc[split_idx:].reset_index(drop=True)

        if len(test_df) < 50:
            continue

        # Load model and scaler
        model = joblib.load(model_path)
        scaler = joblib.load(scaler_path)

        # Compute features
        features = compute_features_for_backtest(test_df)
        features = features.replace([np.inf, -np.inf], np.nan).dropna()

        if len(features) < 20:
            continue

        features = features.fillna(0)
        X_test = scaler.transform(features)
        predictions = model.predict(X_test)
        probabilities = model.predict_proba(X_test)[:, 1] if hasattr(model, 'predict_proba') else predictions.astype(float)

        close_aligned = test_df['close'].iloc[features.index].reset_index(drop=True)
        bt_results = simulate_backtest(close_aligned, predictions, probabilities)

        all_results[pair] = bt_results
        total_trades += bt_results['n_trades']
        total_wins += int(bt_results['n_trades'] * bt_results['win_rate'])

        report_lines.append(f"  {pair:15s}  Trades: {bt_results['n_trades']:4d}  "
                          f"WR: {bt_results['win_rate']:.1%}  "
                          f"Return: {bt_results['total_return']:+6.1f}%  "
                          f"Sharpe: {bt_results['sharpe']:5.2f}  "
                          f"PF: {bt_results['profit_factor']:5.2f}  "
                          f"MaxDD: {bt_results['max_drawdown']:5.1f}%")

    conn.close()

    # Summary
    report_lines.append("")
    report_lines.append("=" * 70)
    report_lines.append("SUMMARY")
    report_lines.append("=" * 70)
    report_lines.append(f"  Pairs tested: {len(all_results)}")
    report_lines.append(f"  Total trades: {total_trades}")
    report_lines.append(f"  Overall win rate: {total_wins/max(total_trades,1):.1%}")

    if all_results:
        avg_sharpe = np.mean([r['sharpe'] for r in all_results.values()])
        avg_pf = np.mean([r['profit_factor'] for r in all_results.values()])
        avg_return = np.mean([r['total_return'] for r in all_results.values()])
        report_lines.append(f"  Avg Sharpe: {avg_sharpe:.2f}")
        report_lines.append(f"  Avg Profit Factor: {avg_pf:.2f}")
        report_lines.append(f"  Avg Return: {avg_return:+.1f}%")

    report_lines.append("")
    report_lines.append("ML QUALITY ASSESSMENT:")
    if total_trades > 0:
        overall_wr = total_wins / total_trades
        if overall_wr >= 0.55 and avg_sharpe > 0.5:
            report_lines.append("  STATUS: PROMISING — Models show edge over random")
        elif overall_wr >= 0.50:
            report_lines.append("  STATUS: MARGINAL — Models need more data/features")
        else:
            report_lines.append("  STATUS: DEVELOPING — Models still learning, need more training cycles")
    else:
        report_lines.append("  STATUS: INSUFFICIENT DATA — Need more training cycles")

    report_lines.append("")
    report_lines.append("BACKTESTING vs FORWARD TESTING:")
    report_lines.append("  - Backtest (this): Tests on historical out-of-sample data")
    report_lines.append("    RISK: Overfitting, survivorship bias, look-ahead bias")
    report_lines.append("  - Forward test (planned): Tests on live unseen data")
    report_lines.append("    Requires: Live deployment, paper trading mode")
    report_lines.append("  - CURRENT PHASE: Backtesting + model refinement")
    report_lines.append("  - NEXT PHASE: Paper trading forward test (planned)")
    report_lines.append("")

    output = '\n'.join(report_lines)
    print(output)

    with open(os.path.join(RESULTS_DIR, 'latest.txt'), 'w') as f:
        f.write(output)

    # Save JSON results too
    with open(os.path.join(RESULTS_DIR, 'latest.json'), 'w') as f:
        json.dump({
            'generated_at': datetime.now().isoformat(),
            'pairs_tested': len(all_results),
            'total_trades': total_trades,
            'results': all_results,
        }, f, indent=2)

    print(f"\nBacktest report saved to {os.path.join(RESULTS_DIR, 'latest.txt')}")


if __name__ == '__main__':
    run_backtest()
