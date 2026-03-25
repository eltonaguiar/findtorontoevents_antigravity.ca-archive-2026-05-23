#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Outcome Resolver — Validate Unresolved Closed Picks
=====================================================
Scans closed_picks.json and dashboard_payload.json for picks that were
tracked but never price-checked (pnl_pct == 0 or None with valid entry_price).

For each unresolved pick:
  1. If exit_price exists and differs from entry_price, compute PnL from that.
  2. Otherwise fetch current price via api_failover (Binance mirrors -> Bybit ->
     CoinGecko -> KuCoin) or yfinance for forex/equity/commodity.
  3. Determine outcome: WON (>0.01%), LOST (<-0.01%), FLAT.
  4. Save resolved picks back to closed_picks.json.

Exports:
    resolve_outcomes(closed_picks) -> list[dict]   # resolved subset
    run_outcome_resolver() -> dict                  # full report

Usage:
    python alpha_engine/outcome_resolver.py           # standalone
    python alpha_engine/outcome_resolver.py --dry-run # preview only
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Windows UTF-8 fix
if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ENGINE_DIR = Path(__file__).resolve().parent
DATA_DIR = ENGINE_DIR / "data"
CLOSED_PICKS_FILE = DATA_DIR / "closed_picks.json"
DASHBOARD_PAYLOAD_FILE = ENGINE_DIR.parent / "audit_trail" / "data" / "dashboard_payload.json"
RESOLVER_LOG_FILE = DATA_DIR / "outcome_resolver_log.json"

# ---------------------------------------------------------------------------
# Import api_failover for crypto price fetching
# ---------------------------------------------------------------------------
sys.path.insert(0, str(ENGINE_DIR))
try:
    from api_failover import fetch_price as _failover_fetch_price
    _HAS_FAILOVER = True
except ImportError:
    _HAS_FAILOVER = False
    _failover_fetch_price = None

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("outcome_resolver")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
PNL_WIN_THRESHOLD = 0.0001   # 0.01% — above this = WON
PNL_LOSS_THRESHOLD = -0.0001 # -0.01% — below this = LOST
HTTP_TIMEOUT = 10

# ---------------------------------------------------------------------------
# Yahoo Finance symbols (forex, equity, commodity, bond)
# ---------------------------------------------------------------------------
_YAHOO_SUFFIXES = {"=X", "=F"}
_EQUITY_SYMBOLS = {
    "SPY", "QQQ", "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "TSLA",
    "META", "NVDA", "AMD", "NFLX", "DIS", "BA", "JPM", "GS", "V", "MA",
    "PYPL", "SQ", "COIN", "MSTR", "RIOT", "MARA", "HUT", "BITF",
    "IWM", "DIA", "VTI", "VOO", "ARKK", "XLF", "XLE", "XLK", "GLD",
    "SLV", "USO", "TLT", "VIX", "UVXY", "SQQQ", "TQQQ", "EFA", "EEM",
    "PG", "JNK", "HYG", "LQD", "BND", "AGG",
}

# Categories that are NOT crypto
_NON_CRYPTO_CATEGORIES = {"forex", "equity", "commodity", "bond", "stock", "index"}


def _is_non_crypto(pick: dict) -> bool:
    """Determine if pick is forex/equity/commodity (not crypto)."""
    cat = str(pick.get("category", pick.get("asset_class", ""))).lower()
    if cat in _NON_CRYPTO_CATEGORIES:
        return True
    sym = str(pick.get("symbol", ""))
    # Yahoo Finance symbols: EURUSD=X, GC=F, ZN=F, etc.
    if any(sym.endswith(s) for s in _YAHOO_SUFFIXES):
        return True
    # Known equity tickers
    base = sym.replace("-USD", "").replace("USDT", "").replace("=X", "").replace("=F", "")
    if base in _EQUITY_SYMBOLS:
        return True
    return False


# ---------------------------------------------------------------------------
# Price fetching: crypto via api_failover, non-crypto via yfinance
# ---------------------------------------------------------------------------
def _fetch_crypto_price(symbol: str) -> Optional[float]:
    """Fetch crypto price via api_failover module."""
    if not _HAS_FAILOVER:
        return _fetch_crypto_price_fallback(symbol)
    try:
        price = _failover_fetch_price(symbol)
        if price and price > 0:
            return float(price)
    except Exception as e:
        log.debug("api_failover failed for %s: %s", symbol, e)
    return _fetch_crypto_price_fallback(symbol)


