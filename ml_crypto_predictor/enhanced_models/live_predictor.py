import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

import json
import numpy as np
import pandas as pd
import joblib
from datetime import datetime, timezone

from .config import CRYPTO_PAIRS, TIMEFRAMES, MODELS_DIR, RESULTS_DIR
from .data_fetcher import fetch_klines
from .feature_engine import build_features

def load_model(pair: str, timeframe: str, variant: str) -> tuple:
    model_path = MODELS_DIR / f"{pair}_{timeframe}_{variant}.joblib"
    scaler_path = MODELS_DIR / f"{pair}_{timeframe}_scaler.joblib"
    
    if not model_path.exists() or not scaler_path.exists():
        print(f"Model not found for {pair}/{timeframe}/{variant}")
        return None, None
    
    model = joblib.load(model_path)
    scaler = joblib.load(scaler_path)
    return model, scaler

def predict_single(model, scaler, features: pd.DataFrame) -> float:
    X = scaler.transform(features.values)
    proba = model.predict_proba(X)[:, 1][0]
    return proba

def run_live_scan(timeframe: str = "1h", threshold: float = 0.55):
    picks = []
    
    for pair in CRYPTO_PAIRS:
        df = fetch_klines(pair, timeframe, limit=100)  # Last 100 bars for features
        if df.empty:
            continue
            
        features = build_features(df, pair)
        if features.empty:
            continue
            
        latest_features = features.iloc[-1:]  # Last row
        
        for variant in ["A_xgboost", "B_lightgbm", "C_random_forest", "D_ensemble_stack"]:
            model, scaler = load_model(pair, timeframe, variant)
            if model is None:
                continue
                
            proba = predict_single(model, scaler, latest_features)
            if proba >= threshold:
                picks.append({
                    "pair": pair,
                    "timeframe": timeframe,
                    "variant": variant,
                    "confidence": float(proba),
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
    
    # Save picks
    out_path = RESULTS_DIR / f"live_picks_{timeframe}.json"
    result = {"active_picks": picks, "picks": picks, "count": len(picks)}
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2)

    return result

if __name__ == "__main__":
    picks = run_live_scan()
    print(f"Found {len(picks)} picks:")
    for p in picks:
        print(f"  {p['pair']} ({p['variant']}): {p['confidence']:.2%} confidence")