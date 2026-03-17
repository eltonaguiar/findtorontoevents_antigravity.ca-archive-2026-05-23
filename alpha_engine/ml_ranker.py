"""
ALPHA_ENGINE — ML Signal Ranker (Phase 3 Enhanced)
====================================================
LightGBM / XGBoost ensemble (with RandomForest fallback) that learns from
closed picks to predict win probability for new signals.

Features: 39 engineered features per signal (removed 5 dead placeholders; Phase 3: +5 new, +1 SG, +3 VPIN+OFI/LunarCrush, +10 Kimi Blueprint).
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
    import warnings
    warnings.warn(
        "XGBoost not available — ML ranker will try LightGBM or fall back to RandomForest. "
        "Install with: pip install xgboost",
        UserWarning,
        stacklevel=1,
    )

try:
    import lightgbm as lgb
    _HAS_LIGHTGBM = True
except ImportError:
    _HAS_LIGHTGBM = False
    if not _HAS_XGBOOST:
        import warnings
        warnings.warn(
            "LightGBM not available — ML ranker will fall back to RandomForest. "
            "Install with: pip install lightgbm",
            UserWarning,
            stacklevel=1,
        )

try:
    from scipy.signal import savgol_filter
    _HAS_SCIPY = True
except ImportError:
    _HAS_SCIPY = False
    import warnings
    warnings.warn(
        "SciPy not available — Savitzky-Golay smoothing disabled, using raw prices. "
        "Install with: pip install scipy",
        UserWarning,
        stacklevel=1,
    )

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
        "strategy_win_rate",    # strategy's historical win rate
        "strategy_sharpe",      # strategy's historical Sharpe
        "strategy_closed_picks", # how many picks this strategy has closed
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
        # --- Phase 4 features: VPIN + OFI + LunarCrush (2026-03-15) ---
        "vpin",                 # Volume-Sync Prob Informed Trading [0, 1] (Easley et al. 2012)
        "ofi",                  # Order Flow Imbalance [-1, +1] (Cont, Kukanov & Stoikov 2014)
        "galaxy_score",         # LunarCrush Galaxy Score [0, 100] normalized to [0, 1]
        # --- Kimi Blueprint Enhanced Features (2026-03-15) ---
        "accel_10",             # momentum acceleration: mom(10) - mom(10).shift(5)
        "ma_dist_20",           # (close - SMA20) / SMA20, distance from MA
        "bb_position",          # (close - SMA20) / (2 * std20), position in Bollinger Band
        "atr_ratio",            # ATR(14) / ATR(50), volatility regime change
        "parkinson_vol",        # Parkinson high-low volatility estimator (20-bar)
        "trend_consistency_20", # % of last 20 bars closing in trend direction
        "consecutive_direction",# count of consecutive up/down closes (signed)
        "zscore_20",            # (close - mean20) / std20, statistical deviation
        "volume_trend",         # linear regression slope of volume over 10 bars
        "cci_20",               # Commodity Channel Index (20-bar)
    ]

    CATEGORY_MAP = {"crypto": 0, "forex": 1, "stock": 2, "penny": 3, "meme": 4}
    REGIME_MAP = {"bull": 1, "neutral": 0, "bear": -1, "risk_on": 1, "risk_off": -1}

    def __init__(self, auto_train: bool = True):
        self.model = None
        self.calibrator = None  # Isotonic Regression calibrator for probability correction
        self.strategy_encoder: dict[str, int] = {}
        self.is_trained = False
        self.trained_feature_names: list[str] = []
        self._load_model()

        # Auto-train from closed_picks.json if no model on disk and data available.
        # This fixes the cold-start problem on CI where SQLite is ephemeral but
        # closed_picks.json is committed to the repo. Without this, the ranker
        # falls back to heuristic scoring every single run.
        if not self.is_trained and auto_train:
            self._auto_train_from_json()

    def _auto_train_from_json(self):
        """Attempt to train from closed_picks.json when no saved model exists."""
        try:
            from database import SQLiteStore
            db = SQLiteStore()
            # Check if DB has enough data
            summary = db.get_summary()
            total = summary.get("closed_picks", 0)
            if total < self.MIN_SAMPLES_TO_TRAIN:
                # Import from JSON (handles CI ephemeral DB case)
                if hasattr(db, "import_closed_picks_json"):
                    imported = db.import_closed_picks_json()
                    if imported > 0:
                        print(f"  [ML-INIT] Imported {imported} closed picks from JSON")
                    total = db.get_summary().get("closed_picks", 0)

            if total >= self.MIN_SAMPLES_TO_TRAIN:
                print(f"  [ML-INIT] Auto-training on {total} closed picks (no model on disk)...")
                metrics = self.train(db)
                status = metrics.get("status", "unknown")
                if status == "trained":
                    print(f"  [ML-INIT] Trained! model={metrics.get('model_type', '?')}"
                          f" | ROC-AUC={metrics.get('cv_roc_auc', '?')}"
                          f" | samples={metrics.get('samples', '?')}")
                else:
                    print(f"  [ML-INIT] Training result: {status}")
            else:
                print(f"  [ML-INIT] Only {total} closed picks (need {self.MIN_SAMPLES_TO_TRAIN})"
                      f" -- using heuristic scoring")
            db.close()
        except Exception as e:
            print(f"  [ML-INIT] Auto-train failed (non-fatal, using heuristic): {e}")

    def _load_model(self):
        """Load saved model if exists."""
        if ML_MODEL_PATH.exists():
            try:
                import joblib
                saved = joblib.load(str(ML_MODEL_PATH))
                self.model = saved["model"]
                self.strategy_encoder = saved["strategy_encoder"]
                self.trained_feature_names = saved.get("trained_feature_names", [])
                self.calibrator = saved.get("calibrator", None)
                self.is_trained = True
                print(f"  [ML] Loaded saved model from {ML_MODEL_PATH.name}"
                      f" (features={len(self.trained_feature_names)})")
            except Exception as e:
                print(f"  [ML] Failed to load model: {e}")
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
        from sklearn.model_selection import cross_val_score, TimeSeriesSplit
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import StandardScaler

        # 80/20 chronological split (no random shuffle — time-series data)
        split_idx = int(len(X) * 0.8)
        X_train, X_val = X[:split_idx], X[split_idx:]
        y_train, y_val = y[:split_idx], y[split_idx:]

        if _HAS_XGBOOST:
            # XGBoost: reduced complexity to prevent overfitting on small datasets
            # (~275 samples, 39 features). Per Krauss et al. (2017): simpler models
            # outperform on small datasets. min_child_weight=5 prevents leaf splits
            # on < 5 samples.
            # NOTE: early_stopping_rounds is NOT set here because sklearn's
            # cross_val_score does not pass eval_set. Early stopping is applied
            # only during the main .fit() call below.
            estimator = xgb.XGBClassifier(
                n_estimators=150,
                max_depth=4,
                learning_rate=0.05,
                min_child_weight=5,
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
            # LightGBM: reduced complexity for small dataset (~275 samples).
            # min_child_samples=10 ensures each leaf has enough data.
            # NOTE: callbacks omitted here for CV compatibility; early stopping
            # applied only during the main .fit() call below.
            estimator = lgb.LGBMClassifier(
                n_estimators=150,
                max_depth=4,
                learning_rate=0.05,
                num_leaves=15,
                min_child_samples=10,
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
            # RandomForest: Krauss et al. (2017) showed RF outperforms XGBoost/DL
            # on small datasets due to lower overfitting risk. max_depth=5 and
            # min_samples_leaf=5 constrain tree complexity.
            from sklearn.ensemble import RandomForestClassifier
            estimator = RandomForestClassifier(
                n_estimators=150,
                max_depth=5,
                min_samples_split=5,
                min_samples_leaf=5,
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
        tscv = TimeSeriesSplit(n_splits=min(5, len(X_train) // 10))
        cv_scores = cross_val_score(
            self.model, X_train, y_train,
            cv=tscv,
            scoring="roc_auc",
        )

        # Exponential recency weighting: recent trades matter more (half-life = 30 trades)
        n_train = len(X_train)
        recency_weights = np.exp(-np.arange(n_train)[::-1] / 30.0)
        recency_weights /= recency_weights.sum() / n_train  # normalize so sum = n_train

        # Fit with early stopping for XGBoost/LightGBM, plain fit for RandomForest
        scaler = self.model.named_steps["scaler"]
        X_train_scaled = scaler.fit_transform(X_train)
        X_val_scaled = scaler.transform(X_val)

        if model_type == "xgboost":
            # Early stopping with eval_set (not set in constructor for CV compat)
            estimator.set_params(early_stopping_rounds=20)
            estimator.fit(
                X_train_scaled, y_train,
                sample_weight=recency_weights,
                eval_set=[(X_val_scaled, y_val)],
                verbose=False,
            )
        elif model_type == "lightgbm":
            estimator.fit(
                X_train_scaled, y_train,
                sample_weight=recency_weights,
                eval_set=[(X_val_scaled, y_val)],
                callbacks=[lgb.early_stopping(20, verbose=False)],
            )
        else:
            # RandomForest: no early stopping, but apply recency weighting
            estimator.fit(X_train_scaled, y_train, sample_weight=recency_weights)

        self.is_trained = True

        # Save trained feature names for alignment checks at prediction time
        self.trained_feature_names = list(X_train.columns) if hasattr(X_train, 'columns') else list(self.FEATURES)

        # Evaluate on validation set
        from sklearn.metrics import roc_auc_score
        val_proba = self.model.predict_proba(X_val)[:, 1]
        val_auc = roc_auc_score(y_val, val_proba)

        # Isotonic Regression calibration to fix non-monotonic ml_score vs win rate
        # (research found ml_score 0.50-0.60 had 69.1% WR while 0.60-0.70 had 31.8%)
        from sklearn.isotonic import IsotonicRegression
        self.calibrator = IsotonicRegression(out_of_bounds='clip')
        self.calibrator.fit(val_proba, y_val)

        # Save model
        import joblib
        ML_MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({
            "model": self.model,
            "strategy_encoder": self.strategy_encoder,
            "trained_feature_names": self.trained_feature_names,
            "calibrator": getattr(self, 'calibrator', None),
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
            "val_roc_auc": round(float(val_auc), 4),
            "feature_importance": {k: round(v, 4) for k, v in
                                   sorted(importances.items(), key=lambda x: -x[1])[:8]},
        }

        # Save weights
        self._save_weights(db)

        # --- Model Audit Log: track training run for reproducibility & rollback ---
        try:
            from model_audit_log import log_training_run, check_and_rollback, compute_data_hash
            data_hash = compute_data_hash(str(Path(__file__).parent / "data" / "closed_picks.json"))
            log_training_run(
                system_name="alpha_engine_ml_ranker",
                model_type=type(self.model.named_steps[step_name]).__name__,
                version=datetime.now(timezone.utc).strftime("%Y%m%d_%H%M"),
                metrics={"roc_auc": metrics["cv_roc_auc"], "val_auc": metrics["val_roc_auc"]},
                hyperparameters=dict(self.model.named_steps[step_name].get_params()) if hasattr(self.model.named_steps[step_name], "get_params") else {},
                feature_names=list(self.FEATURES),
                training_samples=len(X),
                data_hash=data_hash,
                model_artifact_path=str(ML_MODEL_PATH),
            )
            # Auto-rollback if new model is significantly worse
            check_and_rollback(
                system_name="alpha_engine_ml_ranker",
                new_metrics={"roc_auc": metrics["val_roc_auc"]},
                model_artifact_path=str(ML_MODEL_PATH),
            )
        except Exception as e:
            print(f"  [AUDIT] Logging failed (non-fatal): {e}")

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
        stats_cache: dict[tuple[str, str], dict] = {}  # (strat, cutoff_time)

        for _, row in df.iterrows():
            strat = row["strategy"]
            # Use signal timestamp as cutoff for historical stats
            signal = row.to_dict()
            cutoff_ts = _parse_signal_ts(signal)
            cutoff_str = cutoff_ts.isoformat() if cutoff_ts else None
            cache_key = (strat, cutoff_str)
            if cache_key not in stats_cache:
                stats_cache[cache_key] = db.compute_strategy_stats(strat, cutoff_time=cutoff_ts)

            stats = stats_cache[cache_key]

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
                (strategy_stats or {}).get("win_rate", 0.5),
                min(max((strategy_stats or {}).get("sharpe", 0), -3), 3) / 3.0,
                min((strategy_stats or {}).get("closed_picks", 0), 100) / 100.0,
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
                # --- Phase 4: VPIN + OFI + LunarCrush ---
                max(0, min(signal.get("vpin", 0) or 0, 1)),  # VPIN [0, 1]
                max(-1, min(signal.get("ofi", 0) or 0, 1)),  # OFI [-1, +1]
                max(0, min((signal.get("galaxy_score", 50) or 50) / 100.0, 1)),  # Galaxy [0-100] -> [0, 1]
            ]

            # === Kimi Blueprint Enhanced Features ===
            kimi_feats = self._compute_kimi_blueprint_features(signal)
            feat.extend(kimi_feats)

            arr = np.array(feat, dtype=np.float64)
            # Replace NaN/inf that leak through (pandas NaN survives `or 0`)
            np.nan_to_num(arr, copy=False, nan=0.0, posinf=0.0, neginf=0.0)
            return arr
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

    def _compute_kimi_blueprint_features(self, signal: dict) -> list[float]:
        """
        Compute 10 enhanced features from the Kimi Blueprint's Random Forest
        feature engineering.  Uses price/volume history from signal dict keys:
        'close_prices'/'prices', 'high_prices', 'low_prices', 'volumes'.

        Returns a list of 10 floats (one per feature), defaulting to 0.0 when
        insufficient data is available.
        """
        defaults = [0.0] * 10

        # Extract price arrays from signal
        closes = None
        for key in ("close_prices", "prices", "price_history"):
            val = signal.get(key)
            if val is not None and len(val) >= 3:
                closes = np.asarray(val, dtype=np.float64)
                break

        highs = signal.get("high_prices")
        lows = signal.get("low_prices")
        volumes = signal.get("volumes")

        if highs is not None and len(highs) >= 3:
            highs = np.asarray(highs, dtype=np.float64)
        else:
            highs = None
        if lows is not None and len(lows) >= 3:
            lows = np.asarray(lows, dtype=np.float64)
        else:
            lows = None
        if volumes is not None and len(volumes) >= 3:
            volumes = np.asarray(volumes, dtype=np.float64)
        else:
            volumes = None

        # If no close prices at all, check for pre-computed values in signal
        if closes is None:
            return [
                max(-1, min(signal.get("accel_10", 0) or 0, 1)),
                max(-1, min(signal.get("ma_dist_20", 0) or 0, 1)),
                max(-1, min(signal.get("bb_position", 0) or 0, 1)),
                max(0, min(signal.get("atr_ratio", 1) or 1, 3)) / 3.0,
                max(0, min(signal.get("parkinson_vol", 0) or 0, 1)),
                max(0, min(signal.get("trend_consistency_20", 0.5) or 0.5, 1)),
                max(-1, min(signal.get("consecutive_direction", 0) or 0, 1)),
                max(-3, min(signal.get("zscore_20", 0) or 0, 3)) / 3.0,
                max(-1, min(signal.get("volume_trend", 0) or 0, 1)),
                max(-3, min(signal.get("cci_20", 0) or 0, 3)) / 3.0,
            ]

        n = len(closes)

        # 1. Momentum acceleration: mom(10) - mom(10).shift(5)
        accel = 0.0
        if n >= 15:
            mom10 = closes[10:] - closes[:-10]
            if len(mom10) >= 6:
                accel = float(mom10[-1] - mom10[-6])
                mean_price = np.mean(np.abs(closes))
                if mean_price > 0:
                    accel = accel / mean_price  # normalize
                accel = max(-1.0, min(1.0, accel))

        # 2. MA distance ratio: (close - SMA20) / SMA20
        ma_dist = 0.0
        if n >= 20:
            sma20 = np.mean(closes[-20:])
            if sma20 > 0:
                ma_dist = float((closes[-1] - sma20) / sma20)
                ma_dist = max(-1.0, min(1.0, ma_dist))

        # 3. Bollinger position: (close - SMA20) / (2 * std20)
        bb_pos = 0.0
        if n >= 20:
            sma20 = np.mean(closes[-20:])
            std20 = np.std(closes[-20:])
            if std20 > 0:
                bb_pos = float((closes[-1] - sma20) / (2.0 * std20))
                bb_pos = max(-2.0, min(2.0, bb_pos)) / 2.0  # normalize to [-1, 1]

        # 4. ATR ratio: ATR(14) / ATR(50) — volatility regime change
        atr_ratio = 1.0
        if highs is not None and lows is not None and len(highs) >= 50 and len(lows) >= 50:
            tr = np.maximum(highs[1:] - lows[1:],
                            np.maximum(np.abs(highs[1:] - closes[:-1][:len(highs)-1]),
                                       np.abs(lows[1:] - closes[:-1][:len(lows)-1])))
            if len(tr) >= 50:
                atr14 = np.mean(tr[-14:])
                atr50 = np.mean(tr[-50:])
                if atr50 > 0:
                    atr_ratio = float(atr14 / atr50)
                    atr_ratio = max(0.0, min(3.0, atr_ratio)) / 3.0

        # 5. Parkinson volatility: sqrt((1/(4*N*ln2)) * sum(ln(H/L)^2))
        park_vol = 0.0
        if highs is not None and lows is not None:
            window = min(20, len(highs), len(lows))
            if window >= 5:
                h = highs[-window:]
                l = lows[-window:]
                # Avoid log(0) by clamping
                ratio = np.maximum(h / np.maximum(l, 1e-10), 1e-10)
                log_ratio_sq = np.log(ratio) ** 2
                park_vol = float(np.sqrt(np.sum(log_ratio_sq) / (4.0 * window * np.log(2))))
                park_vol = max(0.0, min(1.0, park_vol))

        # 6. Trend consistency: % of last 20 bars closing in trend direction
        trend_cons = 0.5
        if n >= 21:
            window = min(20, n - 1)
            diffs = np.diff(closes[-window - 1:])
            overall = closes[-1] - closes[-window - 1]
            if overall > 0:
                trend_cons = float(np.sum(diffs > 0) / len(diffs))
            elif overall < 0:
                trend_cons = float(np.sum(diffs < 0) / len(diffs))

        # 7. Consecutive direction: signed count of consecutive up/down closes
        consec = 0.0
        if n >= 2:
            count = 0
            direction = 1 if closes[-1] >= closes[-2] else -1
            for i in range(n - 1, 0, -1):
                if (closes[i] >= closes[i - 1]) == (direction == 1):
                    count += 1
                else:
                    break
            consec = float(direction * min(count, 20)) / 20.0  # normalize to [-1, 1]

        # 8. Z-score: (close - mean20) / std20
        zscore = 0.0
        if n >= 20:
            mean20 = np.mean(closes[-20:])
            std20 = np.std(closes[-20:])
            if std20 > 0:
                zscore = float((closes[-1] - mean20) / std20)
                zscore = max(-3.0, min(3.0, zscore)) / 3.0  # normalize to [-1, 1]

        # 9. Volume trend: linear regression slope of volume over 10 bars
        vol_trend = 0.0
        if volumes is not None and len(volumes) >= 10:
            v = volumes[-10:]
            x = np.arange(10, dtype=np.float64)
            coeffs = np.polyfit(x, v, 1)
            slope = coeffs[0]
            mean_vol = np.mean(np.abs(v))
            if mean_vol > 0:
                vol_trend = float(slope / mean_vol)
                vol_trend = max(-1.0, min(1.0, vol_trend))

        # 10. CCI: (typical_price - SMA_tp) / (0.015 * mean_deviation)
        cci = 0.0
        if highs is not None and lows is not None and n >= 20:
            window = min(20, len(highs), len(lows), n)
            tp = (highs[-window:] + lows[-window:] + closes[-window:]) / 3.0
            sma_tp = np.mean(tp)
            mean_dev = np.mean(np.abs(tp - sma_tp))
            if mean_dev > 0:
                cci = float((tp[-1] - sma_tp) / (0.015 * mean_dev))
                cci = max(-3.0, min(3.0, cci / 100.0))  # normalize: CCI ~[-300,300] -> [-3,3] -> /3

        return [
            accel,          # accel_10
            ma_dist,        # ma_dist_20
            bb_pos,         # bb_position
            atr_ratio,      # atr_ratio
            park_vol,       # parkinson_vol
            trend_cons,     # trend_consistency_20
            consec,         # consecutive_direction
            zscore,         # zscore_20
            vol_trend,      # volume_trend
            cci,            # cci_20
        ]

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
                # Feature alignment check: warn if feature count drifts from training
                if self.trained_feature_names and len(feat) != len(self.trained_feature_names):
                    print(f"[WARN] Feature count mismatch: model trained on "
                          f"{len(self.trained_feature_names)} features, got {len(feat)}. "
                          f"Falling back to heuristic scoring.")
                    return self._heuristic_score(signal, strategy_stats, convergence)
                try:
                    proba = self.model.predict_proba(feat.reshape(1, -1))[0]
                    win_prob = float(proba[1]) if len(proba) > 1 else float(proba[0])
                    # Apply Isotonic Regression calibration only if it doesn't
                    # collapse probabilities (known issue with small val sets).
                    # Safety check: calibrated value must be > 0 for raw > 0.5.
                    if self.calibrator is not None:
                        cal_prob = float(self.calibrator.predict([win_prob])[0])
                        if cal_prob > 0 or win_prob < 0.3:
                            win_prob = cal_prob
                        # else: calibrator collapsed — use raw probability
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
    print(f"Kimi Blueprint features: accel_10, ma_dist_20, bb_position, atr_ratio, parkinson_vol, trend_consistency_20, consecutive_direction, zscore_20, volume_trend, cci_20")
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

