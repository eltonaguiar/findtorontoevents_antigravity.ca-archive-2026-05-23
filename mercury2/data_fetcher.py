# -*- coding: utf-8 -*-
"""Mercury 2 — Data fetcher (Binance REST, no ccxt)."""

import time, requests, logging, numpy as np, pandas as pd

log = logging.getLogger("mercury2.data")

BINANCE_BASE = "https://api.binance.com"
BINANCE_FAPI = "https://fapi.binance.com"


def fetch_ohlcv(symbol: str, interval: str = "1h", limit: int = 300,
                start_ms: int | None = None) -> pd.DataFrame:
    """Fetch OHLCV candles from Binance spot."""
    url = f"{BINANCE_BASE}/api/v3/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    if start_ms:
        params["startTime"] = start_ms

    all_rows = []
    while True:
        try:
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            log.warning(f"  [fetch] {symbol} failed: {e}")
            break

        if not data:
            break

        all_rows.extend(data)

        # If we got less than limit, we've reached the end
        if len(data) < limit:
            break

        # If no start_ms was provided, we only wanted `limit` bars
        if start_ms is None:
            break

        # Move forward for next batch
        params["startTime"] = data[-1][0] + 1
        time.sleep(0.1)  # Rate limiting

    if not all_rows:
        return pd.DataFrame()

    df = pd.DataFrame(all_rows, columns=[
        "ts", "open", "high", "low", "close", "volume",
        "close_time", "quote_vol", "trades", "taker_buy_base",
        "taker_buy_quote", "ignore"
    ])
    df["ts"] = pd.to_datetime(df["ts"], unit="ms")
    df.set_index("ts", inplace=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    df = df[["open", "high", "low", "close", "volume"]]
    df = df[~df.index.duplicated(keep="last")]
    return df


def fetch_funding_rate(symbol: str, limit: int = 100) -> pd.Series:
    """Fetch recent funding rates from Binance Futures."""
    url = f"{BINANCE_FAPI}/fapi/v1/fundingRate"
    try:
        resp = requests.get(url, params={"symbol": symbol, "limit": limit}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        log.warning(f"  [funding] {symbol} failed: {e}")
        return pd.Series(dtype=float)

    if not data:
        return pd.Series(dtype=float)

    ts = [pd.to_datetime(d["fundingTime"], unit="ms") for d in data]
    rates = [float(d["fundingRate"]) for d in data]
    return pd.Series(rates, index=ts, name="funding")


def fetch_fear_greed() -> int:
    """Fetch current Fear & Greed index."""
    try:
        resp = requests.get(
            "https://api.alternative.me/fng/?limit=1&format=json", timeout=5
        )
        return int(resp.json()["data"][0]["value"])
    except Exception:
        return 50


def fetch_btc_dominance() -> float:
    """Fetch BTC dominance from CoinGecko."""
    try:
        resp = requests.get(
            "https://api.coingecko.com/api/v3/global", timeout=5
        )
        return float(resp.json()["data"]["market_cap_percentage"]["btc"])
    except Exception:
        return 0.0


def fetch_all_symbols(symbols: list[str], interval: str = "1h",
                      limit: int = 300, start_ms: int | None = None) -> dict[str, pd.DataFrame]:
    """Fetch OHLCV for all symbols, return dict."""
    result = {}
    for sym in symbols:
        df = fetch_ohlcv(sym, interval, limit, start_ms)
        if not df.empty:
            result[sym] = df
            log.info(f"  [fetch] {sym}: {len(df)} bars")
        else:
            log.warning(f"  [fetch] {sym}: no data")
        time.sleep(0.05)  # Rate limit
    return result
