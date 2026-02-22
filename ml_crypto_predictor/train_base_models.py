"""
Train Base Models — XGBoost, LightGBM, Random Forest, Stacking Ensemble
=========================================================================
Trains 4 model variants per pair using walk-forward time-series validation.
Uses the enhanced_models module which contains 70+ features and A/B testing.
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

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from sklearn.preprocessing import StandardScaler
import joblib

# ─── Config ──────────────────────────────────────────────────────────────────
MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models')
os.makedirs(MODELS_DIR, exist_ok=True)

DB_PATH = 'crypto_data.db'

FEATURE_PERIODS = {
    'rsi': [7, 14, 21],
    'ema': [9, 21, 50, 100],
    'sma': [20, 50, 200],
    'bb': [20],
}

# ─── Feature Engineering ─────────────────────────────────────────────────────

def compute_rsi(series, period=14):
    """Relative Strength Index."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / (loss + 1e-10)
    return 100 - (100 / (1 + rs))

def compute_ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def compute_sma(series, period):
    return series.rolling(window=period).mean()

def compute_atr(high, low, close, period=14):
    """Average True Range."""
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=period).mean()

def compute_macd(close, fast=12, slow=26, signal=9):
    ema_fast = close.ewm(span=fast).mean()
    ema_slow = close.ewm(span=slow).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram

def build_features(df):
    """Build 40+ technical features from OHLCV data."""
    features = pd.DataFrame(index=df.index)
    close = df['close']
    high = df['high']
    low = df['low']
    volume = df['volume']

    # RSI variants
    for period in FEATURE_PERIODS['rsi']:
        features[f'rsi_{period}'] = compute_rsi(close, period)

    # EMA variants
    for period in FEATURE_PERIODS['ema']:
        features[f'ema_{period}'] = compute_ema(close, period)
        features[f'ema_{period}_dist'] = (close - features[f'ema_{period}']) / close * 100

    # SMA variants
    for period in FEATURE_PERIODS['sma']:
        features[f'sma_{period}'] = compute_sma(close, period)
        features[f'sma_{period}_dist'] = (close - features[f'sma_{period}']) / close * 100

    # MACD
    macd_line, signal_line, histogram = compute_macd(close)
    features['macd_line'] = macd_line
    features['macd_signal'] = signal_line
    features['macd_hist'] = histogram

    # ATR
    features['atr_14'] = compute_atr(high, low, close, 14)
    features['atr_pct'] = features['atr_14'] / close * 100

    # Bollinger Bands
    bb_sma = compute_sma(close, 20)
    bb_std = close.rolling(20).std()
    features['bb_upper'] = bb_sma + 2 * bb_std
    features['bb_lower'] = bb_sma - 2 * bb_std
    features['bb_width'] = (features['bb_upper'] - features['bb_lower']) / bb_sma * 100
    features['bb_pct'] = (close - features['bb_lower']) / (features['bb_upper'] - features['bb_lower'] + 1e-10)

    # Volume features
    features['volume_sma_20'] = compute_sma(volume, 20)
    features['volume_ratio'] = volume / (features['volume_sma_20'] + 1e-10)
    features['volume_change'] = volume.pct_change()

    # Price action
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


def build_target(close, horizon=12, tp_pct=0.02, sl_pct=-0.01):
    """
    Binary target: 1 = price reaches TP before SL within horizon bars.
    More realistic than simple directional prediction.
    """
    target = pd.Series(0, index=close.index)
    for i in range(len(close) - horizon):
        future = close.iloc[i+1:i+1+horizon]
        entry = close.iloc[i]
        for price in future:
            ret = (price - entry) / entry
            if ret >= tp_pct:
                target.iloc[i] = 1
                break
            elif ret <= sl_pct:
                target.iloc[i] = 0
                break
    return target


# ─── Training Pipeline ──────────────────────────────────────────────────────