def _fetch_crypto_price_fallback(symbol: str) -> Optional[float]:
    """Direct Binance mirror fetch as last resort."""
    sym = symbol.upper().replace("-", "").replace("/", "")
    if sym.endswith("USD") and not sym.endswith("USDT"):
        sym += "T"

    mirrors = [
        "https://data-api.binance.vision",
        "https://api.binance.us",
        "https://api1.binance.com",
        "https://api2.binance.com",
        "https://api3.binance.com",
    ]
    for base in mirrors:
        try:
            url = f"{base}/api/v3/ticker/price?symbol={sym}"
            req = urllib.request.Request(url, headers={"User-Agent": "OutcomeResolver/1.0"})
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                data = json.loads(resp.read())
                if data and "price" in data:
                    return float(data["price"])
        except Exception:
            continue
    return None


def _fetch_yfinance_price(symbol: str) -> Optional[float]:
    """Fetch forex/equity/commodity price via yfinance (if available)."""
    try:
        import yfinance as yf
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="1d")
        if hist is not None and not hist.empty:
            return float(hist["Close"].iloc[-1])
    except Exception as e:
        log.debug("yfinance failed for %s: %s", symbol, e)

    # Fallback: try stock_forex_prices.json cache
    try:
        prices_file = DATA_DIR / "stock_forex_prices.json"
        if prices_file.exists():
            with open(prices_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            prices = data.get("prices", {})
            # Try exact match then normalized
            for key in [symbol, symbol.replace("=X", "").replace("=F", "")]:
                if key in prices:
                    return float(prices[key])
    except Exception:
        pass
    return None


def fetch_price_for_pick(pick: dict) -> Optional[float]:
    """Fetch current price for a pick, routing to correct source."""
    symbol = pick.get("symbol", "")
    if not symbol:
        return None

    if _is_non_crypto(pick):
        return _fetch_yfinance_price(symbol)
    else:
        return _fetch_crypto_price(symbol)


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------
def _safe_float(val) -> float:
    """Convert to float safely, returning 0.0 on failure."""
    if val is None:
        return 0.0
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return 0.0
        return f
    except (ValueError, TypeError):
        return 0.0


def is_unresolved(pick: dict) -> bool:
    """Check if a closed pick needs outcome resolution."""
    status = str(pick.get("status", "")).upper()
    pnl = pick.get("pnl_pct")
    entry = _safe_float(pick.get("entry_price"))

    # Must have an entry price
    if not entry or entry <= 0:
        return False

    # Must have pnl_pct == 0 or None
    pnl_val = _safe_float(pnl)
    if pnl_val != 0.0:
        return False

    # If pnl is explicitly None, it's unresolved
    if pnl is None:
        return True

    # pnl_pct == 0 but has exit_price equal to entry (copy artifact)
    exit_p = _safe_float(pick.get("exit_price"))
    if exit_p > 0 and abs(exit_p - entry) / entry < 0.00001:
        # exit == entry, was never properly resolved
        return True

    # Status says WON/LOST but pnl is 0 — needs resolution
    if status in ("WON", "LOST", "CLOSED", "EXPIRED"):
        return True

    return False


def compute_pnl(entry: float, exit_price: float, direction: str) -> float:
    """Compute PnL percentage.

    Returns fractional PnL: 0.05 = 5%, -0.03 = -3%.
    """
    if not entry or entry <= 0:
        return 0.0
    if direction.upper() in ("SHORT", "SELL"):
        return (entry - exit_price) / entry
    else:
        return (exit_price - entry) / entry


def classify_outcome(pnl_pct: float) -> str:
    """Classify PnL into WON/LOST/FLAT."""
    if pnl_pct > PNL_WIN_THRESHOLD:
        return "WON"
    elif pnl_pct < PNL_LOSS_THRESHOLD:
        return "LOST"
    return "FLAT"


def _infer_direction(pick: dict) -> str:
    """Infer direction from pick data."""
    direction = str(pick.get("direction", pick.get("signal_type",
                    pick.get("signal", pick.get("action", ""))))).upper()
    if "BUY" in direction or "LONG" in direction:
        return "LONG"
    if "SELL" in direction or "SHORT" in direction:
        return "SHORT"
    # Infer from TP vs entry
    entry = _safe_float(pick.get("entry_price"))
    tp = _safe_float(pick.get("take_profit", pick.get("targetPrice",
                     pick.get("tp", 0))))
    if entry > 0 and tp > 0:
        return "LONG" if tp > entry else "SHORT"
    return "LONG"  # default


def resolve_single_pick(pick: dict, live_price: Optional[float] = None) -> dict:
    """Resolve a single unresolved pick. Returns updated pick dict.

    If live_price is provided, uses that. Otherwise uses pick's exit_price
    if it meaningfully differs from entry_price.
    """
    entry = _safe_float(pick.get("entry_price"))
    exit_p = _safe_float(pick.get("exit_price"))
    direction = _infer_direction(pick)
    tp = _safe_float(pick.get("take_profit", pick.get("targetPrice", 0)))
    sl = _safe_float(pick.get("stop_loss", pick.get("stopPrice", 0)))

    # Determine the best exit price to use
    effective_exit = None
    exit_reason = pick.get("exit_reason", "")

    # If exit_price meaningfully differs from entry, use it
    if exit_p > 0 and entry > 0 and abs(exit_p - entry) / entry > 0.00001:
        effective_exit = exit_p
        if not exit_reason:
            exit_reason = "EXIT_PRICE_RESOLVED"
    elif live_price and live_price > 0:
        # Use live price — pick is already closed so this is a retroactive resolution
        effective_exit = live_price
        # Check if TP or SL was hit based on price movement
        if direction == "LONG":
            if tp > 0 and live_price >= tp:
                exit_reason = "TP_HIT_RESOLVED"
                effective_exit = tp  # Use TP as exit for accuracy
            elif sl > 0 and live_price <= sl:
                exit_reason = "SL_HIT_RESOLVED"
                effective_exit = sl
            else:
                exit_reason = "PRICE_RESOLVED"
        else:  # SHORT
            if tp > 0 and live_price <= tp:
                exit_reason = "TP_HIT_RESOLVED"
                effective_exit = tp
            elif sl > 0 and live_price >= sl:
                exit_reason = "SL_HIT_RESOLVED"
                effective_exit = sl
            else:
                exit_reason = "PRICE_RESOLVED"

    if effective_exit is None or effective_exit <= 0:
        # Can't resolve — no usable exit price
        return pick

    pnl_pct = compute_pnl(entry, effective_exit, direction)
    outcome = classify_outcome(pnl_pct)

    # Update pick
    pick["exit_price"] = effective_exit
    pick["pnl_pct"] = round(pnl_pct, 6)
    pick["status"] = outcome
    pick["exit_reason"] = exit_reason
    pick["direction"] = direction
    pick["resolved_at"] = datetime.now(timezone.utc).isoformat()
    pick["resolved_by"] = "outcome_resolver"

    # Compute dollar PnL if allocation exists
    allocation = _safe_float(pick.get("allocation", 2000.0))
    if allocation > 0:
        pick["pnl_dollar"] = round(pnl_pct * allocation, 2)

    return pick


def resolve_outcomes(closed_picks: list[dict], fetch_prices: bool = True,
                     dry_run: bool = False) -> list[dict]:
    """Resolve all unresolved picks in the list.

    Args:
        closed_picks: List of closed pick dicts (modified in-place).
        fetch_prices: Whether to fetch live prices for picks without exit_price.
        dry_run: If True, don't modify picks, just report.

    Returns:
        List of picks that were resolved (subset of closed_picks).
    """
    unresolved = [p for p in closed_picks if is_unresolved(p)]
    if not unresolved:
        log.info("No unresolved picks found.")
        return []

    log.info("Found %d unresolved picks out of %d total closed.", len(unresolved), len(closed_picks))

    # Group by symbol to batch price fetches
    by_symbol: dict[str, list[dict]] = defaultdict(list)
    for pick in unresolved:
        sym = pick.get("symbol", "UNKNOWN")
        by_symbol[sym].append(pick)

    log.info("Fetching prices for %d unique symbols...", len(by_symbol))

    # Fetch prices
    price_cache: dict[str, Optional[float]] = {}
    if fetch_prices:
        for sym, picks_for_sym in by_symbol.items():
            if sym in price_cache:
                continue
            # Use the first pick to determine asset class
            price = fetch_price_for_pick(picks_for_sym[0])
            price_cache[sym] = price
            if price:
                log.debug("  %s = %.6f", sym, price)
            else:
                log.debug("  %s = NO PRICE", sym)
            # Rate limit: be gentle with APIs
            time.sleep(0.1)

    # Resolve each pick
    resolved = []
    for pick in unresolved:
        sym = pick.get("symbol", "UNKNOWN")
        live_price = price_cache.get(sym)

        if dry_run:
            # Preview only
            entry = _safe_float(pick.get("entry_price"))
            exit_p = _safe_float(pick.get("exit_price"))
            direction = _infer_direction(pick)
            preview_exit = live_price or exit_p
            if preview_exit and entry and abs(preview_exit - entry) / entry > 0.00001:
                pnl = compute_pnl(entry, preview_exit, direction)
                outcome = classify_outcome(pnl)
                resolved.append({
                    "symbol": sym,
                    "strategy": pick.get("strategy", "?"),
                    "entry": entry,
                    "exit": preview_exit,
                    "pnl_pct": round(pnl, 6),
                    "outcome": outcome,
                    "source_system": pick.get("source_system", "?"),
                })
            continue

        original_status = pick.get("status", "")
        original_pnl = pick.get("pnl_pct", 0)
        updated = resolve_single_pick(pick, live_price)

        # Check if pick was actually resolved
        new_pnl = _safe_float(updated.get("pnl_pct"))
        if new_pnl != 0.0 or updated.get("resolved_by") == "outcome_resolver":
            resolved.append(updated)

    return resolved


# ---------------------------------------------------------------------------
# Full run
# ---------------------------------------------------------------------------
def run_outcome_resolver(dry_run: bool = False) -> dict:
    """Full outcome resolution cycle.

    1. Load closed picks from closed_picks.json
    2. Merge any from dashboard_payload.json (recent_closed)
    3. Resolve unresolved picks
    4. Save back to closed_picks.json
    5. Return report

    Returns dict with keys: total_closed, unresolved_found, resolved_count,
    win_rate, per_system_breakdown.
    """
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_closed": 0,
        "unresolved_found": 0,
        "resolved_count": 0,
        "won": 0,
        "lost": 0,
        "flat": 0,
        "win_rate": 0.0,
        "per_system": {},
        "no_price_available": 0,
    }

    # 1. Load closed picks
    closed_picks = []
    if CLOSED_PICKS_FILE.exists():
        try:
            with open(CLOSED_PICKS_FILE, "r", encoding="utf-8") as f:
                closed_picks = json.load(f)
            log.info("Loaded %d picks from closed_picks.json", len(closed_picks))
        except Exception as e:
            log.error("Failed to load closed_picks.json: %s", e)
            return report

    # 2. Merge dashboard payload recent_closed (avoid duplicates)
    if DASHBOARD_PAYLOAD_FILE.exists():
        try:
            with open(DASHBOARD_PAYLOAD_FILE, "r", encoding="utf-8") as f:
                payload = json.load(f)
            recent_closed = payload.get("recent_closed", [])
            if recent_closed:
                existing_ids = {p.get("id", "") for p in closed_picks if p.get("id")}
                merged = 0
                for pick in recent_closed:
                    pid = pick.get("id", "")
                    if pid and pid not in existing_ids:
                        closed_picks.append(pick)
                        existing_ids.add(pid)
                        merged += 1
                if merged:
                    log.info("Merged %d picks from dashboard_payload.json", merged)
        except Exception as e:
            log.warning("Could not load dashboard_payload.json: %s", e)

    report["total_closed"] = len(closed_picks)

    # Count unresolved before resolving
    unresolved_before = sum(1 for p in closed_picks if is_unresolved(p))
    report["unresolved_found"] = unresolved_before

    if unresolved_before == 0:
        log.info("All %d closed picks already have outcomes. Nothing to resolve.", len(closed_picks))
        return report

    log.info("Found %d unresolved picks. Starting resolution...", unresolved_before)

    # 3. Resolve
    resolved = resolve_outcomes(closed_picks, fetch_prices=True, dry_run=dry_run)

    # 4. Build report
    per_system: dict[str, dict] = defaultdict(lambda: {"resolved": 0, "won": 0, "lost": 0, "flat": 0})
    won = lost = flat = 0

    for pick in resolved:
        outcome = str(pick.get("status", pick.get("outcome", ""))).upper()
        system = pick.get("source_system", pick.get("strategy", "unknown"))

        if outcome == "WON":
            won += 1
            per_system[system]["won"] += 1
        elif outcome == "LOST":
            lost += 1
            per_system[system]["lost"] += 1
        else:
            flat += 1
            per_system[system]["flat"] += 1
        per_system[system]["resolved"] += 1

    report["resolved_count"] = len(resolved)
    report["won"] = won
    report["lost"] = lost
    report["flat"] = flat
    report["win_rate"] = round(won / max(won + lost, 1) * 100, 1)
    report["no_price_available"] = unresolved_before - len(resolved)

    # Per-system breakdown with WR
    for sys_name, counts in per_system.items():
        w = counts["won"]
        l = counts["lost"]
        counts["win_rate"] = round(w / max(w + l, 1) * 100, 1)
    report["per_system"] = dict(per_system)

    # 5. Save back to closed_picks.json (unless dry run)
    if not dry_run and resolved:
        try:
            # Sanitize NaN/Inf
            def _sanitize(obj):
                if isinstance(obj, dict):
                    return {k: _sanitize(v) for k, v in obj.items()}
                if isinstance(obj, list):
                    return [_sanitize(v) for v in obj]
                if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
                    return None
                return obj

            with open(CLOSED_PICKS_FILE, "w", encoding="utf-8") as f:
                json.dump(_sanitize(closed_picks), f, indent=2)
            log.info("Saved %d picks to closed_picks.json (%d resolved)",
                     len(closed_picks), len(resolved))
        except Exception as e:
            log.error("Failed to save closed_picks.json: %s", e)

    # 6. Save resolver log
    try:
        log_entries = []
        if RESOLVER_LOG_FILE.exists():
            with open(RESOLVER_LOG_FILE, "r", encoding="utf-8") as f:
                log_entries = json.load(f)
        log_entries.append(report)
        # Keep last 100 entries
        if len(log_entries) > 100:
            log_entries = log_entries[-100:]
        with open(RESOLVER_LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(log_entries, f, indent=2)
    except Exception as e:
        log.warning("Could not save resolver log: %s", e)

    return report


def print_report(report: dict) -> None:
    """Print a human-readable report."""
    print("\n" + "=" * 70)
    print("OUTCOME RESOLVER REPORT")
    print("=" * 70)
    print(f"  Total closed picks:    {report['total_closed']}")
    print(f"  Unresolved found:      {report['unresolved_found']}")
    print(f"  Successfully resolved: {report['resolved_count']}")
    print(f"  No price available:    {report['no_price_available']}")
    print(f"  WON:  {report['won']}")
    print(f"  LOST: {report['lost']}")
    print(f"  FLAT: {report['flat']}")
    print(f"  Win Rate (resolved):   {report['win_rate']}%")

    if report["per_system"]:
        print("\n  Per-System Breakdown:")
        print(f"  {'System':<35s} {'Resolved':>8s} {'Won':>5s} {'Lost':>5s} {'Flat':>5s} {'WR':>7s}")
        print("  " + "-" * 65)
        for sys_name, counts in sorted(report["per_system"].items(),
                                        key=lambda x: -x[1]["resolved"]):
            print(f"  {sys_name[:35]:<35s} {counts['resolved']:>8d} "
                  f"{counts['won']:>5d} {counts['lost']:>5d} {counts['flat']:>5d} "
                  f"{counts['win_rate']:>6.1f}%")
    print("=" * 70)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Outcome Resolver for closed picks")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview resolution without modifying files")
    args = parser.parse_args()

    report = run_outcome_resolver(dry_run=args.dry_run)
    print_report(report)

    if args.dry_run:
        print("\n  [DRY RUN] No files were modified.\n")


if __name__ == "__main__":
    main()
