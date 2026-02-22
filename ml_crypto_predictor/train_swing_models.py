"""
Train Swing Models — Optimized for 4h/1d timeframes
=====================================================
Swing-specific features: trend strength, support/resistance,
multi-day momentum, weekly patterns.
Targets: 3-5% TP with 1.5-2% SL.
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

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', 'swing')
os.makedirs(MODELS_DIR, exist_ok=True)
DB_PATH = 'crypto_data.db'

# Swing parameters
SWING_TP_PCT = 0.04    # 4% take profit
SWING_SL_PCT = -0.02   # 2% stop loss
SWING_HORIZON = 24     # 24 bars (24h for 1h data)


def build_swing_features(df):
    """Swing trade features — longer-term indicators."""
    features = pd.DataFrame(index=df.index)
    close = df['close']
    high = df['high']
    low = df['low']
    volume = df['volume']

    # Trend indicators (longer periods)
    for p in [14, 21, 50]:
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(p).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(p).mean()
        rs = gain / (loss + 1e-10)
        features[f'rsi_{p}'] = 100 - (100 / (1 + rs))

    # EMA Ribbon
    for p in [9, 21, 50, 100, 200]:
        ema = close.ewm(span=p).mean()
        features[f'ema_{p}_dist'] = (close - ema) / close * 100

    # Trend alignment score (how many EMAs are bullishly stacked)
    features['trend_score'] = sum([
        (close > close.ewm(span=p).mean()).astype(int) for p in [9, 21, 50, 100]
    ]) / 4

    # MACD (standard and slow)
    ema12 = close.ewm(span=12).mean()
    ema26 = close.ewm(span=26).mean()
    features['macd'] = ema12 - ema26
    features['macd_signal'] = features['macd'].ewm(span=9).mean()
    features['macd_hist'] = features['macd'] - features['macd_signal']

    # Multi-period returns
    for p in [5, 10, 20, 50]:
        features[f'return_{p}'] = close.pct_change(p)

    # Volatility regime
    features['volatility_20'] = close.pct_change().rolling(20).std()
    features['volatility_50'] = close.pct_change().rolling(50).std()
    features['vol_regime'] = features['volatility_20'] / (features['volatility_50'] + 1e-10)

    # Support/resistance proximity
    features['high_20'] = high.rolling(20).max()
    features['low_20'] = low.rolling(20).min()
    features['sr_position'] = (close - features['low_20']) / (features['high_20'] - features['low_20'] + 1e-10)

    # Volume trend
    features['vol_sma_20'] = volume.rolling(20).mean()
    features['vol_trend'] = volume / (features['vol_sma_20'] + 1e-10)
    features['vol_ma_slope'] = features['vol_sma_20'].pct_change(5)

    # ADX approximation (trend strength)
    tr = pd.concat([high - low, abs(high - close.shift(1)), abs(low - close.shift(1))], axis=1).max(axis=1)
    features['atr_14'] = tr.rolling(14).mean()
    features['atr_pct'] = features['atr_14'] / close * 100

    return features


def build_swing_target(close, horizon=SWING_HORIZON, tp=SWING_TP_PCT, sl=SWING_SL_PCT):
    """Binary target for swing trades."""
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


def train_swing():
    if not os.path.exists(DB_PATH):
        print("[WARN] No database. Creating placeholder results.")
        with open(os.path.join(MODELS_DIR, 'swing_results.json'), 'w') as f:
            json.dump({"status": "no_data", "trained_at": datetime.now().isoformat()}, f, indent=2)
        return

    conn = sqlite3.connect(DB_PATH)
    pairs = pd.read_sql("SELECT DISTINCT pair FROM klines", conn)['pair'].tolist()
    print(f"Training swing models for {len(pairs)} pairs...")

    results = {}
    for pair in pairs:
        df = pd.read_sql("SELECT * FROM klines WHERE pair = ? ORDER BY timestamp", conn, params=(pair,))
        if len(df) < 300:
            print(f"  [SKIP] {pair}: only {len(df)} bars (need 300+)")
            continue

        features = build_swing_features(df)
        target = build_swing_target(df['close'])
        combined = features.copy()
        combined['target'] = target
        combined = combined.dropna()

        if len(combined) < 100:
            continue

        X = combined.drop('target', axis=1)
        y = combined['target']
        split_idx = int(len(X) * 0.8)

        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s = scaler.transform(X_test)

        # Ensemble of two models
        model_gb = GradientBoostingClassifier(n_estimators=300, max_depth=5, learning_rate=0.03, subsample=0.8)
        model_rf = RandomForestClassifier(n_estimators=200, max_depth=12, class_weight='balanced', n_jobs=-1)

        model_gb.fit(X_train_s, y_train)
        model_rf.fit(X_train_s, y_train)

        # Ensemble prediction (average probabilities)
        proba_gb = model_gb.predict_proba(X_test_s)[:, 1]
        proba_rf = model_rf.predict_proba(X_test_s)[:, 1]
        proba_ensemble = (proba_gb + proba_rf) / 2
        y_pred = (proba_ensemble >= 0.5).astype(int)

        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, zero_division=0)
        f1 = f1_score(y_test, y_pred, zero_division=0)

        # Save both models
        pair_clean = pair.replace("/", "_")
        joblib.dump(model_gb, os.path.join(MODELS_DIR, f'{pair_clean}_swing_gb.pkl'))
        joblib.dump(model_rf, os.path.join(MODELS_DIR, f'{pair_clean}_swing_rf.pkl'))
        joblib.dump(scaler, os.path.join(MODELS_DIR, f'{pair_clean}_swing_scaler.pkl'))

        results[pair] = {'accuracy': round(acc, 4), 'precision': round(prec, 4), 'f1': round(f1, 4)}
        print(f"  {pair}: acc={acc:.3f} prec={prec:.3f} f1={f1:.3f}")

    conn.close()

    summary = {'trained_at': datetime.now().isoformat(), 'pairs': len(results), 'results': results, 'status': 'complete',
               'config': {'tp': SWING_TP_PCT, 'sl': SWING_SL_PCT, 'horizon': SWING_HORIZON}}
    with open(os.path.join(MODELS_DIR, 'swing_results.json'), 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\nSwing training complete. {len(results)} pairs trained.")


if __name__ == '__main__':
    train_swing()
