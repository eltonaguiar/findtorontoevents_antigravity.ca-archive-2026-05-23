"""
Enhanced Live Predictor — Multi-Model Consensus Scoring
========================================================
Replaces the heuristic scoring in crypto_gainer_ml/live_predictor.py
with actual trained ML model predictions using ensemble consensus.

Integration points:
  - crypto_gainer_ml/tracker/ (live picks, scorecard)
  - updates/data/ (dashboard JSON files)
  - ALPHA_ENGINE/data/ (ML weights)
  - Discord bot notifications
"""

import json
import time
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import joblib

from .config import (
    CRYPTO_PAIRS, TIMEFRAMES, MODEL_VARIANTS, TPSL_CONFIG,
    MODELS_DIR, RESULTS_DIR, AB_TEST_DIR,
)
from .feature_engine import build_features
from .data_fetcher import (
    fetch_klines, fetch_fear_greed, fetch_funding_rates,
)


class EnhancedPredictor:
    """
    Multi-model consensus predictor.
    
    Loads the best model per pair/timeframe (from A/B test results)
    and generates predictions with confidence scores.
    """
    
    def __init__(self):
        self.models = {}      # {pair_tf_variant: model}
        self.scalers = {}     # {pair_tf: scaler}
        self.ab_report = {}
        self.best_variants = {}  # {pair_tf: best_variant_name}
        self._load_models()
    
    def _load_models(self):
        """Load trained models and A/B test results."""
        # Load A/B test report to know which variant won per pair/tf
        ab_path = AB_TEST_DIR / "ab_test_report.json"
        if ab_path.exists():
            with open(ab_path) as f:
                self.ab_report = json.load(f)
            
            for pair_tf, info in self.ab_report.get("per_pair_results", {}).items():
                self.best_variants[pair_tf] = info.get("winner", "D_ensemble_stack")
        
        # Load all available models
        for model_file in MODELS_DIR.glob("*.joblib"):
            name = model_file.stem
            if name.endswith("_scaler"):
                # It's a scaler, extract pair_tf
                pair_tf = name.replace("_scaler", "")
                try:
                    self.scalers[pair_tf] = joblib.load(str(model_file))
                except Exception:
                    pass
            else:
                try:
                    self.models[name] = joblib.load(str(model_file))
                except Exception:
                    pass
        
        print(f"Loaded {len(self.models)} models, {len(self.scalers)} scalers")
    
    def predict_pair(self, pair: str, timeframe: str = "1h",
                     use_consensus: bool = True) -> Dict:
        """
        Generate prediction for a single pair/timeframe.
        
        If use_consensus=True, averages predictions from all available variants.
        Otherwise uses only the A/B test winner.
        
        Returns: {
            pair, timeframe, direction, confidence, entry_price,
            tp_price, sl_price, signals, model_scores, consensus_score
        }
        """
        tf_config = TIMEFRAMES.get(timeframe, TIMEFRAMES["1h"])
        pair_tf = f"{pair}_{timeframe}"
        
        # Fetch latest data
        df = fetch_klines(pair, tf_config["interval"], tf_config["limit"])
        if df.empty or len(df) < 200:
            return {"pair": pair, "error": "insufficient_data"}
        
        # Fetch context
        fear_greed = fetch_fear_greed()
        funding_rates = fetch_funding_rates([pair])
        funding = funding_rates.get(pair, 0.0)
        
        # BTC data for correlation
        btc_df = fetch_klines("BTCUSDT", tf_config["interval"], tf_config["limit"])
        
        # Build features
        features = build_features(df, btc_df=btc_df,
                                   fear_greed=fear_greed,
                                   funding_rate=funding)
        
        # Get latest feature vector (last row)
        latest_features = features.iloc[-1:].values
        
        # Scale features
        scaler = self.scalers.get(pair_tf)
        if scaler is not None:
            latest_features = scaler.transform(latest_features)
        
        # Get predictions from all available variants
        model_scores = {}
        for variant_name in MODEL_VARIANTS:
            model_key = f"{pair}_{timeframe}_{variant_name}"
            model = self.models.get(model_key)
            if model is not None:
                try:
                    if hasattr(model, 'predict_proba'):
                        proba = model.predict_proba(latest_features)[0, 1]
                    else:
                        proba = float(model.predict(latest_features)[0])
                    model_scores[variant_name] = round(float(proba), 4)
                except Exception as e:
                    pass
        
        if not model_scores:
            return {"pair": pair, "error": "no_models_available",
                    "timeframe": timeframe}
        
        # Calculate consensus
        if use_consensus:
            # Weighted average: give more weight to A/B test winner
            best_variant = self.best_variants.get(pair_tf)
            weights = {}
            for v in model_scores:
                weights[v] = 1.5 if v == best_variant else 1.0
            
            total_weight = sum(weights[v] for v in model_scores)
            consensus_score = sum(
                model_scores[v] * weights[v] for v in model_scores
            ) / total_weight
        else:
            best_variant = self.best_variants.get(pair_tf, list(model_scores.keys())[0])
            consensus_score = model_scores.get(best_variant, 0.5)
        
        # Direction and confidence
        direction = "BUY" if consensus_score > 0.5 else "NEUTRAL"
        confidence = abs(consensus_score - 0.5) * 200  # 0-100 scale
        
        # TP/SL based on ATR
        current_price = float(df["close"].iloc[-1])
        atr_14 = float((df["high"] - df["low"]).rolling(14).mean().iloc[-1])
        
        tpsl = TPSL_CONFIG[tf_config["style"]]
        tp_price = round(current_price + atr_14 * tpsl["tp_atr_mult"], 8)
        sl_price = round(current_price - atr_14 * tpsl["sl_atr_mult"], 8)
        rr_ratio = round(tpsl["tp_atr_mult"] / tpsl["sl_atr_mult"], 2)
        
        # Signal summary
        signals = self._extract_signals(features.iloc[-1])
        
        return {
            "pair": pair,
            "timeframe": timeframe,
            "direction": direction,
            "consensus_score": round(consensus_score, 4),
            "confidence": round(confidence, 1),
            "entry_price": current_price,
            "tp_price": tp_price,
            "sl_price": sl_price,
            "rr_ratio": rr_ratio,
            "model_scores": model_scores,
            "best_variant": self.best_variants.get(pair_tf, "unknown"),
            "signals": signals,
            "predicted_at": datetime.now(timezone.utc).isoformat(),
            "fear_greed": fear_greed,
            "funding_rate": funding,
        }
    
    def _extract_signals(self, feature_row: pd.Series) -> List[str]:
        """Extract human-readable signals from feature values."""
        signals = []
        
        if feature_row.get("rsi_14", 50) < 30:
            signals.append("RSI_OVERSOLD")
        elif feature_row.get("rsi_14", 50) > 70:
            signals.append("RSI_OVERBOUGHT")
        
        if feature_row.get("vol_ratio_20", 1) > 2.0:
            signals.append("HIGH_VOLUME")
        if feature_row.get("vol_spike_3x", 0) > 0:
            signals.append("VOLUME_SPIKE_3X")
        
        if feature_row.get("bb_squeeze", 0) > 0:
            signals.append("BB_SQUEEZE")
        if feature_row.get("keltner_squeeze", 0) > 0:
            signals.append("KELTNER_SQUEEZE")
        
        if feature_row.get("macd_signal_cross", 0) > 0:
            signals.append("MACD_BULLISH_CROSS")
        elif feature_row.get("macd_signal_cross", 0) < 0:
            signals.append("MACD_BEARISH_CROSS")
        
        if feature_row.get("adx_14", 0) > 25:
            signals.append("STRONG_TREND")
        
        if feature_row.get("supertrend_signal", 0) > 0:
            signals.append("SUPERTREND_BULLISH")
        
        if feature_row.get("obv_divergence", 0) > 0:
            signals.append("OBV_DIVERGENCE")
        
        if feature_row.get("stoch_cross", 0) > 0 and feature_row.get("stoch_k", 50) < 20:
            signals.append("STOCH_OVERSOLD_CROSS")
        
        if feature_row.get("engulfing_pattern", 0) > 0:
            signals.append("ENGULFING_PATTERN")
        
        if feature_row.get("price_compression", 1) < 0.5:
            signals.append("PRICE_COMPRESSION")
        
        if feature_row.get("ema_5_20_cross", 0) > 0 and feature_row.get("ema_20_50_cross", 0) > 0:
            signals.append("MULTI_EMA_BULLISH")
        
        return signals
    
    def scan_all_pairs(self, timeframes: Optional[List[str]] = None,
                       min_confidence: float = 30.0) -> List[Dict]:
        """
        Scan all 30 pairs across specified timeframes.
        Returns sorted list of predictions by confidence.
        """
        if timeframes is None:
            timeframes = ["1h"]  # Default to 1h for speed
        
        all_predictions = []
        
        for tf in timeframes:
            print(f"\n[{tf}] Scanning {len(CRYPTO_PAIRS)} pairs...")
            
            for pair in CRYPTO_PAIRS:
                prediction = self.predict_pair(pair, tf)
                
                if "error" not in prediction and prediction["confidence"] >= min_confidence:
                    all_predictions.append(prediction)
                
                time.sleep(0.1)
        
        # Sort by confidence (highest first)
        all_predictions.sort(key=lambda x: x["confidence"], reverse=True)
        
        return all_predictions
    
    def generate_picks(self, max_picks: int = 6,
                       timeframes: Optional[List[str]] = None) -> Dict:
        """
        Generate top N picks for the live tracker.
        Compatible with existing crypto_gainer_ml/tracker format.
        """
        predictions = self.scan_all_pairs(timeframes=timeframes)
        
        # Filter: only BUY signals with high confidence
        buys = [p for p in predictions if p["direction"] == "BUY"]
        
        # Take top picks
        top_picks = buys[:max_picks]
        
        # Format for tracker compatibility
        picks = []
        for p in top_picks:
            pick = {
                "coin_id": p["pair"].replace("USDT", "").lower(),
                "symbol": p["pair"].replace("USDT", ""),
                "pair": p["pair"],
                "price": p["entry_price"],
                "tp_price": p["tp_price"],
                "sl_price": p["sl_price"],
                "rr_ratio": p["rr_ratio"],
                "gainer_score": round(p["consensus_score"] * 100, 1),
                "confidence": p["confidence"],
                "signals": p["signals"],
                "model_scores": p["model_scores"],
                "best_variant": p["best_variant"],
                "timeframe": p["timeframe"],
                "predicted_at": p["predicted_at"],
                "fear_greed": p["fear_greed"],
                "funding_rate": p["funding_rate"],
            }
            picks.append(pick)
        
        result = {
            "title": "Enhanced ML Crypto Predictor — Multi-Model Consensus",
            "agent": "Antigravity Enhanced ML",
            "model_version": "v2.0-enhanced-abtest",
            "last_run": datetime.now(timezone.utc).isoformat(),
            "total_pairs_scanned": len(CRYPTO_PAIRS),
            "total_signals_found": len(buys),
            "active_picks": picks,
            "strategy_summary": {
                "approach": "Multi-model A/B testing (XGBoost + LightGBM + RF + Stacking)",
                "features": f"70+ features across 6 groups",
                "pairs": f"{len(CRYPTO_PAIRS)} crypto pairs",
                "timeframes": list(TIMEFRAMES.keys()),
                "risk_reward": "ATR-based TP/SL per timeframe style",
            },
        }
        
        # Save to tracker directory (compatible with existing dashboard)
        tracker_dir = Path(__file__).parent.parent.parent / "crypto_gainer_ml" / "tracker"
        if tracker_dir.exists():
            enhanced_path = tracker_dir / "enhanced_ml_picks.json"
            with open(enhanced_path, "w") as f:
                json.dump(result, f, indent=2, default=str)
        
        # Also save to updates/data for dashboard
        updates_dir = Path(__file__).parent.parent.parent / "updates" / "data"
        if updates_dir.exists():
            dashboard_path = updates_dir / "enhanced_ml_predictions.json"
            with open(dashboard_path, "w") as f:
                json.dump(result, f, indent=2, default=str)
        
        return result


def run_live_scan():
    """Quick entry point for live scanning."""
    predictor = EnhancedPredictor()
    result = predictor.generate_picks(max_picks=10, timeframes=["1h", "4h"])
    
    print("\n" + "=" * 70)
    print("ENHANCED ML PREDICTIONS")
    print("=" * 70)
    
    for i, pick in enumerate(result["active_picks"], 1):
        print(f"\n{i}. {pick['symbol']} ({pick['timeframe']})")
        print(f"   Score: {pick['gainer_score']:.1f} | Confidence: {pick['confidence']:.1f}%")
        print(f"   Entry: {pick['price']} | TP: {pick['tp_price']} | SL: {pick['sl_price']}")
        print(f"   Signals: {', '.join(pick['signals'][:5])}")
        print(f"   Models: {pick['model_scores']}")
    
    return result
