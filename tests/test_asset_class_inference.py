"""Tests for symbol → asset_class inference."""
import pytest
from audit_trail.asset_class_inference import infer_asset_class


@pytest.mark.parametrize("symbol,expected", [
    # Crypto - exchange prefixes
    ("BINANCE:BTCUSDT", "crypto"),
    ("BINANCE:ETHUSDT.P", "crypto"),
    ("OKX:SOLUSDT", "crypto"),
    ("BYBIT:DOGEUSDT", "crypto"),
    ("KCEX:OMUSDT.P", "crypto"),
    ("COINBASE:BTC-USD", "crypto"),
    # Crypto - no prefix, ticker pattern
    ("BTCUSDT", "crypto"),
    ("ETHUSDT", "crypto"),
    # Futures - CME/NYMEX/COMEX prefixes
    ("CME_MINI:MES1!", "futures"),
    ("CME_MINI:MNQ1!", "futures"),
    ("CBOT_MINI:MYM1!", "futures"),
    ("CME:6E1!", "futures"),
    # Commodities - NYMEX/COMEX
    ("NYMEX:NG1!", "commodity"),
    ("NYMEX:CL1!", "commodity"),
    ("NYMEX:MCL1!", "commodity"),
    ("COMEX:GC1!", "commodity"),
    # Equities
    ("NYSE:T", "equity"),
    ("NYSE:BAC", "equity"),
    ("NYSE:F", "equity"),
    ("NASDAQ:AAPL", "equity"),
    ("NASDAQ:INTC", "equity"),
    # ETFs
    ("AMEX:SPY", "etf"),
    ("AMEX:IWM", "etf"),
    ("AMEX:GLD", "etf"),
    ("AMEX:QQQ", "etf"),
    # Forex
    ("OANDA:EURUSD", "forex"),
    ("FX:GBPUSD", "forex"),
    ("FX_IDC:USDJPY", "forex"),
])
def test_known_symbols(symbol, expected):
    assert infer_asset_class(symbol) == expected


def test_unknown_symbol_returns_unknown():
    assert infer_asset_class("MYSTERY:FOO") == "unknown"


def test_empty_symbol_returns_unknown():
    assert infer_asset_class("") == "unknown"
    assert infer_asset_class(None) == "unknown"


def test_bond_etfs_classified_as_bond():
    # Bond ETFs are special-cased by ticker
    assert infer_asset_class("AMEX:TLT") == "bond"
    assert infer_asset_class("AMEX:IEF") == "bond"
    assert infer_asset_class("NASDAQ:BND") == "bond"


def test_override_via_explicit_asset_class():
    # If the caller already knows the asset class, honour it
    assert infer_asset_class("MYSTERY:FOO", explicit="crypto") == "crypto"
