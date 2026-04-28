"""Equity price + market-cap failover chain.

Mirrors the discipline of `alpha_engine/api_failover.py` (crypto) for
US-listed equity tickers. Built because yfinance fails to import (or
silently 401s) on GitHub Actions ubuntu-latest runners on a regular
basis, leaving `value_screener_runner.py` emitting `long=0 short=0`
on every cron — see `gh run view 25066227910 --log` for the symptom
("yfinance unavailable — market caps cannot be fetched").

This module exposes three public functions:

    fetch_quote(ticker)            -> {"price", "volume", "asof", "source"} | None
    fetch_market_cap(ticker)       -> float | None
    fetch_quotes_batch(tickers)    -> dict[ticker, quote_or_None]

Each tries a chain of free-tier sources and returns the first success.
On total failure they return None so the caller can short-circuit.
A 1-hour on-disk cache lives at `data/equity_quote_cache/{ticker}.json`
to limit per-runner request count and survive the 25-minute GHA budget.

Failover order (per the project's "API Failover Rule" — never depend
on a single endpoint):

  Quote (price + volume):
    1. Stooq anonymous quote endpoint     (no auth, no rate limit, .us suffix)
    2. Finnhub /quote                     (60 rpm, FINNHUB_API_KEY env, also 'FINNHUB')
    3. Tiingo IEX quote                   (500/day,  TIINGO_API_KEY env)
    4. Twelve Data /quote                 (800/day,  TWELVE_DATA_API_KEY env)
    5. Alpha Vantage GLOBAL_QUOTE         (25/min,   ALPHA_VANTAGE_API_KEY env)
    6. Financial Modeling Prep /quote     (250/day,  FMP_API_KEY env)
    7. yfinance .history(period="5d")     (last resort — flaky in GHA)

  Market cap (USD):
    1. Finnhub /stock/profile2            (yields marketCapitalization in $M)
    2. Financial Modeling Prep /quote     (marketCap in USD, batch-friendly)
    3. Polygon.io /v3/reference/tickers   (5/min, POLYGON_API_KEY env)
    4. SEC EDGAR companyfacts             (no auth — derived: sharesOutstanding * price)
    5. yfinance .info["marketCap"]        (last resort)

Adapters use stdlib `urllib.request` (no `requests` dependency, per the
explicit constraint) with a 5-second timeout each. Failure of one source
NEVER cascades — the chain just falls through to the next.

Tests inject `_http_get_json` via the module-level `_HTTP_GET_JSON` hook
to avoid live network in CI; see `tests/test_equity_price_failover.py`.

Wire-up: this module is the new default for `fetch_prices_via_yfinance`
and `fetch_market_caps_via_yfinance` in `alpha_engine/value_screener_runner.py`.
yfinance is intentionally retained as the *last* fallback so dev boxes
that have it installed still get the broadest coverage. Per CLAUDE.md
"Wire-Up Rule" this is wired into the production pick-generation path
(value_screener_runner.run -> tools/run_ueps_pickers.py -> ueps-pick-runner.yml).
"""
from __future__ import annotations

import csv
import io
import json
import logging
import os
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger("alpha_engine.equity_price_failover")

# ---------------------------------------------------------------------------
# Cache (1h TTL on disk)
# ---------------------------------------------------------------------------
CACHE_DIR = Path(os.environ.get(
    "EQUITY_QUOTE_CACHE_DIR",
    Path(__file__).parent.parent / "data" / "equity_quote_cache",
))
CACHE_TTL_SEC = int(os.environ.get("EQUITY_QUOTE_CACHE_TTL_SEC", 60 * 60))


def _cache_path(ticker: str, kind: str) -> Path:
    safe = ticker.upper().replace("/", "_")
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"{safe}.{kind}.json"


