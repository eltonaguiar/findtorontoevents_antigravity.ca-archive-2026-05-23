"""
tools.signal_handlers.fetch_candles
====================================
Thin dispatcher in front of the repo's existing OHLCV fetchers.

Why this module exists
----------------------
Mutation code (`mutations/regime_gate_cta.py`, future expansions) needs a
single uniform candle-fetch entrypoint that:
  1. Honors the project mandate (CLAUDE.md): never single-Binance — always
     a 3+ fallback chain. We delegate to the existing
     `alpha_engine.crypto_data_failover.fetch_klines` which already
     implements Binance mirrors -> Bybit -> KuCoin -> CoinGecko ->
     CryptoCompare with a circuit-breaker.
  2. Handles non-crypto symbols (futures `CL=F`, forex `EURUSD=X`,
     indices `^VIX`, equities `AAPL`) via `yfinance`, matching the
     pattern used elsewhere in the repo
     (alpha_engine/equity_strategies.py, growth_stock_screener.py, etc.).

Contract
--------
    candles = fetch_candles(symbol, timeframe, limit=N)
    # returns: list[dict] with keys: open, high, low, close, volume, timestamp
    # timestamp is integer ms since epoch (UTC).
    # Returns []  on total failure (all sources exhausted, network down,
    # symbol unrecognized, yfinance import missing, etc.) — callers must
    # tolerate the empty case.
"""

from __future__ import annotations

import logging
import re
from typing import List, Dict, Any, Optional

_log = logging.getLogger("tools.signal_handlers.fetch_candles")


# --------------------------------------------------------------------------
# Symbol classification
# --------------------------------------------------------------------------
_CRYPTO_QUOTE_SUFFIXES = ("USDT", "BUSD", "USDC", "PERP")
_EXCHANGE_PREFIX_RE = re.compile(r"^[A-Z]{2,8}:(.+)$")


def _strip_exchange_prefix(symbol: str) -> str:
    """NASDAQ:AAPL -> AAPL ; BINANCE:BTCUSDT -> BTCUSDT."""
    m = _EXCHANGE_PREFIX_RE.match(symbol or "")
    return m.group(1) if m else symbol


def _classify(symbol: str) -> str:
    """Return one of: 'crypto' | 'futures' | 'forex' | 'index' | 'equity'."""
    if not symbol:
        return "equity"
    s = symbol.upper()
    if s.endswith("=F"):
        return "futures"
    if s.endswith("=X"):
        return "forex"
    if s.startswith("^"):
        return "index"
    # Crypto: ends in USDT/BUSD/USDC/PERP, or in USD with no separators
    for suffix in _CRYPTO_QUOTE_SUFFIXES:
        if s.endswith(suffix):
            return "crypto"
    if s.endswith("USD") and len(s) > 3 and s.replace("USD", "").isalpha():
        # e.g. BTCUSD, ETHUSD
        return "crypto"
    return "equity"


# --------------------------------------------------------------------------
# Crypto path — reuses alpha_engine.crypto_data_failover
# --------------------------------------------------------------------------
def _fetch_crypto_candles(symbol: str, timeframe: str, limit: int) -> List[Dict[str, Any]]:
    try:
        from alpha_engine.crypto_data_failover import fetch_klines
    except ImportError as e:
        _log.warning("crypto_data_failover unavailable: %s", e)
        return []

    klines = fetch_klines(symbol, timeframe, limit=limit) or []
    # Binance kline shape: [ts_ms, o, h, l, c, v, close_ts, ...] (strings)
    out: List[Dict[str, Any]] = []
    for k in klines:
        try:
            out.append({
                "timestamp": int(k[0]),
                "open":   float(k[1]),
                "high":   float(k[2]),
                "low":    float(k[3]),
                "close":  float(k[4]),
                "volume": float(k[5]),
            })
        except (ValueError, IndexError, TypeError):
            continue
    return out


