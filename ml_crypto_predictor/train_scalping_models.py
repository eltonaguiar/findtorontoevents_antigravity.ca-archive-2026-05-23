"""
Train Scalping Models — Optimized for 1m/3m/5m timeframes
==========================================================
Scalping-specific features: micro-momentum, spread estimation,
shorter RSI/MACD periods, volume spike detection.
Targets: 0.3-0.5% TP with tight SL.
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

from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_score, f1_score
from sklearn.preprocessing import StandardScaler
import joblib

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', 'scalping')
os.makedirs(MODELS_DIR, exist_ok=True)
DB_PATH = 'crypto_data.db'

# Scalping-specific parameters
SCALP_TP_PCT = 0.005   # 0.5% take profit
SCALP_SL_PCT = -0.003  # 0.3% stop loss
SCALP_HORIZON = 6      # 6 bars lookahead


def build_scalp_features(df):
    """Scalping features — fast indicators with short periods."""
    features = pd.DataFrame(index=df.index)
    close = df['close']
    volume = df['volume']
    high = df['high']
    low = df['low']

    # Fast RSI (5, 9)
    for p in [5, 9]:
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(p).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(p).mean()
        rs = gain / (loss + 1e-10)
        features[f'rsi_{p}'] = 100 - (100 / (1 + rs))

    # Fast EMA crossovers
    features['ema_5'] = close.ewm(span=5).mean()
    features['ema_13'] = close.ewm(span=13).mean()
    features['ema_cross'] = (features['ema_5'] - features['ema_13']) / close * 100

    # Micro momentum (1-3 bar)
    features['return_1'] = close.pct_change(1)
    features['return_2'] = close.pct_change(2)
    features['return_3'] = close.pct_change(3)

    # Volume spikes
    vol_sma = volume.rolling(10).mean()
    features['vol_spike'] = volume / (vol_sma + 1e-10)
    features['vol_accel'] = features['vol_spike'].diff()

    # Price range
    features['range_pct'] = (high - low) / close * 100
    features['body_pct'] = abs(close - df['open']) / close * 100
    features['upper_wick'] = (high - pd.concat([close, df['open']], axis=1).max(axis=1)) / close * 100
    features['lower_wick'] = (pd.concat([close, df['open']], axis=1).min(axis=1) - low) / close * 100

    # Volatility (fast)
    features['volatility_5'] = close.pct_change().rolling(5).std()
    features['volatility_10'] = close.pct_change().rolling(10).std()

    return features


def build_scalp_target(close, horizon=SCALP_HORIZON, tp=SCALP_TP_PCT, sl=SCALP_SL_PCT):
    """Binary target optimized for scalping."""
    target = pd.Series(0, index=close.index)
    for i in range(len(close) - horizon):
        entry = close.iloc[i]
        for j in range(1, horizon + 1):
            if i + j >= len(close):
                break
            ret = (close.iloc[i + j] - entry) / entry
            if ret >= tp:
                target.iloc[i] = 1
                break
            elif ret <= sl:
                break
    return target


def train_scalping():
    if not os.path.exists(DB_PATH):
        print("[WARN] No database. Creating placeholder results.")
        with open(os.path.join(MODELS_DIR, 'scalp_results.json'), 'w') as f:
            json.dump({"status": "no_data", "trained_at": datetime.now().isoformat()}, f, indent=2)
        return

    conn = sqlite3.connect(DB_PATH)
    pairs = pd.read_sql("SELECT DISTINCT pair FROM klines", conn)['pair'].tolist()
    print(f"Training scalping models for {len(pairs)} pairs...")

    results = {}
    for pair in pairs:
        df = pd.read_sql("SELECT * FROM klines WHERE pair = ? ORDER BY timestamp", conn, params=(pair,))
        if len(df) < 100:
            print(f"  [SKIP] {pair}: only {len(df)} bars")
            continue

        features = build_scalp_features(df)
        target = build_scalp_target(df['close'])
        combined = features.copy()
        combined['target'] = target
        combined = combined.dropna()

        if len(combined) < 50:
            continue

        X = combined.drop('target', axis=1)
        y = combined['target']
        split_idx = int(len(X) * 0.8)

        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s = scaler.transform(X_test)

        model = GradientBoostingClassifier(n_estimators=200, max_depth=4, learning_rate=0.05, subsample=0.8)
        model.fit(X_train_s, y_train)
        y_pred = model.predict(X_test_s)

        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, zero_division=0)
        f1 = f1_score(y_test, y_pred, zero_division=0)

        model_path = os.path.join(MODELS_DIR, f'{pair.replace("/", "_")}_scalp.pkl')
        joblib.dump(model, model_path)
        joblib.dump(scaler, os.path.join(MODELS_DIR, f'{pair.replace("/", "_")}_scalp_scaler.pkl'))

        results[pair] = {'accuracy': round(acc, 4), 'precision': round(prec, 4), 'f1': round(f1, 4)}
        print(f"  {pair}: acc={acc:.3f} prec={prec:.3f} f1={f1:.3f}")

    conn.close()

    summary = {'trained_at': datetime.now().isoformat(), 'pairs': len(results), 'results': results, 'status': 'complete',
               'config': {'tp': SCALP_TP_PCT, 'sl': SCALP_SL_PCT, 'horizon': SCALP_HORIZON}}
    with open(os.path.join(MODELS_DIR, 'scalp_results.json'), 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\nScalping training complete. {len(results)} pairs trained.")


if __name__ == '__main__':
    train_scalping()