def _cache_read(ticker: str, kind: str) -> Optional[dict]:
    p = _cache_path(ticker, kind)
    if not p.exists():
        return None
    if time.time() - p.stat().st_mtime > CACHE_TTL_SEC:
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _cache_write(ticker: str, kind: str, payload: dict) -> None:
    p = _cache_path(ticker, kind)
    try:
        p.write_text(json.dumps(payload), encoding="utf-8")
    except Exception as exc:
        logger.debug("cache write failed for %s.%s: %s", ticker, kind, exc)


# ---------------------------------------------------------------------------
# HTTP helpers — stdlib urllib only (no requests dep per project constraint)
# ---------------------------------------------------------------------------
_HTTP_TIMEOUT = 5
_USER_AGENT = "FindTorontoEvents-EquityFailover/1.0 (zerounderscore@gmail.com)"


def _default_http_get_json(url: str, timeout: int = _HTTP_TIMEOUT,
                           headers: dict | None = None) -> Optional[dict | list]:
    """Default JSON GET. Returns parsed JSON or None on any failure."""
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": _USER_AGENT, **(headers or {})}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            return json.loads(body)
    except Exception as exc:  # noqa: BLE001 — adapters expect None on any failure
        logger.debug("http_get_json failed %s: %s", url, exc)
        return None


def _default_http_get_text(url: str, timeout: int = _HTTP_TIMEOUT,
                           headers: dict | None = None) -> Optional[str]:
    """Default text GET — used by Stooq CSV adapter."""
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": _USER_AGENT, **(headers or {})}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        logger.debug("http_get_text failed %s: %s", url, exc)
        return None


# Module-level injection hooks — tests overwrite these with mocks. We expose
# them as module attributes (rather than ctor args) so adapters stay simple
# and the mocking pattern matches the existing `alpha_engine.api_failover`
# convention. To override in a test:
#
#     import alpha_engine.equity_price_failover as epf
#     epf._HTTP_GET_JSON = lambda url, timeout=5, headers=None: my_stub(url)
#
_HTTP_GET_JSON: Callable[..., Optional[dict | list]] = _default_http_get_json
_HTTP_GET_TEXT: Callable[..., Optional[str]] = _default_http_get_text


def _today_iso() -> str:
    return date.today().isoformat()


def _normalize_ticker(ticker: str) -> str:
    return (ticker or "").strip().upper()


# ---------------------------------------------------------------------------
# Quote adapters — each returns {"price", "volume", "asof", "source"} | None
# ---------------------------------------------------------------------------
def _adapter_stooq_quote(ticker: str) -> Optional[dict]:
    """Stooq anonymous quote endpoint. Free, no key, no rate limit.

    Endpoint: https://stooq.com/q/l/?s={ticker}.us&f=sd2t2ohlcv&h&e=csv
    Returns one CSV row with the latest EOD close (delayed during the
    session). The historical bulk CSV is captcha-gated — we only use the
    snapshot endpoint here.
    """
    t = _normalize_ticker(ticker)
    if not t:
        return None
    sym = f"{t.lower()}.us"
    url = f"https://stooq.com/q/l/?s={urllib.parse.quote(sym)}&f=sd2t2ohlcv&h&e=csv"
    body = _HTTP_GET_TEXT(url)
    if not body:
        return None
    try:
        rows = list(csv.DictReader(io.StringIO(body)))
        if not rows:
            return None
        row = rows[0]
        if row.get("Date") in (None, "", "N/D") or row.get("Close") in (None, "", "N/D"):
            return None
        close = float(row["Close"])
        if close <= 0:
            return None
        vol = 0
        try:
            vol = int(float(row.get("Volume") or 0))
        except (ValueError, TypeError):
            pass
        return {
            "price": close,
            "volume": vol,
            "asof": row.get("Date") or _today_iso(),
            "source": "stooq",
        }
    except Exception as exc:  # noqa: BLE001
        logger.debug("stooq parse failed for %s: %s", t, exc)
        return None