# --------------------------------------------------------------------------
# yfinance path — futures / forex / indices / equity
# --------------------------------------------------------------------------
# yfinance interval map (only the ones we support cleanly)
_YF_INTERVAL_MAP = {
    "1m": "1m", "2m": "2m", "5m": "5m", "15m": "15m", "30m": "30m",
    "60m": "60m", "1h": "60m", "90m": "90m",
    "4h": "1h",        # yfinance has no native 4h; 1h is the best fallback
    "1d": "1d", "1day": "1d", "1D": "1d",
    "1wk": "1wk", "1w": "1wk", "1mo": "1mo",
}

# Period heuristic — give yfinance enough history to honor `limit`
def _yf_period_for(timeframe: str, limit: int) -> str:
    tf = (timeframe or "").lower()
    if tf in ("1m", "2m", "5m"):
        return "5d"    # yfinance caps 1m@7d
    if tf in ("15m", "30m", "60m", "1h"):
        return "60d"
    if tf in ("4h",):
        return "120d"
    if tf in ("1d", "1day"):
        # roughly: limit days + 30% buffer, capped at 5y
        days = min(int(limit * 1.4) + 5, 365 * 5)
        return f"{days}d"
    if tf in ("1wk", "1w"):
        return "5y"
    return "1y"


def _fetch_yf_candles(symbol: str, timeframe: str, limit: int) -> List[Dict[str, Any]]:
    try:
        import yfinance as yf
    except ImportError:
        _log.warning("yfinance not installed; cannot fetch %s", symbol)
        return []

    yf_interval = _YF_INTERVAL_MAP.get(timeframe, _YF_INTERVAL_MAP.get(timeframe.lower(), "1d"))
    period = _yf_period_for(timeframe, limit)
    try:
        df = yf.download(
            symbol, period=period, interval=yf_interval,
            auto_adjust=True, progress=False, threads=False,
        )
    except Exception as e:
        _log.warning("yfinance.download(%s) failed: %s", symbol, e)
        return []

    if df is None or df.empty:
        return []

    # Handle multi-index columns (yfinance returns MultiIndex when given a list/some cases)
    try:
        import pandas as pd  # noqa
        if hasattr(df.columns, "get_level_values"):
            try:
                df.columns = df.columns.get_level_values(0)
            except Exception:
                pass
    except ImportError:
        pass

    # Tail to limit
    df = df.tail(limit)

    out: List[Dict[str, Any]] = []
    for ts, row in df.iterrows():
        try:
            ts_ms = int(ts.timestamp() * 1000) if hasattr(ts, "timestamp") else int(ts)
        except Exception:
            continue
        try:
            out.append({
                "timestamp": ts_ms,
                "open":   float(row.get("Open")  if hasattr(row, "get") else row["Open"]),
                "high":   float(row.get("High")  if hasattr(row, "get") else row["High"]),
                "low":    float(row.get("Low")   if hasattr(row, "get") else row["Low"]),
                "close":  float(row.get("Close") if hasattr(row, "get") else row["Close"]),
                "volume": float(row.get("Volume", 0.0) if hasattr(row, "get") else row.get("Volume", 0.0) or 0.0),
            })
        except (KeyError, ValueError, TypeError):
            continue
    return out


# --------------------------------------------------------------------------
# Public dispatcher
# --------------------------------------------------------------------------
def fetch_candles(
    symbol: str,
    timeframe: str,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """
    Fetch OHLCV bars for any supported symbol shape.

    Returns []  on any failure (caller must handle empty list).
    """
    if not symbol:
        return []

    # Strip "EXCHANGE:" prefix and re-dispatch on the bare ticker
    bare = _strip_exchange_prefix(symbol)

    cls = _classify(bare)
    if cls == "crypto":
        return _fetch_crypto_candles(bare, timeframe, limit)
    # futures / forex / index / equity all go through yfinance
    return _fetch_yf_candles(bare, timeframe, limit)


__all__ = ["fetch_candles"]
