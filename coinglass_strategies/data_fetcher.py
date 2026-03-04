"""Multi-source ratio fetcher: Binance (primary) -> Coinglass -> OKX.

Fetches all 4 long/short ratio types for each symbol with failover
and per-source rate limiting.
"""
import logging
import os
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

BINANCE_FUTURES = "https://fapi.binance.com"
COINGLASS_API = "https://open-api.coinglass.com"
OKX_API = "https://www.okx.com"

# Per-source rate limit tracking
_last_call: Dict[str, float] = {}
_MIN_INTERVAL = 1.0  # seconds between calls to same source


def _rate_limit(source: str):
    """Enforce minimum interval between calls to the same source."""
    now = time.time()
    last = _last_call.get(source, 0)
    wait = _MIN_INTERVAL - (now - last)
    if wait > 0:
        time.sleep(wait)
    _last_call[source] = time.time()


def _http_get(url: str, params: dict = None, timeout: int = 10,
              headers: dict = None) -> Optional[dict]:
    """GET with single retry on failure."""
    for attempt in range(2):
        try:
            resp = requests.get(url, params=params, timeout=timeout,
                                headers=headers or {})
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            if attempt == 0:
                time.sleep(2)
            else:
                logger.warning("GET %s failed: %s", url, exc)
    return None


# -- Binance (primary) -------------------------------------------------
def _binance_ratio(endpoint: str, symbol: str,
                   period: str = "15m") -> Optional[float]:
    """Fetch a single ratio type from Binance Futures data endpoints."""
    _rate_limit("binance")
    url = f"{BINANCE_FUTURES}/futures/data/{endpoint}"
    data = _http_get(url, params={"symbol": symbol, "period": period, "limit": 1})
    if data and isinstance(data, list) and len(data) > 0:
        row = data[0]
        if "longShortRatio" in row:
            return float(row["longShortRatio"])
        elif "buySellRatio" in row:
            return float(row["buySellRatio"])
    return None


def fetch_binance(symbol: str) -> Dict[str, Optional[float]]:
    """Fetch all 4 ratio types from Binance Futures."""
    return {
        "global": _binance_ratio("globalLongShortAccountRatio", symbol),
        "top_trader_account": _binance_ratio("topLongShortAccountRatio", symbol),
        "top_trader_position": _binance_ratio("topLongShortPositionRatio", symbol),
        "taker": _binance_ratio("takerlongshortRatio", symbol),
    }


# -- Coinglass (fallback 1) --------------------------------------------
def fetch_coinglass(symbol: str) -> Dict[str, Optional[float]]:
    """Fetch from Coinglass public v2 endpoint."""
    _rate_limit("coinglass")
    base_sym = symbol.replace("USDT", "")
    url = f"{COINGLASS_API}/public/v2/long_short"
    data = _http_get(url, params={"symbol": base_sym, "timeType": 2})
    result = {"global": None, "top_trader_account": None,
              "top_trader_position": None, "taker": None}
    if not data or not isinstance(data, dict):
        return result
    items = data.get("data", [])
    if isinstance(items, list):
        for item in items:
            if item.get("symbol", "").upper() == base_sym.upper():
                result["global"] = _safe_float(item.get("longRate"))
                break
    elif isinstance(items, dict):
        result["global"] = _safe_float(items.get("longRate"))
    return result


# -- OKX (fallback 2) --------------------------------------------------
def fetch_okx(symbol: str) -> Dict[str, Optional[float]]:
    """Fetch from OKX Rubik long/short ratio endpoint."""
    _rate_limit("okx")
    okx_sym = symbol[:-4] + "-USDT" if symbol.endswith("USDT") else symbol
    url = f"{OKX_API}/api/v5/rubik/stat/contracts/long-short-account-ratio"
    data = _http_get(url, params={"ccy": okx_sym.replace("-USDT", ""), "period": "5m"})
    result = {"global": None, "top_trader_account": None,
              "top_trader_position": None, "taker": None}
    if data and data.get("data"):
        latest = data["data"][0]
        if len(latest) >= 2:
            result["global"] = _safe_float(latest[1])
    return result


def _safe_float(val) -> Optional[float]:
    try:
        return float(val) if val is not None else None
    except (ValueError, TypeError):
        return None


# -- Main entry point ---------------------------------------------------
def fetch_all_ratios(symbol: str) -> Dict[str, Optional[float]]:
    """Fetch all 4 ratio types with 3-source failover.

    Returns dict with keys: global, top_trader_account,
    top_trader_position, taker, source, fetched_at.
    """
    # Try Binance first (has all 4 ratio types)
    ratios = fetch_binance(symbol)
    if ratios.get("global") is not None:
        ratios["source"] = "binance"
        ratios["fetched_at"] = datetime.now(timezone.utc).isoformat()
        return ratios

    # Fallback to Coinglass
    ratios = fetch_coinglass(symbol)
    if ratios.get("global") is not None:
        ratios["source"] = "coinglass"
        ratios["fetched_at"] = datetime.now(timezone.utc).isoformat()
        return ratios

    # Fallback to OKX
    ratios = fetch_okx(symbol)
    if ratios.get("global") is not None:
        ratios["source"] = "okx"
        ratios["fetched_at"] = datetime.now(timezone.utc).isoformat()
        return ratios

    logger.error("All sources failed for %s", symbol)
    return {"global": None, "top_trader_account": None,
            "top_trader_position": None, "taker": None,
            "source": None, "fetched_at": None}


def fetch_funding_rate(symbol: str) -> Optional[float]:
    """Fetch current funding rate from Binance for Strategy S6."""
    _rate_limit("binance")
    url = f"{BINANCE_FUTURES}/fapi/v1/fundingRate"
    data = _http_get(url, params={"symbol": symbol, "limit": 1})
    if data and isinstance(data, list) and len(data) > 0:
        return _safe_float(data[0].get("fundingRate"))
    return None


def fetch_current_price(symbol: str) -> Optional[float]:
    """Fetch latest price from Binance for TP/SL tracking."""
    url = "https://api.binance.com/api/v3/ticker/price"
    data = _http_get(url, params={"symbol": symbol})
    if data:
        return _safe_float(data.get("price"))
    return None


def fetch_atr(symbol: str, period: int = 14) -> Optional[float]:
    """Compute ATR from recent Binance klines for position sizing."""
    url = f"{BINANCE_FUTURES}/fapi/v1/klines"
    data = _http_get(url, params={"symbol": symbol, "interval": "1h",
                                  "limit": period + 1})
    if not data or len(data) < period + 1:
        return None
    trs = []
    for i in range(1, len(data)):
        high = float(data[i][2])
        low = float(data[i][3])
        prev_close = float(data[i - 1][4])
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        trs.append(tr)
    return sum(trs) / len(trs) if trs else None