def _adapter_finnhub_quote(ticker: str) -> Optional[dict]:
    """Finnhub /quote. 60 rpm. Key in FINNHUB_API_KEY (or 'FINNHUB' legacy)."""
    api_key = os.environ.get("FINNHUB_API_KEY") or os.environ.get("FINNHUB")
    if not api_key:
        return None
    t = _normalize_ticker(ticker)
    url = f"https://finnhub.io/api/v1/quote?symbol={urllib.parse.quote(t)}&token={api_key}"
    data = _HTTP_GET_JSON(url)
    if not isinstance(data, dict):
        return None
    # Finnhub returns {c: current, h, l, o, pc, t} — c=0 means unknown
    try:
        price = float(data.get("c") or 0)
    except (ValueError, TypeError):
        return None
    if price <= 0:
        return None
    return {
        "price": price,
        "volume": 0,  # /quote doesn't ship volume; caller can fetch it elsewhere
        "asof": datetime.fromtimestamp(int(data.get("t") or 0),
                                       tz=timezone.utc).date().isoformat()
                if data.get("t") else _today_iso(),
        "source": "finnhub",
    }


def _adapter_tiingo_quote(ticker: str) -> Optional[dict]:
    """Tiingo IEX quote. 500/day, key in TIINGO_API_KEY."""
    api_key = os.environ.get("TIINGO_API_KEY")
    if not api_key:
        return None
    t = _normalize_ticker(ticker)
    url = f"https://api.tiingo.com/iex/?tickers={urllib.parse.quote(t)}&token={api_key}"
    data = _HTTP_GET_JSON(url)
    if not isinstance(data, list) or not data:
        return None
    rec = data[0] if isinstance(data[0], dict) else {}
    try:
        price = float(rec.get("last") or rec.get("tngoLast") or 0)
    except (ValueError, TypeError):
        return None
    if price <= 0:
        return None
    vol = 0
    try:
        vol = int(rec.get("volume") or 0)
    except (ValueError, TypeError):
        pass
    return {
        "price": price,
        "volume": vol,
        "asof": (rec.get("timestamp") or _today_iso())[:10],
        "source": "tiingo",
    }


def _adapter_twelvedata_quote(ticker: str) -> Optional[dict]:
    """Twelve Data /quote. 800/day, key in TWELVE_DATA_API_KEY."""
    api_key = os.environ.get("TWELVE_DATA_API_KEY")
    if not api_key:
        return None
    t = _normalize_ticker(ticker)
    url = (f"https://api.twelvedata.com/quote?symbol={urllib.parse.quote(t)}"
           f"&apikey={api_key}")
    data = _HTTP_GET_JSON(url)
    if not isinstance(data, dict):
        return None
    if data.get("status") == "error":
        return None
    try:
        price = float(data.get("close") or 0)
    except (ValueError, TypeError):
        return None
    if price <= 0:
        return None
    vol = 0
    try:
        vol = int(float(data.get("volume") or 0))
    except (ValueError, TypeError):
        pass
    return {
        "price": price,
        "volume": vol,
        "asof": data.get("datetime", _today_iso())[:10],
        "source": "twelvedata",
    }


def _adapter_alphavantage_quote(ticker: str) -> Optional[dict]:
    """Alpha Vantage GLOBAL_QUOTE. 25/min, 500/day, ALPHA_VANTAGE_API_KEY env.

    NOTE: AV throttles tightly per IP. GHA's ephemeral IPs share the same
    pool, so concurrent jobs may collide. Treated as a high-tier fallback,
    not a primary.
    """
    api_key = os.environ.get("ALPHA_VANTAGE_API_KEY")
    if not api_key:
        return None
    t = _normalize_ticker(ticker)
    url = (f"https://www.alphavantage.co/query?function=GLOBAL_QUOTE"
           f"&symbol={urllib.parse.quote(t)}&apikey={api_key}")
    data = _HTTP_GET_JSON(url)
    if not isinstance(data, dict):
        return None
    quote = data.get("Global Quote") or data.get("globalQuote") or {}
    if not isinstance(quote, dict) or not quote:
        return None
    try:
        price = float(quote.get("05. price") or 0)
    except (ValueError, TypeError):
        return None
    if price <= 0:
        return None
    vol = 0
    try:
        vol = int(float(quote.get("06. volume") or 0))
    except (ValueError, TypeError):
        pass
    return {
        "price": price,
        "volume": vol,
        "asof": quote.get("07. latest trading day", _today_iso()),
        "source": "alphavantage",
    }


