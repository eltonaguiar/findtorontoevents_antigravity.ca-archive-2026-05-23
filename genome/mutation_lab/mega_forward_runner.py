#!/usr/bin/env python3
"""
MEGA Strategies Forward Runner — scans live symbols and writes picks.

Runs the 60 MEGA strategies (20 crypto, 20 equity, 20 forex) against
live price data and writes qualifying signals to alpha_engine/data/
so the dashboard pipeline picks them up for scoring and display.

Usage:
    python genome/mutation_lab/mega_forward_runner.py
    python genome/mutation_lab/mega_forward_runner.py --dry-run
"""

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
OUTPUT_FILE = REPO / "alpha_engine" / "data" / "mega_strategy_picks.json"

# Import all signal functions
try:
    from genome.mutation_lab.mega_crypto_strategies import (
        signal_volume_atr_momentum, signal_funding_convergence, signal_rsi_divergence,
        signal_vwap_reversal, signal_ema_crossover, signal_bollinger_squeeze,
        signal_macd_histogram, signal_stochastic, signal_atr_trailing,
        signal_daily_range_rev, signal_heikin_ashi, signal_donchian,
        signal_adx_trend, signal_ichimoku, signal_keltner, signal_supertrend,
        signal_ttm_squeeze,
    )
    CRYPTO_SIGNALS = {
        "mega_volume_atr_momentum": signal_volume_atr_momentum,
        "mega_funding_convergence": signal_funding_convergence,
        "mega_rsi_divergence": signal_rsi_divergence,
        "mega_vwap_reversal": signal_vwap_reversal,
        "mega_ema_crossover": signal_ema_crossover,
        "mega_bollinger_squeeze": signal_bollinger_squeeze,
        "mega_macd_histogram": signal_macd_histogram,
        "mega_stochastic": signal_stochastic,
        "mega_atr_trailing": signal_atr_trailing,
        "mega_daily_range_rev": signal_daily_range_rev,
        "mega_heikin_ashi": signal_heikin_ashi,
        "mega_donchian": signal_donchian,
        "mega_adx_trend": signal_adx_trend,
        "mega_ichimoku": signal_ichimoku,
        "mega_keltner": signal_keltner,
        "mega_supertrend": signal_supertrend,
        "mega_ttm_squeeze": signal_ttm_squeeze,
    }
except ImportError as e:
    log.warning("Could not import crypto strategies: %s", e)
    CRYPTO_SIGNALS = {}

# Symbols to scan
CRYPTO_SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT",
    "SUIUSDT", "NEARUSDT", "FETUSDT", "SEIUSDT", "LTCUSDT",
    "ARBUSDT", "ETCUSDT", "CHZUSDT", "HBARUSDT", "ATOMUSDT",
]

BINANCE_MIRRORS = [
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
]


def fetch_ohlcv(symbol: str, interval: str = "1d", limit: int = 100) -> pd.DataFrame:
    """Fetch OHLCV from Binance with mirror failover."""
    import requests
    for mirror in BINANCE_MIRRORS:
        try:
            url = f"{mirror}/api/v3/klines"
            params = {"symbol": symbol, "interval": interval, "limit": limit}
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code == 451:
                continue  # Geo-blocked, try next
            resp.raise_for_status()
            data = resp.json()
            df = pd.DataFrame(data, columns=[
                "open_time", "open", "high", "low", "close", "volume",
                "close_time", "quote_volume", "trades", "taker_buy_base",
                "taker_buy_quote", "ignore"
            ])
            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            df["datetime"] = pd.to_datetime(df["open_time"], unit="ms")
            df.set_index("datetime", inplace=True)
            return df
        except Exception:
            continue
    return pd.DataFrame()


def run_scan(dry_run: bool = False) -> list:
    """Run all MEGA crypto strategies against live data."""
    picks = []
    now = datetime.now(timezone.utc)

    for symbol in CRYPTO_SYMBOLS:
        log.info(f"Scanning {symbol}...")
        df = fetch_ohlcv(symbol)
        if df.empty or len(df) < 30:
            log.warning(f"  {symbol}: insufficient data ({len(df)} bars)")
            continue

        for strat_name, signal_fn in CRYPTO_SIGNALS.items():
            try:
                result = signal_fn(df)
                if not result or not result.get("signal"):
                    continue

                direction = result.get("direction", "LONG").upper()
                score = float(result.get("score", 0.5))
                entry = float(df["close"].iloc[-1])
                tp = float(result.get("tp", entry * 1.03))
                sl = float(result.get("sl", entry * 0.97))

                # Skip weak signals
                if score < 0.4:
                    continue

                pick = {
                    "symbol": symbol,
                    "strategy": strat_name,
                    "direction": direction,
                    "entry_price": round(entry, 8),
                    "take_profit": round(tp, 8),
                    "stop_loss": round(sl, 8),
                    "confidence": round(min(score, 0.85), 3),
                    "score": round(score * 100, 1),
                    "source_system": "mega_strategies",
                    "asset_class": "CRYPTO",
                    "trade_timeframe": "SWING",
                    "timestamp": now.isoformat(),
                    "created_at": now.isoformat(),
                    "_mega_strategy": True,
                    "_signal_details": {
                        k: v for k, v in result.items()
                        if k not in ("signal", "direction", "tp", "sl", "score")
                    },
                }
                picks.append(pick)
                log.info(f"  {symbol} {strat_name}: {direction} score={score:.2f}")

            except Exception as e:
                log.debug(f"  {symbol} {strat_name}: error {e}")
                continue

    log.info(f"\nTotal picks: {len(picks)}")

    if dry_run:
        log.info("[DRY RUN] Not writing files.")
        for p in picks[:10]:
            log.info(f"  {p['symbol']} {p['strategy']} {p['direction']} score={p['score']}")
        return picks

    # Write picks
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    output = {
        "generated_at": now.isoformat(),
        "strategy_count": len(CRYPTO_SIGNALS),
        "symbol_count": len(CRYPTO_SYMBOLS),
        "picks_count": len(picks),
        "picks": picks,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    log.info(f"Saved {len(picks)} picks to {OUTPUT_FILE}")

    return picks


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    run_scan(dry_run=dry)
