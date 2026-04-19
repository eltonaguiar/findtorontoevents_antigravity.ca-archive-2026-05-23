"""
Expanded Yahoo Finance symbol universes for mega-sweep backtests (daily OHLCV).

Tickers are liquid proxies; adjust if delisted.
"""

from __future__ import annotations

# yfinance crypto *-USD
CRYPTO_USD: list[str] = [
    "BTC-USD",
    "ETH-USD",
    "SOL-USD",
    "BNB-USD",
    "XRP-USD",
    "ADA-USD",
    "DOGE-USD",
    "AVAX-USD",
    "DOT-USD",
    "LINK-USD",
    "LTC-USD",
    "ATOM-USD",
    "NEAR-USD",
    "APT-USD",
    "ARB-USD",
]

FOREX_MAJOR: list[str] = [
    "EURUSD=X",
    "GBPUSD=X",
    "USDJPY=X",
    "AUDUSD=X",
    "USDCAD=X",
    "NZDUSD=X",
    "USDCHF=X",
    "EURJPY=X",
    "GBPJPY=X",
    "EURGBP=X",
]

# Large-cap + core sector / style ETFs (liquid)
EQUITY_UNIVERSE: list[str] = [
    "SPY",
    "QQQ",
    "IWM",
    "DIA",
    "XLF",
    "XLK",
    "XLE",
    "XLV",
    "XLI",
    "XLY",
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "NVDA",
    "META",
    "JPM",
    "XOM",
    "JNJ",
]

COMMODITY_ETF: list[str] = [
    "GLD",
    "SLV",
    "USO",
    "UNG",
    "DBC",
    "PDBC",
    "CPER",
    "WEAT",
    "GDX",
    "SIL",
]