def _adapter_fmp_quote(ticker: str) -> Optional[dict]:
    """Financial Modeling Prep /quote. 250/day, FMP_API_KEY env.

    Returns price AND marketCap on a single call — that's why FMP is shared
    between the price chain (high tier) and the market_cap chain (tier 2).
    """
    api_key = os.environ.get("FMP_API_KEY")
    if not api_key:
        return None
    t = _normalize_ticker(ticker)
    url = (f"https://financialmodelingprep.com/api/v3/quote/"
           f"{urllib.parse.quote(t)}?apikey={api_key}")
    data = _HTTP_GET_JSON(url)
    if not isinstance(data, list) or not data:
        return None
    rec = data[0] if isinstance(data[0], dict) else {}
    try:
        price = float(rec.get("price") or 0)
    except (ValueError, TypeError):
        return None
    if price <= 0:
        return None
    vol = 0
    try:
        vol = int(rec.get("volume") or 0)
    except (ValueError, TypeError):
        pass
    return {
        "price": price,
        "volume": vol,
        "asof": _today_iso(),
        "source": "fmp",
        # Bonus: piggyback market_cap so caller can warm the mc cache
        "_market_cap": rec.get("marketCap"),
    }


def _adapter_yfinance_quote(ticker: str) -> Optional[dict]:
    """yfinance fallback. Last-resort because import fails in GHA regularly."""
    try:
        import yfinance as yf  # noqa: PLC0415 — lazy by design
    except ImportError:
        logger.debug("yfinance unavailable in this runtime — skipping")
        return None
    t = _normalize_ticker(ticker)
    try:
        hist = yf.Ticker(t).history(period="5d")
        if hist is None or hist.empty:
            return None
        price = float(hist["Close"].iloc[-1])
        if price <= 0:
            return None
        vol = 0
        try:
            vol = int(hist["Volume"].iloc[-1] or 0)
        except Exception:
            pass
        return {
            "price": price,
            "volume": vol,
            "asof": hist.index[-1].date().isoformat() if hasattr(hist.index[-1], "date")
                    else _today_iso(),
            "source": "yfinance",
        }
    except Exception as exc:  # noqa: BLE001
        logger.debug("yfinance fetch failed for %s: %s", t, exc)
        return None


# Quote chain in tier order. Tests can rebind by patching this list.
_QUOTE_CHAIN: list[Callable[[str], Optional[dict]]] = [
    _adapter_stooq_quote,
    _adapter_finnhub_quote,
    _adapter_tiingo_quote,
    _adapter_twelvedata_quote,
    _adapter_alphavantage_quote,
    _adapter_fmp_quote,
    _adapter_yfinance_quote,
]


# ---------------------------------------------------------------------------
# Market-cap adapters — each returns float (USD) | None
# ---------------------------------------------------------------------------
def _adapter_finnhub_marketcap(ticker: str) -> Optional[float]:
    """Finnhub /stock/profile2. marketCapitalization is in $M (millions)."""
    api_key = os.environ.get("FINNHUB_API_KEY") or os.environ.get("FINNHUB")
    if not api_key:
        return None
    t = _normalize_ticker(ticker)
    url = (f"https://finnhub.io/api/v1/stock/profile2?symbol="
           f"{urllib.parse.quote(t)}&token={api_key}")
    data = _HTTP_GET_JSON(url)
    if not isinstance(data, dict):
        return None
    raw = data.get("marketCapitalization")
    if raw is None:
        return None
    try:
        return float(raw) * 1_000_000  # convert $M → $
    except (ValueError, TypeError):
        return None


