"""
ALPHA_ENGINE — ML Signal Ranker (Phase 3 Enhanced)
====================================================
LightGBM / XGBoost ensemble (with RandomForest fallback) that learns from
closed picks to predict win probability for new signals.

Features: 33 engineered features per signal (Phase 3: +5 new, +1 SG, +2 VPIN/LunarCrush).
Model: XGBoost primary, LightGBM secondary, RandomForest fallback.
Meta-labeling: probability gate at 0.65 suppresses low-confidence signals.
Fallback: Heuristic scoring when < 50 closed picks (cold start).

Phase 3 additions (2026-03-14):
  - hour_of_day_cos: cyclic encoding of hour (captures funding settlement windows)
  - hour_of_day_sin: complement cyclic encoding for full 24h representation
  - ema_position: normalized distance from EMA-200 (-1 to 1)
  - XGBoost model option (preferred over LightGBM per AG/Kilo consensus)
  - Regime-aware heuristic scoring (SHORT bias bonus in bear markets)
  - orderbook_imbalance: live OBI from Binance L2 depth [-1, +1]
  - cvd_divergence: stub for Phase 3b CVD divergence detection (Grok P0)

Training is automatic: triggers when enough data accumulates.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from config import DATA_DIR, ML_MODEL_PATH, ML_WEIGHTS_PATH

# ---------------------------------------------------------------------------
# Model availability checks (XGBoost > LightGBM > sklearn RF)
# ---------------------------------------------------------------------------
try:
    import xgboost as xgb
    _HAS_XGBOOST = True
except ImportError:
    _HAS_XGBOOST = False

try:
    import lightgbm as lgb
    _HAS_LIGHTGBM = True
except ImportError:
    _HAS_LIGHTGBM = False

try:
    from scipy.signal import savgol_filter
    _HAS_SCIPY = True
except ImportError:
    _HAS_SCIPY = False

# ---------------------------------------------------------------------------
# Savitzky-Golay smoothing helper
# ---------------------------------------------------------------------------
def smooth_price_series(prices: list | np.ndarray, window: int = 7,
                        polyorder: int = 2) -> np.ndarray:
    """
    Apply Savitzky-Golay filter to a price series for noise reduction.

    Returns the smoothed series as a numpy array.  Falls back to the raw
    series (as float64 ndarray) when scipy is unavailable or the input is
    too short for the requested window.
    """
    arr = np.asarray(prices, dtype=np.float64)
    if not _HAS_SCIPY or len(arr) < window:
        return arr
    # Window must be odd for savgol_filter
    if window % 2 == 0:
        window += 1
    return savgol_filter(arr, window_length=window, polyorder=polyorder)


# Meta-labeling: signals with predicted win probability below this gate
# are suppressed (scored below the scanner's MIN_ML_SCORE = 0.50 threshold).
META_LABEL_PROBABILITY_GATE = 0.65


# ---------------------------------------------------------------------------
# Timestamp helpers for time-of-day features
# ---------------------------------------------------------------------------
def _parse_signal_ts(signal: dict) -> Optional[datetime]:
    """Return a datetime from any timestamp field in the signal, or None."""
    for key in ("generated_at", "entry_time", "created_at", "timestamp"):
        val = signal.get(key)
        if val:
            try:
                if isinstance(val, datetime):
                    return val
                # ISO string
                return datetime.fromisoformat(str(val).replace("Z", "+00:00"))
            except Exception:
                continue
    return None


def _ts_hour(signal: dict) -> float:
    """Hour-of-day (UTC) when the signal was generated, 0-23. Falls back to current hour."""
    ts = _parse_signal_ts(signal)
    return float((ts or datetime.now(timezone.utc)).hour)


def _ts_dow(signal: dict) -> float:
    """Day-of-week (Mon=0 … Sun=6) when the signal was generated. Falls back to today."""
    ts = _parse_signal_ts(signal)
    return float((ts or datetime.now(timezone.utc)).weekday())


class MLSignalRanker:
    """Learns from trade outcomes to rank future signals."""

    MIN_SAMPLES_TO_TRAIN = 50
    FEATURES = [
        "strategy_encoded",     # label-encoded strategy name
        "category_encoded",     # crypto/forex/stock/penny/meme -> int
        "confidence",           # strategy's raw confidence
        "rsi_at_entry",         # RSI at signal time
        "volume_ratio",         # volume vs 20d average
        "risk_reward",          # TP/SL ratio
        "atr_at_entry",         # normalized ATR
        "hour_of_day",          # 0-23 (when signal was generated)
        "day_of_week",          # 0-6
        "regime_encoded",       # bull=1, neutral=0, bear=-1
        "entry_distance_sma",   # price distance from 200d SMA (normalized)
        "strategy_win_rate",    # strategy's historical win rate
        "strategy_sharpe",      # strategy's historical Sharpe
        "strategy_closed_picks", # how many picks this strategy has closed
        "pnl_momentum",         # strategy's recent PnL trend
        "signal_convergence",   # how many strategies agree on this symbol
        "category_momentum",    # recent performance of this asset category
        "bb_pct_b",             # Bollinger %B at entry
        "spread_pct",           # (ask-bid)/mid estimate
        "wick_ratio",           # upper+lower wick / total candle range
        "consecutive_losses",   # strategy's recent consecutive loss count
        "strategy_pnl_last10",  # normalized P/L of last 10 trades
        "market_fear_greed",    # Fear & Greed index normalized 0-1
        "funding_rate",         # Binance perp funding rate
        "entry_distance_vwap",  # distance from VWAP normalized
        # --- Phase 3 additions (2026-03-14) ---
        "hour_of_day_cos",      # cos(2*pi*hour/24) — cyclic hour encoding
        "hour_of_day_sin",      # sin(2*pi*hour/24) — complement for full cycle
        "ema_position",         # normalized distance from EMA-200 (-1 to 1)
        "orderbook_imbalance",  # OBI from Binance L2 depth [-1, +1] (Phase 3)
        "cvd_divergence",       # CVD divergence stub [-1, +1] (Phase 3b — Grok P0)
        "smoothed_momentum",    # Savitzky-Golay smoothed price derivative [-1, +1]
        # --- Phase 4 features: VPIN + LunarCrush (2026-03-15) ---
        "vpin",                 # Volume-Sync Prob Informed Trading [0, 1] (Easley et al. 2012)
        "galaxy_score",         # LunarCrush Galaxy Score [0, 100] normalized to [0, 1]
    ]

    CATEGORY_MAP = {"crypto": 0, "forex": 1, "stock": 2, "penny": 3, "meme": 4}
    REGIME_MAP = {"bull": 1, "neutral": 0, "bear": -1, "risk_on": 1, "risk_off": -1}

    def __init__(self):
        self.model = None
        self.strategy_encoder: dict[str, int] = {}
        self.is_trained = False
        self._load_model()

    def _load_model(self):
        """Load saved model if exists."""
        if ML_MODEL_PATH.exists():
            try:
                import joblib
                saved = joblib.load(str(ML_MODEL_PATH))
                self.model = saved["model"]
                self.strategy_encoder = saved["strategy_encoder"]
                self.is_trained = True
            except Exception:
                self.is_trained = False

    def train(self, db) -> dict:
        """
        Train on closed picks from the database.
        Returns training metrics.

        Automatically imports closed picks from JSON if the DB is empty
        (common on CI where the SQLite DB is ephemeral).
        """
        df = db.get_ml_training_data()

        # If DB has insufficient data, try importing from closed_picks.json
        if len(df) < self.MIN_SAMPLES_TO_TRAIN:
            if hasattr(db, "import_closed_picks_json"):
                imported = db.import_closed_picks_json()
                if imported > 0:
                    print(f"  [ML] Imported {imported} closed picks from JSON into DB")
                    df = db.get_ml_training_data()

        if len(df) < self.MIN_SAMPLES_TO_TRAIN:
            return {
                "status": "insufficient_data",
                "samples": len(df),
                "required": self.MIN_SAMPLES_TO_TRAIN,
            }

        # Build strategy encoder
        strategies = df["strategy"].unique()
        self.strategy_encoder = {s: i for i, s in enumerate(strategies)}

        # Engineer features
        X, y = self._build_features(df, db)
        if len(X) < self.MIN_SAMPLES_TO_TRAIN:
            return {"status": "insufficient_features", "samples": len(X)}

        # Train model — LightGBM primary, RandomForest fallback
        from sklearn.model_selection import cross_val_score
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler

        # 80/20 chronological split (no random shuffle — time-series data)
        split_idx = int(len(X) * 0.8)
        X_train, X_val = X[:split_idx], X[split_idx:]
        y_train, y_val = y[:split_idx], y[split_idx:]

        if _HAS_XGBOOST:
            # XGBoost preferred: better categorical handling, GPU support
            # Per AG v121 + Kilo ML audit consensus
            estimator = xgb.XGBClassifier(
                n_estimators=300,
                max_depth=6,
                learning_rate=0.05,
                subsample=0.8,
                colsample_bytree=0.8,
                scale_pos_weight=max(1, sum(y == 0) / max(1, sum(y == 1))),
                random_state=42,
                n_jobs=-1,
                verbosity=0,
                eval_metric="logloss",
            )
            model_type = "xgboost"
            step_name = "xgb"
        elif _HAS_LIGHTGBM:
            estimator = lgb.LGBMClassifier(
                n_estimators=300,
                max_depth=6,
                learning_rate=0.05,
                num_leaves=31,
                min_child_samples=5,
                subsample=0.8,
                colsample_bytree=0.8,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
                verbose=-1,
            )
            model_type = "lightgbm"
            step_name = "lgbm"
        else:
            from sklearn.ensemble import RandomForestClassifier
            estimator = RandomForestClassifier(
                n_estimators=200,
                max_depth=8,
                min_samples_split=5,
                min_samples_leaf=2,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
            )
            model_type = "random_forest"
            step_name = "rf"

        # Wrap in Pipeline with StandardScaler so features are on the same scale
        self.model = Pipeline([
            ("scaler", StandardScaler()),
            (step_name, estimator),
        ])

        # Cross-validation on training split using ROC-AUC (correct for imbalanced data)
        cv_scores = cross_val_score(
            self.model, X_train, y_train,
            cv=min(5, len(X_train) // 10),
            scoring="roc_auc",
        )

        # Fit on all data (train+val) after CV
        self.model.fit(X, y)
        self.is_trained = True

        # Save model
        import joblib
        ML_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({
            "model": self.model,
            "strategy_encoder": self.strategy_encoder,
            "trained_at": datetime.now(timezone.utc).isoformat(),
            "samples": len(X),
        }, str(ML_MODEL_PATH))

        # Feature importance (access through Pipeline step)
        trained_estimator = self.model.named_steps[step_name]
        importances = dict(zip(self.FEATURES[:X.shape[1]],
                               trained_estimator.feature_importances_.tolist()))

        metrics = {
            "status": "trained",
            "model_type": model_type,
            "samples": len(X),
            "cv_roc_auc": round(float(cv_scores.mean()), 4),
            "cv_std": round(float(cv_scores.std()), 4),
            "feature_importance": {k: round(v, 4) for k, v in
                                   sorted(importances.items(), key=lambda x: -x[1])[:8]},
        }

        # Save weights
        self._save_weights(db)
        return metrics

    def _build_features(self, df: pd.DataFrame, db) -> tuple[np.ndarray, np.ndarray]:
        """Build feature matrix from closed picks.

        Enriches each row with data from extra_json (funding_rate,
        orderbook_imbalance, regime details, etc.) so the ML model
        trains on real feature values instead of defaults.
        """
        features_list = []
        labels = []

        # Get strategy stats for strategy-level features
        stats_cache: dict[str, dict] = {}

        for _, row in df.iterrows():
            strat = row["strategy"]
            if strat not in stats_cache:
                stats_cache[strat] = db.compute_strategy_stats(strat)

            stats = stats_cache[strat]

            # Build enriched signal dict from row + extra_json
            signal = row.to_dict()
            extra_json_raw = signal.pop("extra_json", None)
            if extra_json_raw:
                try:
                    extra = (json.loads(extra_json_raw)
                             if isinstance(extra_json_raw, str)
                             else extra_json_raw)
                    if isinstance(extra, dict):
                        # Merge extra fields into signal dict (don't overwrite
                        # existing non-None values from the main columns)
                        for k, v in extra.items():
                            if signal.get(k) is None:
                                signal[k] = v
                except (json.JSONDecodeError, TypeError, ValueError):
                    pass

            feat = self._signal_to_features(signal, stats)
            if feat is not None:
                features_list.append(feat)
                # Triple-barrier labeling:
                #   WON (TP hit) -> 1, LOST (SL hit) -> 0,
                #   TIME_EXPIRY -> 1 if pnl_pct > 0 else 0
                status = row.get("status", "")
                if status == "WON":
                    label = 1
                elif status == "LOST":
                    label = 0
                else:
                    # TIME_EXPIRY or other — use realized PnL
                    pnl = float(row.get("pnl_pct", 0) or 0)
                    label = 1 if pnl > 0 else 0
                labels.append(label)

        if not features_list:
            return np.array([]), np.array([])

        return np.array(features_list), np.array(labels)

    def _signal_to_features(self, signal: dict,
                            strategy_stats: Optional[dict] = None) -> Optional[np.ndarray]:
        """Convert a signal dict to a feature vector."""
        try:
            strat = signal.get("strategy", "")
            cat = signal.get("category", "")

            feat = [
                self.strategy_encoder.get(strat, -1),
                self.CATEGORY_MAP.get(cat, 2),
                signal.get("confidence", 0.5) or 0.5,
                (signal.get("rsi_at_entry", 50) or 50) / 100.0,
                min(signal.get("volume_ratio", 1.0) or 1.0, 10.0) / 10.0,
                min(signal.get("risk_reward", 1.5) or 1.5, 5.0) / 5.0,
                min(signal.get("atr_at_entry", 0) or 0, 1000) / 1000.0,
                _ts_hour(signal) / 23.0,   # hour_of_day from timestamp (0-1)
                _ts_dow(signal) / 6.0,    # day_of_week from timestamp (0-1)
                self.REGIME_MAP.get(signal.get("regime_at_entry", "neutral") or "neutral", 0),
                0.0,  # entry_distance_sma placeholder
                (strategy_stats or {}).get("win_rate", 0.5),
                min(max((strategy_stats or {}).get("sharpe", 0), -3), 3) / 3.0,
                min((strategy_stats or {}).get("closed_picks", 0), 100) / 100.0,
                0.0,  # pnl_momentum placeholder
                0.0,  # signal_convergence placeholder
                0.0,  # category_momentum placeholder
                0.5,  # bb_pct_b placeholder
                # --- 7 new features (v2) ---
                max(0, min(signal.get("spread_pct", 0.001) or 0.001, 0.05)),
                max(0, min(signal.get("wick_ratio", 0.5) or 0.5, 1.0)),
                min(signal.get("consecutive_losses", 0) or 0, 20) / 20.0,
                max(-1, min(signal.get("strategy_pnl_last10", 0) or 0, 1)),
                max(0, min(signal.get("market_fear_greed", 0.5) or 0.5, 1.0)),
                max(-0.01, min(signal.get("funding_rate", 0) or 0, 0.01)) / 0.01,
                max(-1, min(signal.get("entry_distance_vwap", 0) or 0, 1)),
                # --- Phase 3 features ---
                math.cos(2 * math.pi * _ts_hour(signal) / 24.0),  # hour_of_day_cos
                math.sin(2 * math.pi * _ts_hour(signal) / 24.0),  # hour_of_day_sin
                max(-1, min(signal.get("ema_position", 0) or 0, 1)),  # ema_position
                max(-1, min(signal.get("orderbook_imbalance", 0) or 0, 1)),  # OBI
                max(-1, min(signal.get("cvd_divergence", 0) or 0, 1)),  # CVD stub (Phase 3b)
                # --- Savitzky-Golay smoothed momentum ---
                self._compute_smoothed_momentum(signal),
                # --- Phase 4: VPIN + LunarCrush ---
                max(0, min(signal.get("vpin", 0) or 0, 1)),  # VPIN [0, 1]
                max(0, min((signal.get("galaxy_score", 50) or 50) / 100.0, 1)),  # Galaxy [0-100] -> [0, 1]
            ]
            return np.array(feat, dtype=np.float64)
        except Exception:
            return None

    @staticmethod
    def _compute_smoothed_momentum(signal: dict) -> float:
        """
        Compute normalized first-derivative of Savitzky-Golay smoothed prices.

        Looks for raw price data in the signal dict under keys:
        'close_prices', 'prices', or 'price_history'.
        Returns a value in [-1, 1].  Defaults to 0.0 when no price data
        is available or the series is too short.
        """
        prices = None
        for key in ("close_prices", "prices", "price_history"):
            val = signal.get(key)
            if val is not None and len(val) >= 3:
                prices = val
                break

        if prices is None:
            return 0.0

        try:
            arr = np.asarray(prices, dtype=np.float64)
            # Need at least 3 points for any meaningful derivative
            if len(arr) < 3:
                return 0.0

            smoothed = smooth_price_series(arr, window=min(7, len(arr) if len(arr) % 2 == 1 else len(arr) - 1), polyorder=min(2, len(arr) - 1))
            # First derivative: rate of change of smoothed series
            derivative = np.diff(smoothed)
            # Use the last derivative value (most recent momentum)
            last_deriv = derivative[-1]
            # Normalize by the mean absolute price to get a scale-independent value
            mean_price = np.mean(np.abs(arr))
            if mean_price == 0:
                return 0.0
            normalized = last_deriv / mean_price
            # Clamp to [-1, 1]
            return float(max(-1.0, min(1.0, normalized)))
        except Exception:
            return 0.0

    def score_signal(self, signal: dict, strategy_stats: Optional[dict] = None,
                     convergence: int = 0) -> float:
        """
        Score a new signal.
        Returns win probability 0.0-1.0.
        Uses ML model if trained, heuristic fallback otherwise.
        """
        if self.is_trained and self.model is not None:
            feat = self._signal_to_features(signal, strategy_stats)
            if feat is not None:
                try:
                    proba = self.model.predict_proba(feat.reshape(1, -1))[0]
                    win_prob = float(proba[1]) if len(proba) > 1 else float(proba[0])
                    # Meta-labeling gate: if model says < 65% win probability, suppress signal
                    if win_prob < META_LABEL_PROBABILITY_GATE:
                        return win_prob * 0.5  # Reduce score below MIN_ML_SCORE threshold
                    return win_prob
                except Exception:
                    pass

        # Heuristic fallback
        return self._heuristic_score(signal, strategy_stats, convergence)

    def _heuristic_score(self, signal: dict,
                         strategy_stats: Optional[dict] = None,
                         convergence: int = 0) -> float:
        """
        Heuristic scoring when ML model is not yet trained.
        Phase 3: regime-aware + funding rate + time-of-day adjustments.
        """
        score = 0.50  # Base

        # Confidence from strategy
        conf = signal.get("confidence", 0.5) or 0.5
        score += (conf - 0.5) * 0.3

        # Risk/reward bonus
        rr = signal.get("risk_reward", 1.5) or 1.5
        if rr > 3.0:
            score += 0.10
        elif rr > 2.0:
            score += 0.05

        # RSI sweet spot (30-60 for buys = not overbought, not in freefall)
        rsi_val = signal.get("rsi_at_entry", 50) or 50
        if 30 <= rsi_val <= 55:
            score += 0.05
        elif rsi_val > 75:
            score -= 0.10

        # Volume confirmation
        vol_r = signal.get("volume_ratio", 1.0) or 1.0
        if vol_r > 2.0:
            score += 0.05

        # Strategy track record
        if strategy_stats:
            wr = strategy_stats.get("win_rate", 0)
            if wr > 0.6:
                score += 0.08
            elif wr > 0.5:
                score += 0.04
            sharpe = strategy_stats.get("sharpe", 0)
            if sharpe > 1.0:
                score += 0.05

        # Signal convergence (multiple strategies agree)
        score += convergence * 0.03

        # --- Phase 3 heuristic enhancements ---

        # Regime alignment bonus: SHORT signals in bear regime get +0.08
        regime = (signal.get("regime_at_entry") or "neutral").lower()
        direction = (signal.get("signal_type") or signal.get("direction") or "").upper()
        if regime in ("bear", "risk_off") and direction == "SHORT":
            score += 0.08
        elif regime in ("bull", "risk_on") and direction in ("BUY", "LONG"):
            score += 0.08
        elif regime in ("bear", "risk_off") and direction in ("BUY", "LONG"):
            score -= 0.12  # Penalize counter-regime LONGs (Phase 1 lesson)

        # Funding rate signal: positive funding + SHORT = bonus (crowded longs)
        funding = signal.get("funding_rate", 0) or 0
        if funding > 0.0001 and direction == "SHORT":
            score += 0.06  # Fade crowded longs
        elif funding < -0.0001 and direction in ("BUY", "LONG"):
            score += 0.06  # Fade crowded shorts

        # Time-of-day: funding settlement hours (00, 08, 16 UTC) = predictable vol
        hour = _ts_hour(signal)
        if hour in (0, 8, 16):
            score += 0.03  # Settlement windows = more predictable moves
        elif 6 <= hour <= 8:
            score -= 0.03  # Low liquidity Asian gap = noise

        return max(0.0, min(1.0, round(score, 3)))

    def _save_weights(self, db):
        """Save per-strategy ML weights for external consumption."""
        weights = {}
        strategies = set()

        # Get all strategy stats
        all_stats = db.get_all_strategy_stats()
        for stat in all_stats:
            strat = stat["strategy"]
            strategies.add(strat)
            weights[strat] = {
                "win_rate": stat.get("win_rate", 0),
                "sharpe": stat.get("sharpe", 0),
                "closed_picks": stat.get("closed_picks", 0),
                "ml_rank": 0,  # Will be set below
            }

        # Rank by Sharpe (higher = better)
        ranked = sorted(weights.items(), key=lambda x: x[1].get("sharpe", 0), reverse=True)
        for rank, (strat, _) in enumerate(ranked):
            weights[strat]["ml_rank"] = rank + 1

        ML_WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(ML_WEIGHTS_PATH, "w") as f:
            json.dump({
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "model_trained": self.is_trained,
                "weights": weights,
            }, f, indent=2)

    def get_ranking(self, db) -> list[dict]:
        """Get strategy ranking by ML-informed score."""
        all_stats = db.get_all_strategy_stats()
        if not all_stats:
            return []

        for stat in all_stats:
            fake_signal = {
                "strategy": stat["strategy"],
                "confidence": stat.get("win_rate", 0.5),
                "rsi_at_entry": 50,
                "volume_ratio": 1.0,
                "risk_reward": 2.0,
            }
            stat["ml_score"] = self.score_signal(fake_signal, stat)

        return sorted(all_stats, key=lambda x: x.get("ml_score", 0), reverse=True)


# ---------------------------------------------------------------------------
# Module self-test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print(f"XGBoost available: {_HAS_XGBOOST}")
    print(f"LightGBM available: {_HAS_LIGHTGBM}")
    print(f"Probability gate: {META_LABEL_PROBABILITY_GATE}")
    print(f"Feature count: {len(MLSignalRanker.FEATURES)}")
    print(f"Phase 3 features: hour_cos, hour_sin, ema_pos, obi, cvd_stub, smoothed_momentum")
    print(f"Scipy available: {_HAS_SCIPY}")
    ranker = MLSignalRanker()

    # Test 1: SHORT in bear regime with positive funding (should score HIGH)
    test_short = {
        "strategy": "regime_momentum_short_v2",
        "category": "crypto",
        "confidence": 0.86,
        "rsi_at_entry": 55,
        "volume_ratio": 2.3,
        "risk_reward": 2.1,
        "funding_rate": 0.0005,
        "market_fear_greed": 0.16,
        "regime_at_entry": "bear",
        "signal_type": "SHORT",
        "ema_position": -0.15,
        "orderbook_imbalance": -0.45,  # ask pressure confirms SHORT
        "cvd_divergence": 0,           # stub — no data yet
    }
    score_short = ranker.score_signal(test_short)

    # Test 2: LONG in bear regime (should score LOW — Phase 1 lesson)
    test_long_bear = {
        "strategy": "rsi_bounce_long",
        "category": "crypto",
        "confidence": 0.70,
        "rsi_at_entry": 25,
        "volume_ratio": 1.2,
        "risk_reward": 1.5,
        "funding_rate": 0.0003,
        "market_fear_greed": 0.16,
        "regime_at_entry": "bear",
        "signal_type": "BUY",
        "ema_position": -0.30,
        "orderbook_imbalance": 0.20,   # mild bid pressure
        "cvd_divergence": 0,           # stub — no data yet
    }
    score_long_bear = ranker.score_signal(test_long_bear)

    print(f"\nML Ranker initialized (trained={ranker.is_trained})")
    print(f"Model priority: {'XGBoost' if _HAS_XGBOOST else 'LightGBM' if _HAS_LIGHTGBM else 'RandomForest'}")
    print(f"\nTest SHORT in bear + positive funding: {score_short:.3f} (should be HIGH)")
    print(f"Test LONG in bear regime:              {score_long_bear:.3f} (should be LOW)")
    print(f"Regime awareness working: {score_short > score_long_bear}")

