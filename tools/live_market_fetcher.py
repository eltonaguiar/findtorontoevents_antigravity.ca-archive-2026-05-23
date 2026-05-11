"""Live market regime fetcher for /audit edge filters.

Fetches VIX, DXY, BTC, ETH, SPY, QQQ, GLD, TLT, oil from yfinance.
Caches to JSON. Used by edge filters in audit_trail/quality_gates.py
and dashboard generator.

Per reports/financial_datasets_edge_recommendations_2026-05-10T07Z.md.
"""
from __future__ import annotations
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

CACHE_PATH = Path(__file__).resolve().parent.parent / "audit_dashboard" / "data" / "live_market_regime.json"
CACHE_TTL_SEC = 3600  # 1h cache

TICKERS = {
    # asset_class -> (symbol, label, benchmark_for)
    "BTC": ("BTC-USD", "Bitcoin", "CRYPTO_BENCHMARK"),
    "ETH": ("ETH-USD", "Ethereum", "CRYPTO_ALT"),
    "VIX": ("^VIX", "VIX volatility index", "VOL_REGIME"),
    "DXY": ("DX-Y.NYB", "USD index", "FX_REGIME"),
    "GOLD": ("GC=F", "Gold futures", "COMMODITY_BENCHMARK"),
    "OIL": ("CL=F", "Crude oil futures", "COMMODITY_RISK"),
    "TLT": ("TLT", "20+y Treasury ETF", "BOND_BENCHMARK"),
    "SPY": ("SPY", "S&P 500 ETF", "EQUITY_BENCHMARK"),
    "QQQ": ("QQQ", "Nasdaq 100 ETF", "EQUITY_TECH"),
}


def is_cache_fresh() -> bool:
    if not CACHE_PATH.exists():
        return False
    age = time.time() - CACHE_PATH.stat().st_mtime
    return age < CACHE_TTL_SEC


def fetch_live() -> dict:
    """Pull fresh data via yfinance. Returns dict keyed by asset code."""
    import yfinance as yf
    out = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": "yfinance",
        "tickers": {},
    }
    for code, (sym, label, role) in TICKERS.items():
        try:
            t = yf.Ticker(sym)
            hist = t.history(period="60d", auto_adjust=True)
            if hist.empty:
                out["tickers"][code] = {"symbol": sym, "label": label, "role": role, "error": "no_data"}
                continue
            close = hist["Close"]
            last = float(close.iloc[-1])
            d7 = float(close.iloc[-7]) if len(close) >= 7 else float(close.iloc[0])
            d30 = float(close.iloc[-30]) if len(close) >= 30 else float(close.iloc[0])
            d60 = float(close.iloc[0])
            chg7 = (last - d7) / d7 * 100 if d7 else None
            chg30 = (last - d30) / d30 * 100 if d30 else None
            chg60 = (last - d60) / d60 * 100 if d60 else None
            ann_vol = float(close.pct_change().std() * (252 ** 0.5) * 100) if len(close) > 2 else None
            out["tickers"][code] = {
                "symbol": sym,
                "label": label,
                "role": role,
                "last_close": round(last, 4),
                "pct_chg_7d": round(chg7, 2) if chg7 is not None else None,
                "pct_chg_30d": round(chg30, 2) if chg30 is not None else None,
                "pct_chg_60d": round(chg60, 2) if chg60 is not None else None,
                "annualized_vol_pct": round(ann_vol, 2) if ann_vol else None,
            }
        except Exception as e:
            out["tickers"][code] = {"symbol": sym, "label": label, "role": role, "error": f"{type(e).__name__}: {e}"}
    out["regime"] = classify_regime(out["tickers"])
    return out


def classify_regime(tickers: dict) -> dict:
    """Compute derived regime tags from live data."""
    r = {}
    vix = tickers.get("VIX", {}).get("last_close")
    if vix is not None:
        if vix < 15: r["vix_regime"] = "COMPLACENCY"
        elif vix < 20: r["vix_regime"] = "NORMAL"
        elif vix < 30: r["vix_regime"] = "ELEVATED"
        else: r["vix_regime"] = "PANIC"
    btc = tickers.get("BTC", {}).get("pct_chg_30d")
    eth = tickers.get("ETH", {}).get("pct_chg_30d")
    if btc is not None and eth is not None:
        btc_d_proxy = btc - eth  # positive = BTC dominance up
        if btc_d_proxy > 5: r["btc_dominance_30d"] = "RISING_STRONG"
        elif btc_d_proxy > 0: r["btc_dominance_30d"] = "RISING_MILD"
        else: r["btc_dominance_30d"] = "FALLING_OR_FLAT"
    dxy = tickers.get("DXY", {}).get("pct_chg_30d")
    if dxy is not None:
        if dxy < -1.5: r["dxy_trend_30d"] = "USD_WEAK"
        elif dxy > 1.5: r["dxy_trend_30d"] = "USD_STRONG"
        else: r["dxy_trend_30d"] = "USD_FLAT"
    spy = tickers.get("SPY", {}).get("pct_chg_30d")
    if spy is not None:
        if spy > 5: r["equity_regime_30d"] = "RIPPING"
        elif spy > 0: r["equity_regime_30d"] = "GAINING"
        elif spy > -5: r["equity_regime_30d"] = "FLAT"
        else: r["equity_regime_30d"] = "FALLING"
    return r


def get_regime(force_refresh: bool = False) -> dict:
    """Public API. Returns cached if fresh, refreshes otherwise."""
    if not force_refresh and is_cache_fresh():
        try:
            with open(CACHE_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    data = fetch_live()
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    return data


def benchmark_return(asset_class: str, days: int = 30) -> float | None:
    """Return benchmark % change for asset_class over `days`. Used by tier-promotion."""
    benchmark_map = {
        "CRYPTO": "BTC",
        "EQUITY": "SPY",
        "ETF": "SPY",
        "COMMODITY": "GOLD",
        "BOND": "TLT",
    }
    code = benchmark_map.get(asset_class.upper())
    if not code:
        return None
    data = get_regime()
    t = data.get("tickers", {}).get(code, {})
    field = f"pct_chg_{days}d"
    return t.get(field)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--force-refresh", action="store_true")
    ap.add_argument("--regime-only", action="store_true")
    args = ap.parse_args()
    data = get_regime(force_refresh=args.force_refresh)
    if args.regime_only:
        print(json.dumps(data["regime"], indent=2))
    else:
        print(json.dumps(data, indent=2, default=str))