def _adapter_fmp_marketcap(ticker: str) -> Optional[float]:
    """FMP /quote already reports marketCap in USD on the same payload."""
    quote = _adapter_fmp_quote(ticker)
    if quote and quote.get("_market_cap") is not None:
        try:
            mc = float(quote["_market_cap"])
            return mc if mc > 0 else None
        except (ValueError, TypeError):
            return None
    return None


def _adapter_polygon_marketcap(ticker: str) -> Optional[float]:
    """Polygon /v3/reference/tickers/{T}. 5/min free, POLYGON_API_KEY env."""
    api_key = os.environ.get("POLYGON_API_KEY")
    if not api_key:
        return None
    t = _normalize_ticker(ticker)
    url = (f"https://api.polygon.io/v3/reference/tickers/{urllib.parse.quote(t)}"
           f"?apiKey={api_key}")
    data = _HTTP_GET_JSON(url)
    if not isinstance(data, dict):
        return None
    results = data.get("results")
    if not isinstance(results, dict):
        return None
    raw = results.get("market_cap")
    try:
        mc = float(raw or 0)
        return mc if mc > 0 else None
    except (ValueError, TypeError):
        return None


def _adapter_edgar_marketcap(ticker: str) -> Optional[float]:
    """SEC EDGAR-derived: shares_outstanding * latest price.

    No auth, no rate limit — but EDGAR shares figures are
    the most-recent-filed quarterly (10-Q/10-K), so they lag 30-90 days
    versus live float. That's still acceptable for the value-screener's
    $300M floor (which never lives near the boundary for S&P 100 names).

    Re-uses `alpha_engine.fundamentals_fetcher.FundamentalsFetcher` so we
    don't duplicate the polite-UA + CIK-mapping logic. Imported lazily
    so test sandboxes that don't ship EDGAR fixtures still pass.
    """
    try:
        from alpha_engine.fundamentals_fetcher import FundamentalsFetcher  # noqa: PLC0415
    except Exception as exc:  # noqa: BLE001
        logger.debug("EDGAR adapter unavailable: %s", exc)
        return None
    try:
        rec = FundamentalsFetcher().fetch(ticker)
    except Exception as exc:  # noqa: BLE001
        logger.debug("EDGAR fetch failed for %s: %s", ticker, exc)
        return None
    shares = (rec.balance_sheet or {}).get("shares_outstanding")
    if not shares or float(shares) <= 0:
        return None
    quote = fetch_quote(ticker)
    if not quote:
        return None
    try:
        return float(shares) * float(quote["price"])
    except (ValueError, TypeError, KeyError):
        return None


def _adapter_yfinance_marketcap(ticker: str) -> Optional[float]:
    """yfinance .info["marketCap"] — last-resort, flaky."""
    try:
        import yfinance as yf  # noqa: PLC0415
    except ImportError:
        return None
    try:
        info = yf.Ticker(_normalize_ticker(ticker)).info or {}
        mc = info.get("marketCap")
        return float(mc) if mc and float(mc) > 0 else None
    except Exception as exc:  # noqa: BLE001
        logger.debug("yfinance marketcap fetch failed for %s: %s", ticker, exc)
        return None


_MARKETCAP_CHAIN: list[Callable[[str], Optional[float]]] = [
    _adapter_finnhub_marketcap,
    _adapter_fmp_marketcap,
    _adapter_polygon_marketcap,
    _adapter_edgar_marketcap,
    _adapter_yfinance_marketcap,
]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def fetch_quote(ticker: str, *, use_cache: bool = True) -> Optional[dict]:
    """Return latest quote dict for `ticker`, or None on total chain failure.

    Output schema:
        {"price": float, "volume": int, "asof": "YYYY-MM-DD",
         "source": "<adapter-name>"}
    """
    t = _normalize_ticker(ticker)
    if not t:
        return None
    if use_cache:
        cached = _cache_read(t, "quote")
        if cached:
            return cached
    for adapter in _QUOTE_CHAIN:
        try:
            result = adapter(t)
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s quote adapter raised for %s: %s",
                           adapter.__name__, t, exc)
            continue
        if result and result.get("price"):
            # Strip private fields before persisting — _market_cap is consumed
            # by the caller via fetch_market_cap, but it shouldn't leak into
            # the cached quote payload.
            persisted = {k: v for k, v in result.items() if not k.startswith("_")}
            if use_cache:
                _cache_write(t, "quote", persisted)
            logger.info("fetch_quote(%s) <- %s @ %s", t,
                        result["source"], result["price"])
            return persisted
    logger.warning("fetch_quote(%s): ALL %d sources failed", t, len(_QUOTE_CHAIN))
    return None


