"""
Data Fetcher — Binance OHLCV for 30 pairs × 5 timeframes
==========================================================
Uses public Binance API (no auth required).
Caches data locally to avoid re-fetching during training.
"""

import json
import time
import requests
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, List, Dict

from .config import (
    CRYPTO_PAIRS, TIMEFRAMES, BINANCE_SPOT_BASE,
    BINANCE_FUTURES_BASE, FEAR_GREED_URL, DATA_DIR,
)


def fetch_klines(symbol: str, interval: str, limit: int = 1000,
                 cache: bool = True) -> pd.DataFrame:
    """
    Fetch OHLCV klines from Binance public API.
    
    Args:
        symbol: e.g. "BTCUSDT"
        interval: e.g. "1h", "4h", "1d"
        limit: number of candles (auto-batches if > 1000)
        cache: whether to cache to disk
    
    Returns:
        DataFrame with columns: [open, high, low, close, volume]
    """
    cache_dir = DATA_DIR / "klines"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{symbol}_{interval}_{limit}.parquet"
    
    # Use cached data if less than 1 hour old
    if cache and cache_file.exists():
        mtime = cache_file.stat().st_mtime
        age_hours = (time.time() - mtime) / 3600
        if age_hours < 1.0:
            try:
                return pd.read_parquet(cache_file)
            except Exception:
                pass
    
    # For limits > 1000 we need to batch fetch
    if limit > 1000:
        df = _batch_fetch_klines(symbol, interval, limit)
    else:
        df = _single_fetch_klines(symbol, interval, limit)
    
    if df.empty:
        # Try cached data even if stale
        if cache and cache_file.exists():
            try:
                return pd.read_parquet(cache_file)
            except Exception:
                pass
        return pd.DataFrame()
    
    if cache:
        try:
            df.to_parquet(cache_file)
        except Exception:
            pass
    
    return df


def _single_fetch_klines(symbol: str, interval: str, limit: int) -> pd.DataFrame:
    """Fetch up to 1000 candles in a single API call."""
    url = f"{BINANCE_SPOT_BASE}/api/v3/klines"
    params = {"symbol": symbol, "interval": interval, "limit": min(limit, 1000)}
    
    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"[WARN] Failed to fetch {symbol} {interval}: {e}")
        return pd.DataFrame()
    
    if not data:
        return pd.DataFrame()
    
    return _parse_klines(data)


def _batch_fetch_klines(symbol: str, interval: str, total_candles: int) -> pd.DataFrame:
    """Fetch > 1000 candles using multiple API calls (paginated backward)."""
    all_dfs = []
    end_time = int(datetime.now(timezone.utc).timestamp() * 1000)
    remaining = total_candles
    batch_num = 0
    
    while remaining > 0:
        batch_size = min(remaining, 1000)
        url = f"{BINANCE_SPOT_BASE}/api/v3/klines"
        params = {
            "symbol": symbol,
            "interval": interval,
            "limit": batch_size,
            "endTime": end_time,
        }
        
        try:
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[WARN] Batch {batch_num} failed for {symbol}: {e}")
            break
        
        if not data:
            break
        
        df_batch = _parse_klines(data)
        all_dfs.append(df_batch)
        
        # Move end_time to before earliest candle in this batch
        end_time = int(data[0][0]) - 1
        remaining -= len(data)
        batch_num += 1
        time.sleep(0.15)  # Rate limiting
    
    if not all_dfs:
        return pd.DataFrame()
    
    df = pd.concat(all_dfs)
    df.sort_index(inplace=True)
    df = df[~df.index.duplicated(keep='first')]
    return df


def _parse_klines(data: list) -> pd.DataFrame:
    """Parse raw Binance klines API response into DataFrame."""
    df = pd.DataFrame(data, columns=[
        "timestamp", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades", "taker_buy_base",
        "taker_buy_quote", "ignore"
    ])
    
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    
    df = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
    df.set_index("timestamp", inplace=True)
    return df