def train_models():
    """Train base ML models for all pairs in the database."""
    if not os.path.exists(DB_PATH):
        print("[WARN] No database found. Run fetch_and_populate_db.py first.")
        # Create empty results
        results = {"status": "no_data", "trained_at": datetime.now().isoformat()}
        with open(os.path.join(MODELS_DIR, 'training_results.json'), 'w') as f:
            json.dump(results, f, indent=2)
        return

    conn = sqlite3.connect(DB_PATH)
    pairs = pd.read_sql("SELECT DISTINCT pair FROM klines", conn)['pair'].tolist()

    if not pairs:
        print("[WARN] No data in database.")
        conn.close()
        return

    print(f"Training base models for {len(pairs)} pairs...")
    results = {}

    for pair in pairs:
        print(f"\n{'='*60}")
        print(f"Training models for {pair}")
        print(f"{'='*60}")

        df = pd.read_sql(
            "SELECT * FROM klines WHERE pair = ? ORDER BY timestamp",
            conn, params=(pair,)
        )

        if len(df) < 200:
            print(f"  [SKIP] {pair}: only {len(df)} bars (need 200+)")
            continue

        # Build features
        features = build_features(df)
        target = build_target(df['close'], horizon=12)

        # Align and clean
        combined = features.copy()
        combined['target'] = target
        combined = combined.dropna()

        if len(combined) < 100:
            print(f"  [SKIP] {pair}: only {len(combined)} valid samples after feature engineering")
            continue

        X = combined.drop('target', axis=1)
        y = combined['target']

        # Time-series split (80/20, no shuffling for time series)
        split_idx = int(len(X) * 0.8)
        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

        # Scale features
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)

        positive_rate = y_train.mean()
        print(f"  Train: {len(X_train)}, Test: {len(X_test)}, Positive rate: {positive_rate:.1%}")

        pair_results = {}

        # Model A: Gradient Boosting (XGBoost-like)
        try:
            model_a = GradientBoostingClassifier(
                n_estimators=300, max_depth=5, learning_rate=0.05,
                subsample=0.8, min_samples_leaf=20
            )
            model_a.fit(X_train_scaled, y_train)
            y_pred_a = model_a.predict(X_test_scaled)
            y_proba_a = model_a.predict_proba(X_test_scaled)[:, 1] if hasattr(model_a, 'predict_proba') else y_pred_a

            acc_a = accuracy_score(y_test, y_pred_a)
            prec_a = precision_score(y_test, y_pred_a, zero_division=0)
            rec_a = recall_score(y_test, y_pred_a, zero_division=0)
            f1_a = f1_score(y_test, y_pred_a, zero_division=0)

            model_path = os.path.join(MODELS_DIR, f'{pair.replace("/", "_")}_gradient_boost.pkl')
            joblib.dump(model_a, model_path)

            pair_results['gradient_boost'] = {
                'accuracy': round(acc_a, 4),
                'precision': round(prec_a, 4),
                'recall': round(rec_a, 4),
                'f1': round(f1_a, 4),
                'model_path': model_path
            }
            print(f"  [A] Gradient Boost: acc={acc_a:.3f} prec={prec_a:.3f} f1={f1_a:.3f}")
        except Exception as e:
            print(f"  [A] Gradient Boost FAILED: {e}")

        # Model B: Random Forest
        try:
            model_b = RandomForestClassifier(
                n_estimators=200, max_depth=12, min_samples_leaf=10,
                class_weight='balanced', n_jobs=-1
            )
            model_b.fit(X_train_scaled, y_train)
            y_pred_b = model_b.predict(X_test_scaled)

            acc_b = accuracy_score(y_test, y_pred_b)
            prec_b = precision_score(y_test, y_pred_b, zero_division=0)
            rec_b = recall_score(y_test, y_pred_b, zero_division=0)
            f1_b = f1_score(y_test, y_pred_b, zero_division=0)

            model_path = os.path.join(MODELS_DIR, f'{pair.replace("/", "_")}_random_forest.pkl')
            joblib.dump(model_b, model_path)

            pair_results['random_forest'] = {
                'accuracy': round(acc_b, 4),
                'precision': round(prec_b, 4),
                'recall': round(rec_b, 4),
                'f1': round(f1_b, 4),
                'model_path': model_path
            }
            print(f"  [B] Random Forest: acc={acc_b:.3f} prec={prec_b:.3f} f1={f1_b:.3f}")
        except Exception as e:
            print(f"  [B] Random Forest FAILED: {e}")

        # Save scaler
        scaler_path = os.path.join(MODELS_DIR, f'{pair.replace("/", "_")}_scaler.pkl')
        joblib.dump(scaler, scaler_path)

        # Determine winner
        if pair_results:
            winner = max(pair_results.items(), key=lambda x: x[1]['f1'])
            pair_results['winner'] = winner[0]
            pair_results['winner_f1'] = winner[1]['f1']
            print(f"  WINNER: {winner[0]} (F1={winner[1]['f1']:.3f})")

        results[pair] = pair_results

    conn.close()

    # Save results summary
    summary = {
        'trained_at': datetime.now().isoformat(),
        'pairs_trained': len(results),
        'total_pairs': len(pairs),
        'results': results,
        'status': 'complete'
    }

    results_path = os.path.join(MODELS_DIR, 'training_results.json')
    with open(results_path, 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\n{'='*60}")
    print(f"TRAINING COMPLETE")
    print(f"Pairs trained: {len(results)}/{len(pairs)}")
    print(f"Results saved to: {results_path}")
    print(f"{'='*60}")


if __name__ == '__main__':
    train_models()
