"""
tools.signal_handlers — unified candle/OHLCV fetcher for mutation upstream code.

Public API:
    from tools.signal_handlers import fetch_candles
    candles = fetch_candles(symbol, timeframe, limit=N)
    # -> list[dict]  with keys: open, high, low, close, volume, timestamp

Routing (by symbol shape):
    *USDT / *USD / *PERP   -> alpha_engine.crypto_data_failover.fetch_klines
                              (Binance mirrors -> Bybit -> KuCoin -> CoinGecko
                              -> CryptoCompare; matches CLAUDE.md API Failover Rule)
    *=F                    -> yfinance (futures: CL=F, ES=F, GC=F, ...)
    *=X                    -> yfinance (forex: EURUSD=X, GBPUSD=X, ...)
    ^*                     -> yfinance (indices: ^VIX, ^GSPC, ...)
    EXCHANGE:TICKER        -> strip prefix, re-dispatch (NASDAQ:AAPL -> AAPL)
    other                  -> yfinance equity fallback (AAPL, TSLA, ...)
"""

from __future__ import annotations

from .fetch_candles import fetch_candles  # noqa: F401

__all__ = ["fetch_candles"]