def fetch_market_cap(ticker: str, *, use_cache: bool = True) -> Optional[float]:
    """Return market cap (USD) for `ticker`, or None on total chain failure."""
    t = _normalize_ticker(ticker)
    if not t:
        return None
    if use_cache:
        cached = _cache_read(t, "marketcap")
        if cached and cached.get("market_cap"):
            return float(cached["market_cap"])
    for adapter in _MARKETCAP_CHAIN:
        try:
            mc = adapter(t)
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s marketcap adapter raised for %s: %s",
                           adapter.__name__, t, exc)
            continue
        if mc and mc > 0:
            if use_cache:
                _cache_write(t, "marketcap",
                             {"market_cap": mc, "source": adapter.__name__})
            logger.info("fetch_market_cap(%s) <- $%.0f via %s",
                        t, mc, adapter.__name__)
            return float(mc)
    logger.warning("fetch_market_cap(%s): ALL %d sources failed",
                   t, len(_MARKETCAP_CHAIN))
    return None


def fetch_quotes_batch(tickers: list[str], *, use_cache: bool = True) -> dict[str, Optional[dict]]:
    """Fetch quotes for a list of tickers. Sequential; cache absorbs duplicates.

    Future: when FMP_API_KEY is set, swap to the FMP batch endpoint
    (https://financialmodelingprep.com/api/v3/quote/AAPL,MSFT,...) to cut
    250/day budget consumption. Out of scope for this PR — the dashboard's
    50-ticker baseline universe stays well under all per-source caps.
    """
    return {t: fetch_quote(t, use_cache=use_cache) for t in tickers or []}


def fetch_market_caps_batch(tickers: list[str], *,
                            use_cache: bool = True) -> dict[str, Optional[float]]:
    """Bulk market-cap fetch. Sequential; cache absorbs duplicates."""
    return {t: fetch_market_cap(t, use_cache=use_cache) for t in tickers or []}


# ---------------------------------------------------------------------------
# Adapters registered for `value_screener_runner` injection
# ---------------------------------------------------------------------------
def fetch_prices_default(tickers: list[str]) -> dict[str, Optional[float]]:
    """Drop-in replacement for `value_screener_runner.fetch_prices_via_yfinance`.

    Returns {ticker: price | None}. Caller loops over results — exactly the
    same shape as the legacy yfinance helper.
    """
    out: dict[str, Optional[float]] = {}
    for t in tickers or []:
        q = fetch_quote(t)
        out[t] = q["price"] if q and q.get("price") else None
    return out


def fetch_market_caps_default(tickers: list[str]) -> dict[str, Optional[float]]:
    """Drop-in replacement for `value_screener_runner.fetch_market_caps_via_yfinance`."""
    return fetch_market_caps_batch(tickers)


# ---------------------------------------------------------------------------
# CLI smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    syms = sys.argv[1:] or ["AAPL", "MSFT", "GOOGL"]
    print(f"Quote chain has {len(_QUOTE_CHAIN)} adapters; "
          f"market-cap chain has {len(_MARKETCAP_CHAIN)} adapters.")
    for s in syms:
        q = fetch_quote(s)
        mc = fetch_market_cap(s)
        print(f"  {s}: quote={q} mc={mc}")
