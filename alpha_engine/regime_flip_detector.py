#!/usr/bin/env python3
"""
Regime Flip Detector
====================
Detects when the BTC market regime changes significantly (e.g., BEARISH -> BULLISH)
and triggers dashboard regeneration.

Regime classification (based on BTC 24h change):
  BULLISH  -> BTC 24h change > +2%
  BEARISH  -> BTC 24h change < -2%
  CHOPPY   -> between -2% and +2%

Uses Binance API with 3+ failover chain (API Failover Rule).
"""

from __future__ import annotations

import json
import os
import ssl
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# -- Windows UTF-8 fix --
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DATA_DIR = Path(__file__).resolve().parent / "data"
REGIME_REPORT_PATH = DATA_DIR / "regime_report.json"
FLIP_ALERT_PATH = DATA_DIR / "regime_flip_alert.json"

# Regime thresholds (BTC 24h % change)
BULLISH_THRESHOLD = 2.0
BEARISH_THRESHOLD = -2.0

# 3+ API failover chain (NEVER use single Binance API)
BINANCE_MIRRORS = [
    "https://api.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api3.binance.com",
]
COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd&include_24hr_change=true"
KUCOIN_URL = "https://api.kucoin.com/api/v1/market/stats?symbol=BTC-USDT"
CRYPTOCOMPARE_URL = "https://min-api.cryptocompare.com/data/pricemultifull?fsyms=BTC&tsyms=USD"

# SSL context (for CI environments)
_ssl_ctx = ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode = ssl.CERT_NONE


# ---------------------------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------------------------

