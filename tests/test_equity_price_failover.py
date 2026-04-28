"""Tests for `alpha_engine.equity_price_failover`.

Contract verified:
  - Failover walks the chain in tier order.
  - Returning None from one adapter advances to the next.
  - All-sources-failed returns None gracefully.
  - 1-hour disk cache is respected (TTL + invalidation).
  - Public-API shapes match what `value_screener_runner` expects.
  - Network is stubbed throughout — these tests are sandbox-safe.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest

import alpha_engine.equity_price_failover as epf


# ---------------------------------------------------------------------------
# Fixtures: redirect cache to tmp + reset module-level chain hooks
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _isolate_module(tmp_path, monkeypatch):
    """Each test gets a clean cache dir + restored chain + scrubbed env."""
    monkeypatch.setattr(epf, "CACHE_DIR", tmp_path / "cache")
    # Default: no API keys present in test sandbox unless explicitly set.
    for var in (
        "FINNHUB_API_KEY", "FINNHUB",
        "TIINGO_API_KEY", "TWELVE_DATA_API_KEY",
        "ALPHA_VANTAGE_API_KEY", "FMP_API_KEY",
        "POLYGON_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)
    yield


# ---------------------------------------------------------------------------
# Chain orchestration
# ---------------------------------------------------------------------------
def test_chain_walks_in_order_first_success_wins(monkeypatch):
    calls: list[str] = []

    def good(t: str):
        calls.append("good")
        return {"price": 100.0, "volume": 10, "asof": "2026-04-28", "source": "good"}

    def never(t: str):
        calls.append("never")
        return {"price": 999.0, "volume": 0, "asof": "x", "source": "never"}

    monkeypatch.setattr(epf, "_QUOTE_CHAIN", [good, never])
    q = epf.fetch_quote("AAPL", use_cache=False)
    assert q is not None
    assert q["source"] == "good"
    assert q["price"] == 100.0
    # Chain must short-circuit on first success
    assert calls == ["good"]


def test_chain_falls_through_when_first_returns_none(monkeypatch):
    calls: list[str] = []

    def fail(t: str):
        calls.append("fail")
        return None

    def good(t: str):
        calls.append("good")
        return {"price": 50.0, "volume": 1, "asof": "2026-04-28", "source": "good"}

    monkeypatch.setattr(epf, "_QUOTE_CHAIN", [fail, good])
    q = epf.fetch_quote("MSFT", use_cache=False)
    assert q["source"] == "good"
    assert calls == ["fail", "good"]


def test_chain_falls_through_when_adapter_raises(monkeypatch):
    calls: list[str] = []

    def crash(t: str):
        calls.append("crash")
        raise RuntimeError("adapter blew up")

    def good(t: str):
        calls.append("good")
        return {"price": 7.0, "volume": 1, "asof": "2026-04-28", "source": "good"}

    monkeypatch.setattr(epf, "_QUOTE_CHAIN", [crash, good])
    q = epf.fetch_quote("GOOG", use_cache=False)
    assert q["source"] == "good"
    assert calls == ["crash", "good"]


def test_all_chain_failures_return_none(monkeypatch):
    monkeypatch.setattr(
        epf, "_QUOTE_CHAIN",
        [lambda t: None, lambda t: None, lambda t: None],
    )
    assert epf.fetch_quote("XXX", use_cache=False) is None


def test_market_cap_chain_walks_in_order(monkeypatch):
    monkeypatch.setattr(
        epf, "_MARKETCAP_CHAIN",
        [lambda t: None, lambda t: 1.5e12, lambda t: 9e12],
    )
    assert epf.fetch_market_cap("AAPL", use_cache=False) == 1.5e12


def test_market_cap_skips_zero_or_negative(monkeypatch):
    monkeypatch.setattr(
        epf, "_MARKETCAP_CHAIN",
        [lambda t: 0.0, lambda t: -50, lambda t: 5e9],
    )
    assert epf.fetch_market_cap("BAC", use_cache=False) == 5e9


def test_market_cap_all_failures_returns_none(monkeypatch):
    monkeypatch.setattr(
        epf, "_MARKETCAP_CHAIN",
        [lambda t: None, lambda t: 0.0],
    )
    assert epf.fetch_market_cap("FAIL", use_cache=False) is None


# ---------------------------------------------------------------------------
# Caching
# ---------------------------------------------------------------------------
def test_cache_round_trip_within_ttl(monkeypatch):
    calls = {"n": 0}

    def src(t):
        calls["n"] += 1
        return {"price": 42.0, "volume": 5, "asof": "2026-04-28", "source": "src"}

    monkeypatch.setattr(epf, "_QUOTE_CHAIN", [src])
    q1 = epf.fetch_quote("CCC")
    q2 = epf.fetch_quote("CCC")
    assert q1 == q2
    assert q1["price"] == 42.0
    assert calls["n"] == 1, "cache should suppress a 2nd network call"


def test_cache_invalidates_after_ttl(monkeypatch):
    monkeypatch.setattr(epf, "CACHE_TTL_SEC", 0)  # immediate expiry
    calls = {"n": 0}

    def src(t):
        calls["n"] += 1
        return {"price": 1.0 + calls["n"], "volume": 0, "asof": "x", "source": "src"}

    monkeypatch.setattr(epf, "_QUOTE_CHAIN", [src])
    q1 = epf.fetch_quote("DDD")
    # Sleep a microsecond to make sure mtime advances past the TTL window
    time.sleep(0.01)
    q2 = epf.fetch_quote("DDD")
    assert q1["price"] != q2["price"]
    assert calls["n"] == 2


def test_cache_disabled_via_use_cache_false(monkeypatch):
    calls = {"n": 0}

    def src(t):
        calls["n"] += 1
        return {"price": 11.0, "volume": 0, "asof": "x", "source": "src"}

    monkeypatch.setattr(epf, "_QUOTE_CHAIN", [src])
    epf.fetch_quote("EEE", use_cache=False)
    epf.fetch_quote("EEE", use_cache=False)
    assert calls["n"] == 2


def test_market_cap_cached_separately_from_quote(monkeypatch, tmp_path):
    monkeypatch.setattr(epf, "_MARKETCAP_CHAIN", [lambda t: 7.5e11])
    epf.fetch_market_cap("FFF")
    p = epf._cache_path("FFF", "marketcap")
    assert p.exists()
    payload = json.loads(p.read_text(encoding="utf-8"))
    assert payload["market_cap"] == 7.5e11


def test_quote_cache_strips_private_fields(monkeypatch):
    """Adapters may return _market_cap (FMP piggyback) — must not leak to disk."""

    def fmp_like(t):
        return {"price": 200.0, "volume": 1, "asof": "x",
                "source": "fmp", "_market_cap": 3e12}

    monkeypatch.setattr(epf, "_QUOTE_CHAIN", [fmp_like])
    q = epf.fetch_quote("GGG")
    assert "_market_cap" not in q
    assert q["price"] == 200.0
    cached = json.loads(epf._cache_path("GGG", "quote").read_text(encoding="utf-8"))
    assert "_market_cap" not in cached


# ---------------------------------------------------------------------------
# Adapter behaviour — each is mockable via _HTTP_GET_JSON / _HTTP_GET_TEXT
# ---------------------------------------------------------------------------
def test_stooq_adapter_parses_csv(monkeypatch):
    csv_body = (
        "Symbol,Date,Time,Open,High,Low,Close,Volume\n"
        "AAPL.US,2026-04-28,16:00:00,170.10,172.00,169.50,171.55,52500000\n"
    )
    monkeypatch.setattr(epf, "_HTTP_GET_TEXT", lambda url, **kw: csv_body)
    out = epf._adapter_stooq_quote("AAPL")
    assert out["price"] == 171.55
    assert out["volume"] == 52500000
    assert out["source"] == "stooq"
    assert out["asof"] == "2026-04-28"


def test_stooq_adapter_returns_none_on_nd_response(monkeypatch):
    csv_body = (
        "Symbol,Date,Time,Open,High,Low,Close,Volume\n"
        "ZZZZ.US,N/D,N/D,N/D,N/D,N/D,N/D,N/D\n"
    )
    monkeypatch.setattr(epf, "_HTTP_GET_TEXT", lambda url, **kw: csv_body)
    assert epf._adapter_stooq_quote("ZZZZ") is None


def test_stooq_adapter_returns_none_on_http_failure(monkeypatch):
    monkeypatch.setattr(epf, "_HTTP_GET_TEXT", lambda url, **kw: None)
    assert epf._adapter_stooq_quote("AAPL") is None


def test_finnhub_adapter_requires_key(monkeypatch):
    """No FINNHUB_API_KEY -> returns None without making any HTTP call."""
    seen = {"called": False}

    def trap(*a, **kw):
        seen["called"] = True
        return None

    monkeypatch.setattr(epf, "_HTTP_GET_JSON", trap)
    assert epf._adapter_finnhub_quote("AAPL") is None
    assert seen["called"] is False


def test_finnhub_adapter_parses_quote(monkeypatch):
    monkeypatch.setenv("FINNHUB_API_KEY", "test-key")
    monkeypatch.setattr(
        epf, "_HTTP_GET_JSON",
        lambda url, **kw: {"c": 175.30, "h": 176, "l": 174, "o": 175,
                            "pc": 174.5, "t": 1745858400},
    )
    out = epf._adapter_finnhub_quote("AAPL")
    assert out["price"] == 175.30
    assert out["source"] == "finnhub"


def test_finnhub_marketcap_converts_millions_to_dollars(monkeypatch):
    monkeypatch.setenv("FINNHUB_API_KEY", "k")
    monkeypatch.setattr(
        epf, "_HTTP_GET_JSON",
        lambda url, **kw: {"marketCapitalization": 2_750_000.0,
                            "name": "Apple", "ticker": "AAPL"},
    )
    mc = epf._adapter_finnhub_marketcap("AAPL")
    assert mc == 2_750_000.0 * 1_000_000  # $2.75T


def test_fmp_quote_includes_market_cap_piggyback(monkeypatch):
    monkeypatch.setenv("FMP_API_KEY", "k")
    monkeypatch.setattr(
        epf, "_HTTP_GET_JSON",
        lambda url, **kw: [{"price": 410.55, "volume": 1234567,
                             "marketCap": 3_080_000_000_000.0}],
    )
    out = epf._adapter_fmp_quote("MSFT")
    assert out["price"] == 410.55
    assert out["volume"] == 1234567
    assert out["_market_cap"] == 3_080_000_000_000.0


def test_polygon_marketcap_parses_results_envelope(monkeypatch):
    monkeypatch.setenv("POLYGON_API_KEY", "k")
    monkeypatch.setattr(
        epf, "_HTTP_GET_JSON",
        lambda url, **kw: {"results": {"market_cap": 1.5e12, "ticker": "AAPL"}},
    )
    assert epf._adapter_polygon_marketcap("AAPL") == 1.5e12


def test_polygon_marketcap_handles_missing_results(monkeypatch):
    monkeypatch.setenv("POLYGON_API_KEY", "k")
    monkeypatch.setattr(epf, "_HTTP_GET_JSON",
                        lambda url, **kw: {"status": "OK"})  # no "results"
    assert epf._adapter_polygon_marketcap("AAPL") is None


def test_yfinance_adapter_returns_none_when_unavailable(monkeypatch):
    """Test the yfinance ImportError branch via direct hook injection."""
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *a, **kw):
        if name == "yfinance":
            raise ImportError("yfinance not installed in this sandbox")
        return real_import(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    assert epf._adapter_yfinance_quote("AAPL") is None
    assert epf._adapter_yfinance_marketcap("AAPL") is None


# ---------------------------------------------------------------------------
# Public batch / drop-in helpers
# ---------------------------------------------------------------------------
def test_fetch_quotes_batch_returns_dict_keyed_by_ticker(monkeypatch):
    monkeypatch.setattr(
        epf, "_QUOTE_CHAIN",
        [lambda t: {"price": float(len(t)), "volume": 0, "asof": "x", "source": "stub"}],
    )
    out = epf.fetch_quotes_batch(["AAPL", "MSFT", "GOOGL"])
    assert set(out.keys()) == {"AAPL", "MSFT", "GOOGL"}
    assert out["AAPL"]["price"] == 4.0


def test_fetch_prices_default_returns_legacy_shape(monkeypatch):
    """`value_screener_runner` calls this expecting {ticker: price | None}."""
    monkeypatch.setattr(
        epf, "_QUOTE_CHAIN",
        [lambda t: {"price": 99.0, "volume": 0, "asof": "x", "source": "s"}
                    if t == "AAPL" else None],
    )
    out = epf.fetch_prices_default(["AAPL", "ZZZZ"])
    assert out == {"AAPL": 99.0, "ZZZZ": None}


def test_fetch_market_caps_default_returns_legacy_shape(monkeypatch):
    monkeypatch.setattr(
        epf, "_MARKETCAP_CHAIN",
        [lambda t: 1.0e12 if t == "AAPL" else None],
    )
    out = epf.fetch_market_caps_default(["AAPL", "ZZZZ"])
    assert out == {"AAPL": 1.0e12, "ZZZZ": None}


def test_normalize_ticker_lowers_and_strips():
    assert epf._normalize_ticker("  aapl  ") == "AAPL"
    assert epf._normalize_ticker("") == ""
    assert epf._normalize_ticker(None) == ""
