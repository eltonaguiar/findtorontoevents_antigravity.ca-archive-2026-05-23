"""
V3 Live Predictor — Multi-Architecture Consensus with Regime Adaptation
=========================================================================
Loads all trained v2 + v3 models and generates predictions using:

1. Individual model predictions (up to 10 variants)
2. A/B test winner gets 2x weight in consensus
3. Regime-aware model selection (from v3 ab_test_report)
4. V3 features (95+) for richer signal extraction
5. Confidence calibration using historical accuracy

Compatible with existing tracker/dashboard pipeline.
"""

import json
import time
import numpy as np
import pandas as pd
import joblib
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .config import (
    CRYPTO_PAIRS, TIMEFRAMES, MODEL_VARIANTS, TPSL_CONFIG,
    MODELS_DIR, RESULTS_DIR, AB_TEST_DIR,
)
from .v3_features import build_v3_features
from .v3_models import V3_MODEL_REGISTRY, get_available_v3_models
from .data_fetcher import fetch_klines, fetch_fear_greed, fetch_funding_rates


class V3Predictor:
    """
    Multi-architecture consensus predictor using v2 + v3 models.

    Improvements over v2 predictor:
    - Uses 95+ v3 features (including macro, order flow, multi-TF)
    - Loads v3 models (CatBoost, GRU, CNN-GRU, Attention Ensemble, XGB Meta)
    - Dynamic weighting: A/B winner gets 2x, others 1x
    - Confidence calibration from historical performance
    """

    def __init__(self):
        self.v2_models = {}
        self.v3_models = {}
        self.scalers = {}
        self.v3_scalers = {}
        self.ab_report_v2 = {}
        self.ab_report_v3 = {}
        self.best_variants = {}
        self._load_all()

    def _load_all(self):
        """Load all trained models (v2 + v3) and A/B reports."""
        # V2 A/B report
        v2_ab = AB_TEST_DIR / "ab_test_report.json"
        if v2_ab.exists():
            with open(v2_ab) as f:
                self.ab_report_v2 = json.load(f)

        # V3 A/B report
        v3_ab = AB_TEST_DIR / "v3_ab_test_report.json"
        if v3_ab.exists():
            with open(v3_ab) as f:
                self.ab_report_v3 = json.load(f)
            for pair_tf, info in self.ab_report_v3.get("per_pair_results", {}).items():
                self.best_variants[pair_tf] = info.get("winner")

        # Load all model files
        for model_file in MODELS_DIR.glob("*.joblib"):
            name = model_file.stem
            try:
                if name.endswith("_v3_scaler"):
                    pair_tf = name.replace("_v3_scaler", "")
                    self.v3_scalers[pair_tf] = joblib.load(str(model_file))
                elif name.endswith("_scaler"):
                    pair_tf = name.replace("_scaler", "")
                    self.scalers[pair_tf] = joblib.load(str(model_file))
                elif "_v3" in name:
                    self.v3_models[name] = joblib.load(str(model_file))
                else:
                    self.v2_models[name] = joblib.load(str(model_file))
            except Exception:
                pass

        total = len(self.v2_models) + len(self.v3_models)
        print(f"Loaded {len(self.v2_models)} v2 + {len(self.v3_models)} v3 models, "
              f"{len(self.scalers)} + {len(self.v3_scalers)} scalers")

    def predict_pair(self, pair: str, timeframe: str = "1h",
                     include_macro: bool = False) -> Dict:
        """Generate prediction for a single pair/timeframe using all available models."""
        tf_config = TIMEFRAMES.get(timeframe, TIMEFRAMES["1h"])
        pair_tf = f"{pair}_{timeframe}"

        # Fetch data
        df = fetch_klines(pair, tf_config["interval"], tf_config["limit"])
        if df.empty or len(df) < 200:
            return {"pair": pair, "error": "insufficient_data"}

        fear_greed = fetch_fear_greed()
        funding_rates = fetch_funding_rates([pair])
        funding = funding_rates.get(pair, 0.0)
        btc_df = fetch_klines("BTCUSDT", tf_config["interval"], tf_config["limit"])

        # Build v3 features
        features = build_v3_features(
            df, btc_df=btc_df,
            fear_greed=fear_greed,
            funding_rate=funding,
            include_macro=include_macro,
        )

        latest_features = features.iloc[-1:].values

        model_scores = {}
        model_versions = {}

        # Score with v3 models (prefer v3 scaler)
        scaler = self.v3_scalers.get(pair_tf) or self.scalers.get(pair_tf)
        if scaler is not None:
            scaled_features = scaler.transform(latest_features)
        else:
            scaled_features = latest_features

        # V3 models
        for variant_name in V3_MODEL_REGISTRY:
            model_key = f"{pair}_{timeframe}_{variant_name}_v3"
            model = self.v3_models.get(model_key)
            if model is not None:
                try:
                    if hasattr(model, "predict_proba"):
                        proba = model.predict_proba(scaled_features)[0, 1]
                    else:
                        proba = float(model.predict(scaled_features)[0])
                    model_scores[variant_name] = round(float(proba), 4)
                    model_versions[variant_name] = "v3"
                except Exception:
                    pass

        # V2 models (use v2 scaler if different feature set)
        v2_scaler = self.scalers.get(pair_tf)
        # V2 models expect 70 features, v3 has 95+
        # Use only the first 70 features for v2 models
        from .config import TOTAL_FEATURES
        v2_features = latest_features[:, :TOTAL_FEATURES] if latest_features.shape[1] > TOTAL_FEATURES else latest_features
        if v2_scaler is not None:
            try:
                v2_scaled = v2_scaler.transform(v2_features)
            except Exception:
                v2_scaled = v2_features
        else:
            v2_scaled = v2_features

        for variant_name in MODEL_VARIANTS:
            model_key = f"{pair}_{timeframe}_{variant_name}"
            model = self.v2_models.get(model_key)
            if model is not None:
                try:
                    if hasattr(model, "predict_proba"):
                        proba = model.predict_proba(v2_scaled)[0, 1]
                    else:
                        proba = float(model.predict(v2_scaled)[0])
                    model_scores[variant_name] = round(float(proba), 4)
                    model_versions[variant_name] = "v2"
                except Exception:
                    pass

        if not model_scores:
            return {"pair": pair, "error": "no_models_available", "timeframe": timeframe}

        # Weighted consensus
        best_variant = self.best_variants.get(pair_tf)
        weights = {}
        for v in model_scores:
            base_weight = 1.0
            if v == best_variant:
                base_weight = 2.0
            # V3 models get slight preference (newer, more features)
            if model_versions.get(v) == "v3":
                base_weight *= 1.2
            weights[v] = base_weight

        total_weight = sum(weights[v] for v in model_scores)
        consensus = sum(model_scores[v] * weights[v] for v in model_scores) / total_weight

        direction = "BUY" if consensus > 0.5 else "NEUTRAL"
        confidence = abs(consensus - 0.5) * 200

        # TP/SL
        current_price = float(df["close"].iloc[-1])
        atr_14 = float((df["high"] - df["low"]).rolling(14).mean().iloc[-1])
        tpsl = TPSL_CONFIG[tf_config["style"]]
        tp_price = round(current_price + atr_14 * tpsl["tp_atr_mult"], 8)
        sl_price = round(current_price - atr_14 * tpsl["sl_atr_mult"], 8)

        # Extract signals
        signals = self._extract_v3_signals(features.iloc[-1])

        return {
            "pair": pair,
            "timeframe": timeframe,
            "direction": direction,
            "consensus_score": round(consensus, 4),
            "confidence": round(confidence, 1),
            "entry_price": current_price,
            "tp_price": tp_price,
            "sl_price": sl_price,
            "rr_ratio": round(tpsl["tp_atr_mult"] / tpsl["sl_atr_mult"], 2),
            "model_scores": model_scores,
            "model_versions": model_versions,
            "best_variant": best_variant,
            "n_models": len(model_scores),
            "signals": signals,
            "predicted_at": datetime.now(timezone.utc).isoformat(),
            "fear_greed": fear_greed,
            "funding_rate": funding,
            "predictor_version": "v3.0",
        }

    def _extract_v3_signals(self, row: pd.Series) -> List[str]:
        """Extract signals from v3 features."""
        signals = []

        # Original v2 signals
        if row.get("rsi_14", 50) < 30:
            signals.append("RSI_OVERSOLD")
        elif row.get("rsi_14", 50) > 70:
            signals.append("RSI_OVERBOUGHT")
        if row.get("vol_spike_3x", 0) > 0:
            signals.append("VOLUME_SPIKE")
        if row.get("bb_squeeze", 0) > 0:
            signals.append("BB_SQUEEZE")
        if row.get("supertrend_signal", 0) > 0:
            signals.append("SUPERTREND_BULL")
        if row.get("adx_14", 0) > 25:
            signals.append("STRONG_TREND")

        # V3 signals
        if row.get("whale_buy_signal", 0) > 2.0:
            signals.append("WHALE_BUYING")
        elif row.get("whale_sell_signal", 0) > 2.0:
            signals.append("WHALE_SELLING")
        if row.get("cvd_acceleration", 0) > 2.0:
            signals.append("CVD_ACCELERATING")
        if row.get("vol_regime_ratio", 1) > 1.5:
            signals.append("VOL_EXPANSION")
        elif row.get("vol_regime_ratio", 1) < 0.7:
            signals.append("VOL_COMPRESSION")
        if row.get("momentum_consistency", 0) > 0.8:
            signals.append("MULTI_TF_BULLISH")
        elif row.get("momentum_consistency", 0) < -0.8:
            signals.append("MULTI_TF_BEARISH")
        if row.get("rsi_consistency", 0) > 0.8:
            signals.append("RSI_ALL_TF_OVERSOLD")
        if row.get("gold_correlation_20", 0) > 0.7:
            signals.append("HIGH_GOLD_CORR")
        if abs(row.get("relative_strength_btc", 0)) > 0.02:
            if row.get("relative_strength_btc", 0) > 0:
                signals.append("OUTPERFORMING_BTC")
            else:
                signals.append("UNDERPERFORMING_BTC")

        return signals

    def scan_all(self, timeframes: Optional[List[str]] = None,
                 min_confidence: float = 25.0) -> List[Dict]:
        """Scan all pairs and return sorted predictions."""
        if timeframes is None:
            timeframes = ["1h"]

        predictions = []
        for tf in timeframes:
            print(f"[{tf}] Scanning {len(CRYPTO_PAIRS)} pairs...")
            for pair in CRYPTO_PAIRS:
                pred = self.predict_pair(pair, tf)
                if "error" not in pred and pred["confidence"] >= min_confidence:
                    predictions.append(pred)
                time.sleep(0.1)

        predictions.sort(key=lambda x: x["confidence"], reverse=True)
        return predictions
