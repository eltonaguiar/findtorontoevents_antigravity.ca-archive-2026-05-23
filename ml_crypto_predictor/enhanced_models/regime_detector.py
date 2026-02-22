"""
Market Regime Detector — Adaptive Model Selection
===================================================
Detects 4 market regimes using K-Means clustering:
  - Bull + Low Volatility (trending up, calm)
  - Bull + High Volatility (trending up, choppy)
  - Bear + Low Volatility (trending down, calm)
  - Bear + High Volatility (trending down, panic)

The regime informs which model variant to prefer and
adjusts TP/SL multipliers dynamically.
"""

import json
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, Optional, Tuple
from datetime import datetime, timezone

from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
import joblib

from .config import REGIME_CONFIG, MODELS_DIR, DATA_DIR


class RegimeDetector:
    """
    Adaptive market regime detection using K-Means clustering.
    
    Features used for regime classification:
    - 20-day return (trend direction)
    - 20-day realized volatility (calm vs wild)
    - RSI-14 (momentum state)
    - ADX-14 (trend strength)
    """
    
    def __init__(self):
        self.model = None
        self.scaler = StandardScaler()
        self.regime_labels = REGIME_CONFIG["labels"]
        self.n_regimes = REGIME_CONFIG["n_regimes"]
        self._load_model()
    
    def _load_model(self):
        """Load saved regime model if exists."""
        model_path = MODELS_DIR / "regime_detector.joblib"
        scaler_path = MODELS_DIR / "regime_scaler.joblib"
        
        if model_path.exists() and scaler_path.exists():
            try:
                self.model = joblib.load(str(model_path))
                self.scaler = joblib.load(str(scaler_path))
                print("[RegimeDetector] Loaded saved model")
            except Exception:
                self.model = None
    
    def _save_model(self):
        """Save trained regime model."""
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.model, str(MODELS_DIR / "regime_detector.joblib"))
        joblib.dump(self.scaler, str(MODELS_DIR / "regime_scaler.joblib"))
    
    def _compute_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute regime classification features from OHLCV data.
        
        Returns DataFrame with columns: [return_20d, volatility_20d, rsi_14, adx_14]
        """
        close = df["close"]
        high = df["high"]
        low = df["low"]
        
        features = pd.DataFrame(index=df.index)
        
        # 1. Trend: 20-day return
        features["return_20d"] = close.pct_change(20) * 100
        
        # 2. Volatility: 20-day realized vol (annualized)
        log_returns = np.log(close / close.shift(1))
        features["volatility_20d"] = log_returns.rolling(20).std() * np.sqrt(252) * 100
        
        # 3. RSI-14
        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = (-delta).clip(lower=0)
        avg_gain = gain.ewm(alpha=1/14, min_periods=14).mean()
        avg_loss = loss.ewm(alpha=1/14, min_periods=14).mean()
        rs = avg_gain / (avg_loss + 1e-10)
        features["rsi_14"] = 100 - (100 / (1 + rs))
        
        # 4. ADX-14
        up_move = high.diff()
        down_move = -low.diff()
        plus_dm = pd.Series(np.where((up_move > down_move) & (up_move > 0), up_move, 0), index=high.index)
        minus_dm = pd.Series(np.where((down_move > up_move) & (down_move > 0), down_move, 0), index=high.index)
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs()
        ], axis=1).max(axis=1)
        atr_14 = tr.rolling(14).mean()
        plus_di = 100 * plus_dm.ewm(span=14).mean() / (atr_14 + 1e-10)
        minus_di = 100 * minus_dm.ewm(span=14).mean() / (atr_14 + 1e-10)
        dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di + 1e-10)
        features["adx_14"] = dx.ewm(span=14).mean()
        
        return features.dropna()
    
    def train(self, btc_df: pd.DataFrame):
        """
        Train regime detector on BTC data (BTC drives overall market regime).
        
        Should be called with at least 1 year of daily BTC data.
        """
        features = self._compute_features(btc_df)
        
        if len(features) < 100:
            print("[RegimeDetector] Insufficient data for training")
            return
        
        X = features.values
        X_scaled = self.scaler.fit_transform(X)
        
        self.model = KMeans(
            n_clusters=self.n_regimes,
            init="k-means++",
            n_init=10,
            max_iter=300,
            random_state=42,
        )
        self.model.fit(X_scaled)
        
        # Label clusters by analyzing centroid characteristics
        centroids = self.scaler.inverse_transform(self.model.cluster_centers_)
        
        # Sort by return (column 0): negative = bear, positive = bull
        # Then by volatility (column 1): low vs high
        cluster_info = []
        for i, centroid in enumerate(centroids):
            cluster_info.append({
                "cluster": i,
                "return_20d": centroid[0],
                "volatility_20d": centroid[1],
                "rsi_14": centroid[2],
                "adx_14": centroid[3],
            })
        
        # Assign labels based on return + volatility
        sorted_clusters = sorted(cluster_info, key=lambda x: (x["return_20d"], x["volatility_20d"]))
        
        self._save_model()
        
        # Report
        labels = self.model.labels_
        print(f"[RegimeDetector] Trained on {len(features)} samples")
        for i, info in enumerate(cluster_info):
            count = (labels == i).sum()
            pct = count / len(labels) * 100
            print(f"  Regime {i}: return={info['return_20d']:.1f}%, "
                  f"vol={info['volatility_20d']:.1f}%, "
                  f"rsi={info['rsi_14']:.0f}, adx={info['adx_14']:.0f} "
                  f"({count} samples, {pct:.0f}%)")
    
    def detect_current_regime(self, df: pd.DataFrame) -> Dict:
        """
        Detect current market regime from latest OHLCV data.
        
        Returns: {
            regime_id: int,
            regime_label: str,
            confidence: float (0-1),
            features: dict,
            recommendations: dict,
        }
        """
        if self.model is None:
            return {
                "regime_id": -1,
                "regime_label": "unknown",
                "confidence": 0.0,
                "recommendations": self._default_recommendations(),
            }
        
        features = self._compute_features(df)
        if features.empty:
            return {
                "regime_id": -1,
                "regime_label": "unknown",
                "confidence": 0.0,
                "recommendations": self._default_recommendations(),
            }
        
        latest = features.iloc[-1:].values
        latest_scaled = self.scaler.transform(latest)
        
        regime_id = int(self.model.predict(latest_scaled)[0])
        
        # Distance to centroid = inverse confidence proxy
        distances = self.model.transform(latest_scaled)[0]
        min_dist = distances[regime_id]
        max_dist = distances.max()
        confidence = 1.0 - (min_dist / (max_dist + 1e-10))
        
        # Get centroid characteristics
        centroid = self.scaler.inverse_transform(self.model.cluster_centers_[regime_id:regime_id+1])[0]
        
        # Determine label
        is_bull = centroid[0] > 0  # positive return
        is_high_vol = centroid[1] > np.median(
            self.scaler.inverse_transform(self.model.cluster_centers_)[:, 1]
        )
        
        if is_bull and not is_high_vol:
            label = "bull_low_vol"
        elif is_bull and is_high_vol:
            label = "bull_high_vol"
        elif not is_bull and not is_high_vol:
            label = "bear_low_vol"
        else:
            label = "bear_high_vol"
        
        return {
            "regime_id": regime_id,
            "regime_label": label,
            "confidence": round(confidence, 3),
            "features": {
                "return_20d": round(float(features.iloc[-1]["return_20d"]), 2),
                "volatility_20d": round(float(features.iloc[-1]["volatility_20d"]), 2),
                "rsi_14": round(float(features.iloc[-1]["rsi_14"]), 1),
                "adx_14": round(float(features.iloc[-1]["adx_14"]), 1),
            },
            "recommendations": self._regime_recommendations(label),
        }
    
    def _regime_recommendations(self, label: str) -> Dict:
        """Per-regime model and TP/SL recommendations."""
        recommendations = {
            "bull_low_vol": {
                "preferred_model": "B_lightgbm",
                "tp_adjustment": 1.2,
                "sl_adjustment": 0.8,
                "position_size_mult": 1.2,
                "strategy_note": "Trending market — wider TP, tighter SL, larger positions",
            },
            "bull_high_vol": {
                "preferred_model": "A_xgboost",
                "tp_adjustment": 1.5,
                "sl_adjustment": 1.2,
                "position_size_mult": 0.8,
                "strategy_note": "Volatile uptrend — wider everything, smaller positions",
            },
            "bear_low_vol": {
                "preferred_model": "C_random_forest",
                "tp_adjustment": 0.8,
                "sl_adjustment": 0.6,
                "position_size_mult": 0.5,
                "strategy_note": "Grinding down — tight TP, tight SL, small positions",
            },
            "bear_high_vol": {
                "preferred_model": "D_ensemble_stack",
                "tp_adjustment": 0.7,
                "sl_adjustment": 1.5,
                "position_size_mult": 0.3,
                "strategy_note": "Panic mode — very tight TP, wide SL for stops, tiny positions",
            },
        }
        return recommendations.get(label, self._default_recommendations())
    
    def _default_recommendations(self) -> Dict:
        return {
            "preferred_model": "D_ensemble_stack",
            "tp_adjustment": 1.0,
            "sl_adjustment": 1.0,
            "position_size_mult": 1.0,
            "strategy_note": "Default regime — balanced approach",
        }
