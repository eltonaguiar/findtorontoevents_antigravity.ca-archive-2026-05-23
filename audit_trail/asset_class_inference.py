"""Symbol → asset_class inference.

Used by the pick_outcome_ledger writer and by downstream consumers to
normalize asset_class when upstream sources leave it as 'unknown' (true of
~5,150 of 7,058 closed picks as of 2026-04-11).
"""
from __future__ import annotations

_CRYPTO_EXCHANGES = {"BINANCE", "OKX", "BYBIT", "KCEX", "COINBASE", "KRAKEN",
                     "GATE", "HUOBI", "MEXC", "BITGET"}
_FUTURES_EXCHANGES = {"CME", "CME_MINI", "CBOT", "CBOT_MINI", "EUREX"}
_COMMODITY_EXCHANGES = {"NYMEX", "COMEX", "NYMEX_MINI", "ICEUS"}
_EQUITY_EXCHANGES = {"NYSE", "NASDAQ", "NYSE_ARCA", "OTC", "TSX", "LSE"}
_ETF_EXCHANGES = {"AMEX"}
_FOREX_EXCHANGES = {"OANDA", "FX", "FX_IDC", "FOREXCOM"}

_BOND_TICKERS = {"TLT", "IEF", "BND", "AGG", "LQD", "HYG", "TIP", "SHY",
                 "GOVT", "BIL", "VGK", "EMB"}


def infer_asset_class(symbol: str | None, explicit: str | None = None) -> str:
    """Return a canonical asset_class for a ticker symbol.

    Args:
        symbol: The ticker, optionally with exchange prefix (e.g. 'NYSE:T' or
            'BTCUSDT').
        explicit: If the caller already knows the asset class, honour it and
            skip inference.

    Returns:
        One of: 'crypto', 'futures', 'commodity', 'equity', 'etf', 'forex',
        'bond', 'unknown'.
    """
    if explicit:
        return str(explicit).strip().lower()
    if not symbol:
        return "unknown"

    sym = str(symbol).strip().upper()
    if not sym:
        return "unknown"

    if ":" in sym:
        exchange, _, ticker = sym.partition(":")
        exchange = exchange.strip()
        ticker = ticker.strip()

        # AMEX / NASDAQ can hold both ETFs and bond ETFs — check bond tickers first
        ticker_core = ticker.rstrip("!").rstrip("1").rstrip(".P")
        if ticker_core in _BOND_TICKERS:
            return "bond"
        if exchange in _CRYPTO_EXCHANGES:
            return "crypto"
        if exchange in _FUTURES_EXCHANGES:
            return "futures"
        if exchange in _COMMODITY_EXCHANGES:
            return "commodity"
        if exchange in _EQUITY_EXCHANGES:
            return "equity"
        if exchange in _ETF_EXCHANGES:
            return "etf"
        if exchange in _FOREX_EXCHANGES:
            return "forex"
        return "unknown"

    # No exchange prefix — fall back to ticker pattern
    if sym.endswith("USDT") or sym.endswith("USD") or sym.endswith("USDC") or sym.endswith("BUSD"):
        return "crypto"
    if sym in _BOND_TICKERS:
        return "bond"
    return "unknown"