def fetch_all_pairs_timeframe(pairs: Optional[List[str]] = None,
                               timeframe: str = "1h",
                               limit: Optional[int] = None) -> Dict[str, pd.DataFrame]:
    """
    Fetch OHLCV data for all pairs for a given timeframe.
    
    Returns: {symbol: DataFrame}
    """
    if pairs is None:
        pairs = CRYPTO_PAIRS
    
    tf_config = TIMEFRAMES.get(timeframe, TIMEFRAMES["1h"])
    if limit is None:
        limit = tf_config["limit"]
    
    data = {}
    for i, symbol in enumerate(pairs):
        df = fetch_klines(symbol, tf_config["interval"], limit)
        if not df.empty:
            data[symbol] = df
        
        # Rate limiting: 1200 requests/min for Binance
        if (i + 1) % 10 == 0:
            time.sleep(0.5)
    
    print(f"  Fetched {len(data)}/{len(pairs)} pairs for {timeframe}")
    return data


def fetch_all_data() -> Dict[str, Dict[str, pd.DataFrame]]:
    """
    Fetch all 30 pairs × 5 timeframes.
    
    Returns: {timeframe: {symbol: DataFrame}}
    """
    all_data = {}
    for tf_name in TIMEFRAMES:
        print(f"[{tf_name}] Fetching {len(CRYPTO_PAIRS)} pairs...")
        all_data[tf_name] = fetch_all_pairs_timeframe(timeframe=tf_name)
        time.sleep(1)  # Courtesy delay between timeframes
    
    return all_data


def fetch_fear_greed() -> float:
    """Fetch current Fear & Greed index (0-100)."""
    try:
        resp = requests.get(FEAR_GREED_URL, timeout=5)
        data = resp.json()
        return float(data["data"][0]["value"])
    except Exception:
        return 50.0  # Neutral fallback


def fetch_funding_rates(symbols: Optional[List[str]] = None) -> Dict[str, float]:
    """
    Fetch Binance Futures funding rates for all symbols.
    Returns: {symbol: funding_rate}
    """
    if symbols is None:
        symbols = CRYPTO_PAIRS
    
    rates = {}
    try:
        # Batch endpoint: get all funding rates at once
        url = f"{BINANCE_FUTURES_BASE}/fapi/v1/premiumIndex"
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        for item in data:
            sym = item.get("symbol", "")
            if sym in symbols:
                rates[sym] = float(item.get("lastFundingRate", 0))
    except Exception as e:
        print(f"[WARN] Failed to fetch funding rates: {e}")
    
    return rates


def fetch_training_data(symbol: str, timeframe: str, days: int = 365) -> pd.DataFrame:
    """
    Fetch extended historical data for training.
    Uses multiple API calls to get more than 1000 candles.
    """
    tf_config = TIMEFRAMES.get(timeframe, TIMEFRAMES["1h"])
    interval = tf_config["interval"]
    
    # Calculate how many candles we need
    candle_minutes = {
        "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440,
    }
    minutes_per_candle = candle_minutes.get(interval, 60)
    total_candles = int(days * 24 * 60 / minutes_per_candle)
    
    if total_candles <= 1000:
        return fetch_klines(symbol, interval, total_candles, cache=True)
    
    # Fetch in batches of 1000
    all_dfs = []
    end_time = int(datetime.now(timezone.utc).timestamp() * 1000)
    remaining = total_candles
    
    while remaining > 0:
        batch_size = min(remaining, 1000)
        url = f"{BINANCE_SPOT_BASE}/api/v3/klines"
        params = {
            "symbol": symbol,
            "interval": interval,
            "limit": batch_size,
            "endTime": end_time,
        }
        
        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[WARN] Batch fetch failed for {symbol}: {e}")
            break
        
        if not data:
            break
        
        df_batch = pd.DataFrame(data, columns=[
            "timestamp", "open", "high", "low", "close", "volume",
            "close_time", "quote_volume", "trades", "taker_buy_base",
            "taker_buy_quote", "ignore"
        ])
        
        df_batch["timestamp"] = pd.to_datetime(df_batch["timestamp"], unit="ms", utc=True)
        for col in ["open", "high", "low", "close", "volume"]:
            df_batch[col] = df_batch[col].astype(float)
        
        df_batch = df_batch[["timestamp", "open", "high", "low", "close", "volume"]]
        all_dfs.append(df_batch)
        
        # Move end_time to before the earliest candle in this batch
        end_time = int(data[0][0]) - 1
        remaining -= batch_size
        time.sleep(0.2)  # Rate limiting
    
    if not all_dfs:
        return pd.DataFrame()
    
    df = pd.concat(all_dfs, ignore_index=True)
    df.sort_values("timestamp", inplace=True)
    df.drop_duplicates(subset="timestamp", inplace=True)
    df.set_index("timestamp", inplace=True)
    
    return df