def _http_get_json(url: str, timeout: int = 15) -> dict | list | None:
    """GET JSON from a URL, return parsed data or None on failure."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, context=_ssl_ctx, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[regime_flip] API call failed for {url[:60]}...: {e}")
        return None


# ---------------------------------------------------------------------------
# BTC 24h change fetcher with 3+ failover
# ---------------------------------------------------------------------------

def fetch_btc_24h_change() -> float | None:
    """
    Fetch BTC 24h percentage change with Binance mirror failover + CoinGecko
    + KuCoin + CryptoCompare fallback chain.

    Returns float (percentage) or None if all sources fail.
    """

    # --- Attempt 1: Binance mirrors (ticker/24hr endpoint) ---
    for mirror in BINANCE_MIRRORS:
        url = f"{mirror}/api/v3/ticker/24hr?symbol=BTCUSDT"
        data = _http_get_json(url)
        if data and isinstance(data, dict) and "priceChangePercent" in data:
            pct = float(data["priceChangePercent"])
            print(f"[regime_flip] BTC 24h change: {pct:+.2f}% (from {mirror})")
            return pct

    # --- Attempt 2: CoinGecko ---
    data = _http_get_json(COINGECKO_URL)
    if data and isinstance(data, dict) and "bitcoin" in data:
        btc = data["bitcoin"]
        pct = btc.get("usd_24h_change")
        if pct is not None:
            pct = float(pct)
            print(f"[regime_flip] BTC 24h change: {pct:+.2f}% (from CoinGecko)")
            return pct

    # --- Attempt 3: KuCoin ---
    data = _http_get_json(KUCOIN_URL)
    if data and isinstance(data, dict) and data.get("data"):
        stats = data["data"]
        change_rate = stats.get("changeRate")
        if change_rate is not None:
            pct = float(change_rate) * 100  # KuCoin returns decimal (0.02 = 2%)
            print(f"[regime_flip] BTC 24h change: {pct:+.2f}% (from KuCoin)")
            return pct

    # --- Attempt 4: CryptoCompare ---
    data = _http_get_json(CRYPTOCOMPARE_URL)
    if data and isinstance(data, dict):
        raw = data.get("RAW", {}).get("BTC", {}).get("USD", {})
        pct = raw.get("CHANGEPCT24HOUR")
        if pct is not None:
            pct = float(pct)
            print(f"[regime_flip] BTC 24h change: {pct:+.2f}% (from CryptoCompare)")
            return pct

    print("[regime_flip] ERROR: All API sources failed for BTC 24h change")
    return None


# ---------------------------------------------------------------------------
# Regime classification
# ---------------------------------------------------------------------------

def classify_regime(btc_change_pct: float) -> str:
    """Classify market regime based on BTC 24h percentage change."""
    if btc_change_pct > BULLISH_THRESHOLD:
        return "BULLISH"
    elif btc_change_pct < BEARISH_THRESHOLD:
        return "BEARISH"
    else:
        return "CHOPPY"


def load_last_regime() -> str | None:
    """Load the last known regime from regime_report.json."""
    try:
        if REGIME_REPORT_PATH.exists():
            with open(REGIME_REPORT_PATH, "r", encoding="utf-8") as f:
                report = json.load(f)
            return report.get("regime")
    except Exception as e:
        print(f"[regime_flip] Could not load last regime: {e}")
    return None


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------

def check_flip() -> bool:
    """
    Check if a regime flip has occurred.

    Returns True if regime changed (e.g., BEARISH -> BULLISH), False otherwise.
    Side effects:
      - Updates regime_report.json with new regime
      - Writes regime_flip_alert.json on flip
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    btc_change = fetch_btc_24h_change()
    if btc_change is None:
        print("[regime_flip] Cannot determine regime - API failure. No flip assumed.")
        return False

    current_regime = classify_regime(btc_change)
    last_regime = load_last_regime()

    print(f"[regime_flip] Current regime: {current_regime} | Last known: {last_regime or 'NONE'}")

    # Determine if a flip occurred
    flipped = False
    if last_regime is not None and last_regime != current_regime:
        flipped = True
        print(f"[regime_flip] *** WARNING: REGIME FLIP DETECTED ***")
        print(f"[regime_flip] {last_regime} -> {current_regime} (BTC 24h: {btc_change:+.2f}%)")

        # Write flip alert
        alert = {
            "old_regime": last_regime,
            "new_regime": current_regime,
            "btc_24h_change_pct": round(btc_change, 2),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action_needed": f"Dashboard regeneration triggered: regime changed from {last_regime} to {current_regime}",
        }
        try:
            with open(FLIP_ALERT_PATH, "w", encoding="utf-8") as f:
                json.dump(alert, f, indent=2)
            print(f"[regime_flip] Alert written to {FLIP_ALERT_PATH}")
        except Exception as e:
            print(f"[regime_flip] Failed to write alert: {e}")

    elif last_regime is None:
        print(f"[regime_flip] First run - initializing regime to {current_regime}")
    else:
        print(f"[regime_flip] No regime change. Staying {current_regime}.")

    # Always update regime_report.json with current regime info
    try:
        # Preserve existing report data, just update the regime field
        existing = {}
        if REGIME_REPORT_PATH.exists():
            try:
                with open(REGIME_REPORT_PATH, "r", encoding="utf-8") as f:
                    existing = json.load(f)
            except Exception:
                existing = {}

        existing["regime"] = current_regime
        existing["btc_24h_change_pct"] = round(btc_change, 2)
        existing["regime_flip_detected"] = flipped
        existing["regime_last_checked"] = datetime.now(timezone.utc).isoformat()

        with open(REGIME_REPORT_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2)
    except Exception as e:
        print(f"[regime_flip] Failed to update regime report: {e}")

    return flipped


# ---------------------------------------------------------------------------
# Standalone entry point
# ---------------------------------------------------------------------------

def run():
    """Run regime flip detection standalone."""
    print("=" * 60)
    print("  Regime Flip Detector")
    print("=" * 60)

    flipped = check_flip()

    if flipped:
        print("\nResult: REGIME FLIP DETECTED - dashboard regeneration recommended")
    else:
        print("\nResult: No regime flip - no action needed")

    return flipped


if __name__ == "__main__":
    run()
