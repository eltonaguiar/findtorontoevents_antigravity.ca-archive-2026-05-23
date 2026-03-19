"""
Skyrocket Detector — Live Detection Entry Point
=================================================
Scans all configured symbols for skyrocket signals using the trained model.
Uses the shared multi_source_fetcher for API failover (OKX -> CoinGecko ->
Kraken -> CryptoCompare -> Binance -> yfinance).
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd

# Add project root to path for shared imports
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from skyrocket_detector import config
from skyrocket_detector.feature_engine import compute_features_for_live, FEATURE_NAMES
from skyrocket_detector.model import SkyrocketModel

# Data directory for alerts
_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
_MODEL_PATH = os.path.join(_DATA_DIR, "skyrocket_model.joblib")
_ALERTS_PATH = os.path.join(_DATA_DIR, "alerts.json")


def _fetch_ohlcv(symbol: str, limit: int = 300) -> Optional[pd.DataFrame]:
    """
    Fetch OHLCV data using the shared multi-source fetcher with full failover.

    Args:
        symbol: Binance-format symbol (e.g., "BTCUSDT")
        limit: Number of 1h bars to fetch

    Returns:
        DataFrame with columns [timestamp, open, high, low, close, volume]
        or None if all sources fail.
    """
    try:
        from shared.multi_source_fetcher import fetch_klines
        klines = fetch_klines(symbol, interval="1h", limit=limit)
    except ImportError:
        # Fallback: direct Binance API call if shared module unavailable
        print(f"[detector] WARNING: shared.multi_source_fetcher not available, using direct API")
        klines = _fetch_binance_direct(symbol, limit)

    if not klines or len(klines) < 30:
        return None

    df = pd.DataFrame(klines, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    return df


def _fetch_binance_direct(symbol: str, limit: int = 300) -> list:
    """Fallback: fetch from Binance REST API directly."""
    import urllib.request
    import urllib.error

    endpoints = [
        "https://api.binance.com",
        "https://api1.binance.com",
        "https://data-api.binance.vision",
    ]

    for base in endpoints:
        try:
            url = f"{base}/api/v3/klines?symbol={symbol}&interval=1h&limit={limit}"
            req = urllib.request.Request(url, headers={"User-Agent": "SkyrocketDetector/1.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read())
            if data and isinstance(data, list):
                result = []
                for k in data:
                    result.append([
                        int(k[0]), float(k[1]), float(k[2]),
                        float(k[3]), float(k[4]), float(k[5]),
                    ])
                return result
        except Exception:
            continue
    return []


def scan_symbol(symbol: str, model: SkyrocketModel) -> Optional[dict]:
    """
    Scan a single symbol for skyrocket probability.

    Args:
        symbol: Binance-format symbol
        model: Trained SkyrocketModel instance

    Returns:
        SkyrocketAlert dict if signal is strong enough, else None.
    """
    df = _fetch_ohlcv(symbol, limit=300)
    if df is None:
        print(f"  [{symbol}] No data available, skipping")
        return None

    features = compute_features_for_live(df)
    if features is None:
        print(f"  [{symbol}] Feature computation failed, skipping")
        return None

    # Build feature vector in correct order
    X = pd.DataFrame([features])[FEATURE_NAMES]
    prob = float(model.predict_proba(X)[0])

    # Check thresholds: probability AND volume acceleration
    vol_accel = features.get("vol_accel_6h", 0)
    passes_prob = prob >= config.MIN_CONFIDENCE
    passes_vol = vol_accel >= 1.5

    current_price = float(df["close"].iloc[-1])

    if passes_prob and passes_vol:
        alert = {
            "symbol": symbol,
            "probability": round(prob, 4),
            "current_price": current_price,
            "tp_price": round(current_price * (1 + config.TP_PCT), 8),
            "sl_price": round(current_price * (1 - config.SL_PCT), 8),
            "tp_pct": config.TP_PCT,
            "sl_pct": config.SL_PCT,
            "features": {k: round(v, 4) for k, v in features.items()},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        print(f"  [{symbol}] SKYROCKET ALERT: prob={prob:.3f} vol_accel={vol_accel:.2f}")
        return alert
    else:
        if prob >= 0.5:
            print(f"  [{symbol}] Near-miss: prob={prob:.3f} vol_accel={vol_accel:.2f}")
        return None


def scan_all_symbols(symbols: list[str] = None) -> list[dict]:
    """
    Scan all configured symbols for skyrocket signals.

    Args:
        symbols: Override symbol list (default: config.SYMBOLS)

    Returns:
        List of SkyrocketAlert dicts for symbols that triggered.
    """
    if symbols is None:
        symbols = config.SYMBOLS

    print(f"[detector] Scanning {len(symbols)} symbols for skyrocket signals...")
    print(f"[detector] Thresholds: prob >= {config.MIN_CONFIDENCE}, vol_accel >= 1.5")

    # Load model -- auto-train if it doesn't exist
    model = SkyrocketModel()
    if not os.path.exists(_MODEL_PATH):
        print(f"[detector] No trained model found at {_MODEL_PATH}")
        print("[detector] Attempting auto-training from Binance historical data...")
        try:
            from skyrocket_detector.train import train_if_needed
            trained = train_if_needed()
            if not trained:
                print("[detector] Training failed -- cannot scan without a model")
                return []
        except Exception as e:
            print(f"[detector] Training failed: {e}")
            return []

    try:
        model.load(_MODEL_PATH)
    except Exception as e:
        print(f"[detector] ERROR loading model: {e}")
        return []

    alerts = []
    errors = 0

    for i, symbol in enumerate(symbols):
        try:
            alert = scan_symbol(symbol, model)
            if alert is not None:
                alerts.append(alert)
        except Exception as e:
            print(f"  [{symbol}] ERROR: {e}")
            errors += 1

        # Rate limiting: small delay between API calls
        if i < len(symbols) - 1:
            time.sleep(0.5)

    print(f"\n[detector] Scan complete: {len(alerts)} alerts from {len(symbols)} symbols ({errors} errors)")

    # Save alerts
    _save_alerts(alerts)

    return alerts


def _save_alerts(alerts: list[dict]):
    """Save alerts to JSON file."""
    os.makedirs(_DATA_DIR, exist_ok=True)

    output = {
        "scan_time": datetime.now(timezone.utc).isoformat(),
        "n_alerts": len(alerts),
        "alerts": alerts,
    }

    try:
        with open(_ALERTS_PATH, "w") as f:
            json.dump(output, f, indent=2)
        print(f"[detector] Alerts saved to {_ALERTS_PATH}")
    except Exception as e:
        print(f"[detector] WARNING: Failed to save alerts: {e}")


def main():
    """CLI entry point: scan all symbols and print results as JSON."""
    print("=" * 60)
    print("  SKYROCKET DETECTOR — Live Scan")
    print(f"  Time: {datetime.now(timezone.utc).isoformat()}")
    print(f"  Symbols: {len(config.SYMBOLS)}")
    print(f"  Min confidence: {config.MIN_CONFIDENCE}")
    print("=" * 60)

    alerts = scan_all_symbols()

    if alerts:
        print("\n" + "=" * 60)
        print("  ALERTS SUMMARY")
        print("=" * 60)
        for a in sorted(alerts, key=lambda x: x["probability"], reverse=True):
            print(
                f"  {a['symbol']:12s} prob={a['probability']:.3f} "
                f"price={a['current_price']:.4f} "
                f"TP={a['tp_price']:.4f} SL={a['sl_price']:.4f}"
            )
    else:
        print("\n[detector] No skyrocket signals detected in this scan.")

    # Output as JSON for pipeline consumption
    print("\n--- JSON OUTPUT ---")
    print(json.dumps({"alerts": alerts}, indent=2))


if __name__ == "__main__":
    main()
