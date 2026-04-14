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

# Source-specific paths
QUAN_ENGINE_DIR = ENGINE_DIR.parent / "quan_engine"
QUAN_ENGINE_DATA_DIR = QUAN_ENGINE_DIR / "data"
QUAN_ENGINE_DB_PATH = QUAN_ENGINE_DATA_DIR / "quan_engine.db"
QUAN_ENGINE_SIGNALS_PATH = QUAN_ENGINE_DATA_DIR / "active_signals.json"

RAPID_FIRE_DIR = ENGINE_DIR.parent / "rapid_fire_data"
RAPID_FIRE_ACTIVE_FILE = RAPID_FIRE_DIR / "active_picks.json"
RAPID_FIRE_CLOSED_FILE = RAPID_FIRE_DIR / "closed_picks.json"
RAPID_FIRE_NOW_FILE = RAPID_FIRE_DIR / "now_picks.json"

CLAUDE_GAINER_ML_DIR = ENGINE_DIR.parent / "claude_gainer_ml"
CLAUDE_GAINER_ML_LIVE_PICKS = CLAUDE_GAINER_ML_DIR / "tracker" / "claude_live_picks.json"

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
PNL_WIN_THRESHOLD = 0.00001   # 0.001% — above this = WON (lowered from 0.01%, Kimi K7)
PNL_LOSS_THRESHOLD = -0.00001 # -0.001% — below this = LOST
HTTP_TIMEOUT = 10
RAPID_FIRE_MAX_HOLD_HOURS = 24

# Minimum hold window for in-profit positions before TP/SL/early-exit can fire.
# Cross-account audit (2026-04-13) showed two trades where the SAME entry fill
# produced opposite outcomes purely as a function of hold time:
#   - BINANCE:LINKUSDT LONG fill 8.82 -> +6.24% at 9.37 if held; -1..-1.7% on
#     accounts that closed at 8.69-8.81 within the first 4h.
#   - NYMEX:MCL1!     LONG fill 95.92 -> +6.33% at 101.99 if held; -88$ on
#     the account that closed early at 97.67.
# Both symbols printed green in the first 4h then accelerated. The min-hold
# gate keeps an in-profit position open for at least MIN_HOLD_HOURS so the
# TP path has a chance to develop. Losers are NOT trapped.
MIN_HOLD_HOURS = 8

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


def _parse_utc_timestamp(value: str) -> Optional[datetime]:
    """Parse common timestamp shapes and normalize them to UTC-aware datetimes."""
    if not value:
        return None

    raw = str(value).strip()
    if not raw:
        return None

    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        parsed = None
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
        ):
            try:
                parsed = datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue
        if parsed is None:
            return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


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
    exit_raw = pick.get("exit_price")
    exit_p = _safe_float(exit_raw)

    # Must have an entry price
    if not entry or entry <= 0:
        return False

    # FIX: Closed picks with NO exit_price are ALWAYS unresolved, regardless of pnl_pct.
    # Previously missed: 393 forex/commodity copy-trader picks with
    # status=CLOSED, exit_price=None, pnl_pct=0.0 went undetected.
    if status in ("WON", "LOST", "CLOSED", "EXPIRED"):
        if exit_raw is None or exit_p <= 0:
            return True

    # Must have pnl_pct == 0 or None for the remaining checks
    pnl_val = _safe_float(pnl)
    if pnl_val != 0.0:
        return False

    # If pnl is explicitly None, it's unresolved
    if pnl is None:
        return True

    # pnl_pct == 0 but has exit_price equal to entry (copy artifact)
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
        # Can't fetch live price (e.g. yfinance forex timeout). Instead of
        # leaving exit_price=None and status=CLOSED (which triggers the 393
        # "missing exit_price" bug in the audit dashboard), persist a breakeven
        # exit using entry price with a distinct exit_reason so these picks
        # can be retried later AND are no longer data-integrity violations.
        status = str(pick.get("status", "")).upper()
        if status in ("CLOSED", "EXPIRED", "WON", "LOST") and entry > 0:
            pick["exit_price"] = entry
            pick["pnl_pct"] = 0.0
            if not pick.get("exit_reason") or pick.get("exit_reason") == "CLOSED":
                pick["exit_reason"] = "RESOLVE_FAILED_BREAKEVEN"
            pick["direction"] = direction
            pick["resolved_at"] = datetime.now(timezone.utc).isoformat()
            pick["resolved_by"] = "outcome_resolver_fallback"
            pick["_resolve_retry_needed"] = True  # flag for later re-resolution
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

    # Backfill entry_date if missing (fixes 97.9% missing entry_date in closed picks)
    if not pick.get("entry_date"):
        pick["entry_date"] = (pick.get("created_at") or pick.get("entry_time") or pick.get("timestamp") or "")[:10]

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
# Source-specific helpers
# ---------------------------------------------------------------------------

def _load_quan_engine_closed_signals() -> list[dict]:
    """Load closed signals from quan_engine SQLite DB.
    
    Returns list of closed signals in standard format for resolution.
    """
    closed_signals = []
    if not QUAN_ENGINE_DB_PATH.exists():
        log.debug("quan_engine DB not found at %s", QUAN_ENGINE_DB_PATH)
        return closed_signals
    
    try:
        import sqlite3
        conn = sqlite3.connect(str(QUAN_ENGINE_DB_PATH))
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(
            "SELECT * FROM signals WHERE status = 'CLOSED' AND (pnl_pct = 0 OR pnl_pct IS NULL)"
        )
        for row in cursor.fetchall():
            sig = dict(row)
            # Normalize to standard pick format
            closed_signals.append({
                "id": sig.get("id"),
                "symbol": sig.get("symbol", ""),
                "direction": sig.get("direction", "BUY"),
                "entry_price": sig.get("entry_price", 0),
                "take_profit": sig.get("take_profit", 0),
                "stop_loss": sig.get("stop_loss", 0),
                "exit_price": sig.get("exit_price"),
                "exit_time": sig.get("exit_time"),
                "exit_reason": sig.get("exit_reason", ""),
                "pnl_pct": sig.get("pnl_pct", 0),
                "status": sig.get("status", "CLOSED"),
                "mode": sig.get("mode", ""),
                "confidence": sig.get("confidence", 0),
                "entry_time": sig.get("entry_time", ""),
                "source_system": "quan_engine",
                "_db_id": sig.get("id"),  # Track for DB update
            })
        conn.close()
        log.info("Loaded %d unresolved closed signals from quan_engine DB", len(closed_signals))
    except Exception as e:
        log.warning("Could not load quan_engine DB: %s", e)
    return closed_signals


def _update_quan_engine_db_resolved(resolved_picks: list[dict], dry_run: bool = False) -> int:
    """Update resolved picks back to quan_engine SQLite DB.
    
    Returns count of updated records.
    """
    if dry_run or not resolved_picks:
        return 0
    
    updated = 0
    try:
        import sqlite3
        conn = sqlite3.connect(str(QUAN_ENGINE_DB_PATH))
        for pick in resolved_picks:
            db_id = pick.get("_db_id")
            if not db_id:
                continue
            conn.execute("""
                UPDATE signals 
                SET pnl_pct = ?, exit_price = ?, exit_reason = ?, status = ?
                WHERE id = ?
            """, (
                pick.get("pnl_pct", 0),
                pick.get("exit_price", 0),
                pick.get("exit_reason", ""),
                pick.get("status", "CLOSED"),
                db_id
            ))
            updated += 1
        conn.commit()
        conn.close()
        log.info("Updated %d resolved signals in quan_engine DB", updated)
    except Exception as e:
        log.error("Failed to update quan_engine DB: %s", e)
    return updated


def _load_rapid_fire_closed_picks() -> list[dict]:
    """Load closed picks from rapid_fire_data/closed_picks.json.
    
    Returns list of unresolved closed picks in standard format.
    """
    closed_picks = []
    if not RAPID_FIRE_CLOSED_FILE.exists():
        log.debug("rapid_fire closed picks not found at %s", RAPID_FIRE_CLOSED_FILE)
        return closed_picks
    
    try:
        with open(RAPID_FIRE_CLOSED_FILE, "r", encoding="utf-8") as f:
            picks = json.load(f)
        for pick in picks:
            # Check if unresolved (pnl_pct is 0 or None, or exit_price equals entry)
            pnl = pick.get("pnl_pct")
            entry = _safe_float(pick.get("entry_price"))
            exit_p = _safe_float(pick.get("exit_price"))
            
            is_unresolved_pick = (
                pnl is None or 
                (isinstance(pnl, (int, float)) and abs(pnl) < 0.0001) or
                (exit_p > 0 and entry > 0 and abs(exit_p - entry) / entry < 0.00001)
            )
            
            if is_unresolved_pick and entry > 0:
                closed_picks.append({
                    "symbol": pick.get("symbol", ""),
                    "direction": pick.get("direction", "LONG"),
                    "entry_price": entry,
                    "take_profit": pick.get("take_profit") or pick.get("tp_price_1_5", 0),
                    "stop_loss": pick.get("stop_loss") or pick.get("sl_price", 0),
                    "exit_price": exit_p if exit_p > 0 else None,
                    "exit_reason": pick.get("exit_reason", ""),
                    "pnl_pct": pnl if pnl is not None else 0,
                    "status": pick.get("status", "CLOSED"),
                    "strategy": pick.get("strategy", ""),
                    "opened_at": pick.get("opened_at", ""),
                    "closed_at": pick.get("closed_at", ""),
                    "source_system": "rapid_fire",
                    "_original_pick": pick,  # Keep reference for updating
                })
        log.info("Loaded %d unresolved closed picks from rapid_fire", len(closed_picks))
    except Exception as e:
        log.warning("Could not load rapid_fire closed picks: %s", e)
    return closed_picks


def _update_rapid_fire_closed_picks(resolved_picks: list[dict], dry_run: bool = False) -> int:
    """Update resolved picks back to rapid_fire closed_picks.json.
    
    Returns count of updated records.
    """
    if dry_run or not resolved_picks or not RAPID_FIRE_CLOSED_FILE.exists():
        return 0
    
    updated = 0
    try:
        with open(RAPID_FIRE_CLOSED_FILE, "r", encoding="utf-8") as f:
            all_picks = json.load(f)
        
        # Build lookup by symbol + entry_time for matching
        resolved_lookup = {}
        for pick in resolved_picks:
            key = (pick.get("symbol"), pick.get("opened_at"))
            resolved_lookup[key] = pick
        
        # Update matching picks
        for pick in all_picks:
            key = (pick.get("symbol"), pick.get("opened_at"))
            if key in resolved_lookup:
                resolved = resolved_lookup[key]
                pick["pnl_pct"] = resolved.get("pnl_pct", 0)
                pick["exit_price"] = resolved.get("exit_price", pick.get("exit_price"))
                pick["exit_reason"] = resolved.get("exit_reason", pick.get("exit_reason", ""))
                pick["status"] = resolved.get("status", "CLOSED")
                updated += 1
        
        with open(RAPID_FIRE_CLOSED_FILE, "w", encoding="utf-8") as f:
            json.dump(all_picks, f, indent=2)
        log.info("Updated %d resolved picks in rapid_fire closed_picks.json", updated)
    except Exception as e:
        log.error("Failed to update rapid_fire closed picks: %s", e)
    return updated


def _load_rapid_fire_now_picks() -> list[dict]:
    """Load now_picks.json and find picks with PENDING outcomes.
    
    These are picks that haven't been checked against live prices yet.
    """
    pending_picks = []
    if not RAPID_FIRE_NOW_FILE.exists():
        return pending_picks
    
    try:
        with open(RAPID_FIRE_NOW_FILE, "r", encoding="utf-8") as f:
            picks = json.load(f)
        
        for pick in picks:
            # Check if either 1.5 or 2.0 outcome is still pending
            outcome_15 = pick.get("outcome_1_5", "PENDING")
            outcome_20 = pick.get("outcome_2_0", "PENDING")
            
            if outcome_15 == "PENDING" or outcome_20 == "PENDING":
                scan_time = pick.get("scan_time", "")
                pending_picks.append({
                    "symbol": pick.get("symbol", ""),
                    "direction": pick.get("direction", "LONG"),
                    "entry_price": pick.get("entry_price", 0),
                    "take_profit_15": pick.get("tp_price_1_5", 0),
                    "take_profit_20": pick.get("tp_price_2_0", 0),
                    "stop_loss": pick.get("sl_price", 0),
                    "strategy": pick.get("strategy", ""),
                    "scan_time": scan_time,
                    "run_id": pick.get("run_id", ""),
                    "source_system": "rapid_fire_now",
                    "_scan_dt": _parse_utc_timestamp(scan_time),
                    "_original_pick": pick,
                })
        log.info("Loaded %d pending picks from rapid_fire now_picks.json", len(pending_picks))
    except Exception as e:
        log.debug("Could not load rapid_fire now_picks: %s", e)
    return pending_picks


def _resolve_rapid_fire_now_pick(pick: dict, live_price: Optional[float]) -> Optional[dict]:
    """Resolve a rapid_fire now_pick against live price.
    
    Returns resolution result without modifying original pick.
    """
    if not live_price or live_price <= 0:
        return None
    
    entry = _safe_float(pick.get("entry_price"))
    if entry <= 0:
        return None
    
    direction = str(pick.get("direction", "LONG")).upper()
    tp_15 = _safe_float(pick.get("take_profit_15"))
    tp_20 = _safe_float(pick.get("take_profit_20"))
    sl = _safe_float(pick.get("stop_loss"))
    
    original = pick.get("_original_pick", {})
    result = {
        "symbol": pick.get("symbol"),
        "scan_time": pick.get("scan_time"),
        "entry_price": entry,
        "current_price": live_price,
        "outcome_1_5": original.get("outcome_1_5", "PENDING"),
        "outcome_2_0": original.get("outcome_2_0", "PENDING"),
    }
    
    # Determine if TP or SL hit based on direction
    tp_15_hit = False
    tp_20_hit = False
    sl_hit = False
    
    if direction in ("LONG", "BUY"):
        if tp_15 > 0 and live_price >= tp_15:
            tp_15_hit = True
        if tp_20 > 0 and live_price >= tp_20:
            tp_20_hit = True
        if sl > 0 and live_price <= sl:
            sl_hit = True
    else:  # SHORT/SELL
        if tp_15 > 0 and live_price <= tp_15:
            tp_15_hit = True
        if tp_20 > 0 and live_price <= tp_20:
            tp_20_hit = True
        if sl > 0 and live_price >= sl:
            sl_hit = True
    
    # Calculate PnL
    if direction in ("LONG", "BUY"):
        pnl_pct = (live_price - entry) / entry
    else:
        pnl_pct = (entry - live_price) / entry
    
    result["pnl_pct"] = round(pnl_pct, 6)

    scan_dt = pick.get("_scan_dt") or _parse_utc_timestamp(pick.get("scan_time", ""))
    aged_out = False
    if scan_dt is not None:
        age_hours = max((datetime.now(timezone.utc) - scan_dt).total_seconds() / 3600, 0.0)
        result["age_hours"] = round(age_hours, 2)
        aged_out = age_hours >= RAPID_FIRE_MAX_HOLD_HOURS

    def _set_pending(outcome_15: Optional[str] = None, outcome_20: Optional[str] = None) -> None:
        if outcome_15 is not None and result["outcome_1_5"] == "PENDING":
            result["outcome_1_5"] = outcome_15
        if outcome_20 is not None and result["outcome_2_0"] == "PENDING":
            result["outcome_2_0"] = outcome_20
    
    # Determine outcomes
    if sl_hit:
        _set_pending("LOST", "LOST")
        result["exit_reason"] = "SL_HIT"
    elif tp_20_hit:
        _set_pending("WON", "WON")
        result["exit_reason"] = "TP_2_0_HIT"
    elif tp_15_hit:
        _set_pending("WON")
        if result["outcome_2_0"] == "PENDING" and aged_out:
            _set_pending(outcome_20=classify_outcome(pnl_pct))
            result["exit_reason"] = "TIME_EXIT_AFTER_TP_1_5"
        else:
            result["exit_reason"] = "TP_1_5_HIT"
    else:
        if not aged_out:
            return None
        time_exit_outcome = classify_outcome(pnl_pct)
        _set_pending(time_exit_outcome, time_exit_outcome)
        result["exit_reason"] = "TIME_EXIT"

    if (
        result["outcome_1_5"] == original.get("outcome_1_5", "PENDING")
        and result["outcome_2_0"] == original.get("outcome_2_0", "PENDING")
    ):
        return None

    return result


def _update_rapid_fire_now_picks(resolved_results: list[dict], dry_run: bool = False) -> int:
    """Update resolved outcomes back to now_picks.json.
    
    Returns count of updated records.
    """
    if dry_run or not resolved_results or not RAPID_FIRE_NOW_FILE.exists():
        return 0
    
    updated = 0
    try:
        with open(RAPID_FIRE_NOW_FILE, "r", encoding="utf-8") as f:
            picks = json.load(f)
        
        # Build lookup
        resolved_lookup = {}
        for res in resolved_results:
            key = (res.get("symbol"), res.get("scan_time"))
            resolved_lookup[key] = res
        
        # Update matching picks
        for pick in picks:
            key = (pick.get("symbol"), pick.get("scan_time"))
            if key in resolved_lookup:
                res = resolved_lookup[key]
                if "outcome_1_5" in res:
                    pick["outcome_1_5"] = res["outcome_1_5"]
                if "outcome_2_0" in res:
                    pick["outcome_2_0"] = res["outcome_2_0"]
                if "exit_reason" in res:
                    pick["_resolved_exit_reason"] = res["exit_reason"]
                    pick["_resolved_at"] = datetime.now(timezone.utc).isoformat()
                if "pnl_pct" in res:
                    pick["_resolved_pnl_pct"] = res["pnl_pct"]
                if "current_price" in res:
                    pick["_resolved_price"] = res["current_price"]
                updated += 1
        
        with open(RAPID_FIRE_NOW_FILE, "w", encoding="utf-8") as f:
            json.dump(picks, f, indent=2)
        log.info("Updated %d resolved outcomes in rapid_fire now_picks.json", updated)
    except Exception as e:
        log.error("Failed to update rapid_fire now_picks: %s", e)
    return updated


# ---------------------------------------------------------------------------
# claude_gainer_ml — resolve ACTIVE picks against live TP/SL/expiry
# ---------------------------------------------------------------------------

def _load_claude_gainer_ml_active_picks() -> list[dict]:
    """Load ACTIVE picks from claude_gainer_ml/tracker/claude_live_picks.json.

    These picks have TP/SL targets but never get checked against live prices,
    accumulating as zombie ACTIVE entries.  Returns list of ACTIVE picks
    normalized to the standard resolver format.
    """
    active_picks: list[dict] = []
    if not CLAUDE_GAINER_ML_LIVE_PICKS.exists():
        log.debug("claude_gainer_ml live picks not found at %s", CLAUDE_GAINER_ML_LIVE_PICKS)
        return active_picks

    try:
        with open(CLAUDE_GAINER_ML_LIVE_PICKS, "r", encoding="utf-8") as f:
            data = json.load(f)
        all_picks = data.get("picks", [])
        for pick in all_picks:
            if str(pick.get("status", "")).upper() != "ACTIVE":
                continue
            entry = _safe_float(pick.get("entry_price"))
            if entry <= 0:
                continue
            price_symbol = (
                pick.get("pair")
                or pick.get("coin_id")
                or pick.get("symbol", "")
            )
            active_picks.append({
                "pick_id": pick.get("pick_id", ""),
                "symbol": price_symbol,
                "display_symbol": pick.get("symbol", "") or price_symbol,
                "direction": "LONG",  # claude_gainer_ml is always long
                "entry_price": entry,
                "take_profit": pick.get("tp1_price", 0),
                "stop_loss": pick.get("sl_price", 0),
                "tp2_price": pick.get("tp2_price", 0),
                "exit_price": pick.get("exit_price"),
                "exit_time": pick.get("exit_time"),
                "exit_reason": pick.get("exit_reason", ""),
                "pnl_pct": pick.get("pnl_pct"),
                "status": "ACTIVE",
                "entry_time": pick.get("entry_time", ""),
                "expiry_time": pick.get("expiry_time", ""),
                "source_system": "claude_gainer_ml",
                "strategy": pick.get("source", "claude_gainer_ml"),
                "category": "crypto",
                "_original_pick": pick,
            })
        log.info("Loaded %d ACTIVE picks from claude_gainer_ml", len(active_picks))
    except Exception as e:
        log.warning("Could not load claude_gainer_ml live picks: %s", e)
    return active_picks


def _resolve_claude_gainer_ml_pick(pick: dict, live_price: Optional[float]) -> bool:
    """Check a claude_gainer_ml ACTIVE pick against live price for TP/SL/expiry.

    Modifies the _original_pick in-place if resolved.
    Returns True if the pick was resolved.
    """
    if not live_price or live_price <= 0:
        return False

    entry = _safe_float(pick.get("entry_price"))
    if entry <= 0:
        return False

    original = pick.get("_original_pick", {})
    tp1 = _safe_float(pick.get("take_profit"))
    tp2 = _safe_float(pick.get("tp2_price"))
    sl = _safe_float(pick.get("stop_loss"))
    now = datetime.now(timezone.utc)

    exit_price = None
    exit_reason = None

    # Check SL hit
    if sl > 0 and live_price <= sl:
        exit_price = sl
        exit_reason = "STOP_LOSS"
        original["sl_hit"] = True
    # Check TP2 hit
    elif tp2 > 0 and live_price >= tp2:
        exit_price = tp2
        exit_reason = "TP2_HIT"
        original["tp1_hit"] = True
        original["tp2_hit"] = True
    # Check TP1 hit
    elif tp1 > 0 and live_price >= tp1:
        exit_price = tp1
        exit_reason = "TP1_HIT"
        original["tp1_hit"] = True
    else:
        # Check expiry
        expiry_str = pick.get("expiry_time", "")
        expiry_dt = _parse_utc_timestamp(expiry_str) if expiry_str else None
        if expiry_dt and now > expiry_dt:
            exit_price = live_price
            exit_reason = "EXPIRED"

    if exit_price is None:
        return False

    # Compute PnL
    pnl_pct = round((exit_price - entry) / entry * 100, 2)

    # Update the original pick in-place
    original["status"] = "RESOLVED"
    original["exit_price"] = exit_price
    original["exit_time"] = now.isoformat()
    original["exit_reason"] = exit_reason
    original["pnl_pct"] = pnl_pct
    return True


def _save_claude_gainer_ml_picks(data: dict, resolved_count: int) -> None:
    """Save updated claude_gainer_ml live picks back to disk."""
    if resolved_count <= 0:
        return
    try:
        # Recount active/resolved
        picks = data.get("picks", [])
        active = sum(1 for p in picks if str(p.get("status", "")).upper() == "ACTIVE")
        resolved = sum(1 for p in picks if str(p.get("status", "")).upper() == "RESOLVED")
        data["total_active"] = active
        data["total_resolved"] = resolved
        data["updated_at"] = datetime.now(timezone.utc).isoformat()

        with open(CLAUDE_GAINER_ML_LIVE_PICKS, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        log.info("Saved claude_gainer_ml live picks (%d active, %d resolved)", active, resolved)
    except Exception as e:
        log.error("Failed to save claude_gainer_ml live picks: %s", e)


def _sync_resolved_to_mysql_trading_picks(resolved_picks: list[dict]) -> int:
    """Write resolved outcomes back to trading_picks table."""
    if not resolved_picks:
        return 0

    # Prefer canonical close API when available.
    try:
        from audit_trail.mysql_client import mysql_close_trade as _mysql_close_trade
    except Exception:
        _mysql_close_trade = None

    if _mysql_close_trade is not None:
        updated = 0
        for pick in resolved_picks:
            symbol = str(pick.get("symbol", "") or "")
            direction = str(pick.get("direction", "LONG") or "LONG")
            if not symbol:
                continue
            affected = _mysql_close_trade(
                symbol=symbol,
                direction=direction,
                exit_price=pick.get("exit_price"),
                exit_reason=pick.get("exit_reason"),
                pnl_pct=pick.get("pnl_pct"),
                closed_at=(pick.get("closed_at") or pick.get("exit_date")),
            )
            if affected and affected > 0:
                updated += 1
        return updated

    try:
        import pymysql
    except ImportError:
        log.warning("pymysql missing; skipping trading_picks MySQL sync")
        return 0

    db_pass = (
        os.environ.get("DB_PASS")
        or os.environ.get("AUDIT_DB_PASS")
        or os.environ.get("MYSQL_PASSWORD")
        or "stocks"
    )
    try:
        conn = pymysql.connect(
            host=os.environ.get("DB_HOST", "mysql.50webs.com"),
            port=int(os.environ.get("DB_PORT", "3306")),
            user=os.environ.get("DB_USER", "ejaguiar1_stocks"),
            password=db_pass,
            database=os.environ.get("DB_NAME", "ejaguiar1_stocks"),
            connect_timeout=10,
            autocommit=True,
            charset="utf8mb4",
        )
    except Exception as e:
        log.warning("MySQL connect failed for trading_picks sync: %s", e)
        return 0

    def _canonical_status(pick: dict) -> str:
        exit_reason = str(pick.get("exit_reason", "") or "").upper()
        pnl_raw = pick.get("pnl_pct", 0) or 0
        try:
            pnl_val = float(pnl_raw)
        except (ValueError, TypeError):
            pnl_val = 0.0

        if exit_reason in ("TP", "TP_HIT", "TP_HIT_RESOLVED", "TP2_HIT", "TP1_HIT"):
            return "WON"
        if exit_reason in ("SL", "SL_HIT", "SL_HIT_RESOLVED", "STOP_LOSS", "ATR_TRAIL", "TRAIL", "TRAIL_SL"):
            return "LOST"
        if exit_reason in ("TIME_EXIT", "MAX_HOLD", "EXPIRED", "FORCE_CLOSED_TOXIC"):
            return "EXPIRED"
        if pnl_val > 0:
            return "WON"
        if pnl_val < 0:
            return "LOST"
        return "EXPIRED"

    cur = conn.cursor()
    updated = 0
    for pick in resolved_picks:
        pick_id = str(pick.get("id", "") or "")[:100]
        if not pick_id:
            continue

        exit_reason = str(pick.get("exit_reason", "") or "").upper()
        closed_at_raw = pick.get("closed_at") or pick.get("exit_date")
        closed_at = closed_at_raw
        if isinstance(closed_at_raw, str) and "T" in closed_at_raw:
            try:
                closed_at = datetime.fromisoformat(
                    closed_at_raw.replace("Z", "+00:00")
                ).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                closed_at = None

        pnl_raw = pick.get("pnl_pct", 0) or 0
        try:
            pnl = round(float(pnl_raw), 4)
        except (ValueError, TypeError):
            pnl = 0.0

        try:
            exit_price_raw = pick.get("exit_price")
            try:
                exit_price = float(exit_price_raw) if exit_price_raw is not None else None
            except (ValueError, TypeError):
                exit_price = None
            cur.execute(
                """UPDATE trading_picks
                   SET status=%s, pnl_pct=%s, exit_price=%s, exit_reason=%s, closed_at=%s
                   WHERE id=%s AND status NOT IN ('WON','LOST','EXPIRED')""",
                (_canonical_status(pick), pnl, exit_price, exit_reason, closed_at, pick_id),
            )
            if cur.rowcount > 0:
                updated += 1
        except Exception as e:
            log.debug("trading_picks update failed for %s: %s", pick_id, e)

    conn.close()
    return updated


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

    # 2b. Merge rapid_fire closed picks (have exit_price == entry_price, pnl 0%)
    rapid_fire_resolved = 0
    if RAPID_FIRE_CLOSED_FILE.exists():
        try:
            with open(RAPID_FIRE_CLOSED_FILE, "r", encoding="utf-8") as f:
                rf_closed = json.load(f)
            if rf_closed:
                # Build dedup key: symbol + opened_at + strategy
                def _pick_key(p):
                    return (p.get("symbol", ""), p.get("opened_at", p.get("scan_time", "")),
                            p.get("strategy", ""))
                existing_keys = {_pick_key(p) for p in closed_picks}
                merged_rf = 0
                for pick in rf_closed:
                    # Normalize rapid_fire field names to what resolver expects
                    if "tp_price_1_5" in pick and "take_profit" not in pick:
                        pick["take_profit"] = pick["tp_price_1_5"]
                    if "sl_price" in pick and "stop_loss" not in pick:
                        pick["stop_loss"] = pick["sl_price"]
                    if "source_system" not in pick:
                        pick["source_system"] = "rapid_fire"
                    key = _pick_key(pick)
                    if key not in existing_keys:
                        closed_picks.append(pick)
                        existing_keys.add(key)
                        merged_rf += 1
                if merged_rf:
                    log.info("Merged %d picks from rapid_fire closed_picks.json", merged_rf)
                    rapid_fire_resolved = merged_rf
        except Exception as e:
            log.warning("Could not load rapid_fire closed_picks.json: %s", e)

    # 2c. Merge quan_engine closed picks from active_signals.json
    quan_resolved = 0
    if QUAN_ENGINE_SIGNALS_PATH.exists():
        try:
            with open(QUAN_ENGINE_SIGNALS_PATH, "r", encoding="utf-8") as f:
                qe_data = json.load(f)
            qe_closed = qe_data.get("closed_picks", [])
            if qe_closed:
                def _qe_key(p):
                    return (p.get("symbol", ""), str(p.get("id", "")),
                            p.get("entry_time", ""))
                existing_keys_qe = {_qe_key(p) for p in closed_picks
                                    if p.get("source_system") == "quan_engine"}
                merged_qe = 0
                for pick in qe_closed:
                    # Normalize field names
                    if "source_system" not in pick:
                        pick["source_system"] = "quan_engine"
                    if "opened_at" not in pick and "entry_time" in pick:
                        pick["opened_at"] = pick["entry_time"]
                    if "closed_at" not in pick and "exit_time" in pick:
                        pick["closed_at"] = pick["exit_time"]
                    key = _qe_key(pick)
                    if key not in existing_keys_qe:
                        closed_picks.append(pick)
                        existing_keys_qe.add(key)
                        merged_qe += 1
                if merged_qe:
                    log.info("Merged %d picks from quan_engine active_signals.json", merged_qe)
                    quan_resolved = merged_qe
        except Exception as e:
            log.warning("Could not load quan_engine active_signals.json: %s", e)

    report["total_closed"] = len(closed_picks)
    report["rapid_fire_merged"] = rapid_fire_resolved
    report["quan_engine_merged"] = quan_resolved

    # Count unresolved before resolving
    unresolved_before = sum(1 for p in closed_picks if is_unresolved(p))
    report["unresolved_found"] = unresolved_before

    resolved = []
    if unresolved_before == 0:
        log.info("All %d closed picks already have outcomes. Nothing to resolve.", len(closed_picks))
    else:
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

            # 5b. Write resolved picks back to their source system files
            rf_resolved = [p for p in resolved if p.get("source_system") == "rapid_fire"]
            if rf_resolved:
                rf_updated = _update_rapid_fire_closed_picks(rf_resolved, dry_run=dry_run)
                report["rapid_fire_updated"] = rf_updated

            qe_resolved = [p for p in resolved if p.get("source_system") == "quan_engine"]
            if qe_resolved:
                qe_updated = _update_quan_engine_db_resolved(qe_resolved, dry_run=dry_run)
                report["quan_engine_updated"] = qe_updated

    # 6. Resolve quan_engine DB closed signals (separate from main closed_picks)
    log.info("Checking quan_engine DB for unresolved closed signals...")
    qe_closed_signals = _load_quan_engine_closed_signals()
    if qe_closed_signals:
        qe_resolved = resolve_outcomes(qe_closed_signals, fetch_prices=True, dry_run=dry_run)
        if qe_resolved and not dry_run:
            _update_quan_engine_db_resolved(qe_resolved, dry_run=dry_run)
        report["quan_engine_resolved"] = len(qe_resolved)
        log.info("Resolved %d quan_engine DB signals", len(qe_resolved))
    else:
        report["quan_engine_resolved"] = 0

    # 7. Resolve rapid_fire closed picks with exit_price == entry_price
    log.info("Checking rapid_fire closed_picks.json for unresolved picks...")
    rf_closed_picks = _load_rapid_fire_closed_picks()
    if rf_closed_picks:
        rf_resolved = resolve_outcomes(rf_closed_picks, fetch_prices=True, dry_run=dry_run)
        if rf_resolved and not dry_run:
            _update_rapid_fire_closed_picks(rf_resolved, dry_run=dry_run)
        report["rapid_fire_closed_resolved"] = len(rf_resolved)
        log.info("Resolved %d rapid_fire closed picks", len(rf_resolved))
    else:
        report["rapid_fire_closed_resolved"] = 0

    # 8. Resolve rapid_fire now_picks pending outcomes
    log.info("Checking rapid_fire now_picks.json for pending outcomes...")
    rf_now_picks = _load_rapid_fire_now_picks()
    if rf_now_picks:
        # Group by symbol to batch price fetches
        by_symbol: dict[str, list[dict]] = defaultdict(list)
        for pick in rf_now_picks:
            sym = pick.get("symbol", "UNKNOWN")
            by_symbol[sym].append(pick)
        
        # Fetch prices
        price_cache: dict[str, Optional[float]] = {}
        for sym, picks_for_sym in by_symbol.items():
            price = fetch_price_for_pick(picks_for_sym[0])
            price_cache[sym] = price
            time.sleep(0.1)  # Rate limit
        
        # Resolve each pick
        rf_now_resolved = []
        for pick in rf_now_picks:
            sym = pick.get("symbol", "UNKNOWN")
            live_price = price_cache.get(sym)
            result = _resolve_rapid_fire_now_pick(pick, live_price)
            if result:
                rf_now_resolved.append(result)
        
        if rf_now_resolved and not dry_run:
            _update_rapid_fire_now_picks(rf_now_resolved, dry_run=dry_run)
        report["rapid_fire_now_resolved"] = len(rf_now_resolved)
        log.info("Resolved %d rapid_fire now picks", len(rf_now_resolved))
    else:
        report["rapid_fire_now_resolved"] = 0

    # 9. Resolve claude_gainer_ml ACTIVE picks (zombie picks with no PnL tracking)
    log.info("Checking claude_gainer_ml for zombie ACTIVE picks...")
    cgml_active = _load_claude_gainer_ml_active_picks()
    cgml_resolved_count = 0
    if cgml_active:
        # Group by symbol to batch price fetches
        cgml_by_symbol: dict[str, list[dict]] = defaultdict(list)
        for pick in cgml_active:
            sym = pick.get("symbol", "UNKNOWN")
            cgml_by_symbol[sym].append(pick)

        # Fetch prices
        cgml_price_cache: dict[str, Optional[float]] = {}
        for sym, picks_for_sym in cgml_by_symbol.items():
            price = fetch_price_for_pick(picks_for_sym[0])
            cgml_price_cache[sym] = price
            time.sleep(0.1)

        # Resolve each pick
        for pick in cgml_active:
            sym = pick.get("symbol", "UNKNOWN")
            live_price = cgml_price_cache.get(sym)
            if not dry_run and _resolve_claude_gainer_ml_pick(pick, live_price):
                cgml_resolved_count += 1

        # Save updated file
        if cgml_resolved_count > 0 and not dry_run:
            try:
                with open(CLAUDE_GAINER_ML_LIVE_PICKS, "r", encoding="utf-8") as f:
                    cgml_data = json.load(f)
                # Apply resolutions from _original_pick refs back to file data
                resolved_map = {}
                for pick in cgml_active:
                    orig = pick.get("_original_pick", {})
                    if orig.get("status") == "RESOLVED" and orig.get("pick_id"):
                        resolved_map[orig["pick_id"]] = orig
                if resolved_map:
                    for p in cgml_data.get("picks", []):
                        pid = p.get("pick_id", "")
                        if pid in resolved_map:
                            r = resolved_map[pid]
                            p["status"] = r["status"]
                            p["exit_price"] = r["exit_price"]
                            p["exit_time"] = r["exit_time"]
                            p["exit_reason"] = r["exit_reason"]
                            p["pnl_pct"] = r["pnl_pct"]
                            p["sl_hit"] = r.get("sl_hit", p.get("sl_hit", False))
                            p["tp1_hit"] = r.get("tp1_hit", p.get("tp1_hit", False))
                            p["tp2_hit"] = r.get("tp2_hit", p.get("tp2_hit", False))
                _save_claude_gainer_ml_picks(cgml_data, cgml_resolved_count)
            except Exception as e:
                log.error("Failed to save claude_gainer_ml picks: %s", e)
        log.info("Resolved %d claude_gainer_ml ACTIVE picks", cgml_resolved_count)
    report["claude_gainer_ml_resolved"] = cgml_resolved_count

    # 10. Save resolver log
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

    if not dry_run and resolved:
        report["trading_picks_mysql_updates"] = _sync_resolved_to_mysql_trading_picks(resolved)
    else:
        report["trading_picks_mysql_updates"] = 0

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
    
    # Source-specific resolution stats
    qe_resolved = report.get("quan_engine_resolved", 0)
    rf_closed_resolved = report.get("rapid_fire_closed_resolved", 0)
    rf_now_resolved = report.get("rapid_fire_now_resolved", 0)
    cgml_resolved = report.get("claude_gainer_ml_resolved", 0)

    if qe_resolved or rf_closed_resolved or rf_now_resolved or cgml_resolved:
        print("\n  Source-Specific Resolution:")
        if qe_resolved:
            print(f"    quan_engine DB:        {qe_resolved} resolved")
        if rf_closed_resolved:
            print(f"    rapid_fire closed:     {rf_closed_resolved} resolved")
        if rf_now_resolved:
            print(f"    rapid_fire now:        {rf_now_resolved} resolved")
        if cgml_resolved:
            print(f"    claude_gainer_ml:      {cgml_resolved} resolved")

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
# Non-Crypto Active Pick TP/SL Resolver (C1 fix — 2026-04-02)
# ---------------------------------------------------------------------------
# Problem: Futures/Commodity have 0 closures, Forex only 7/160.
# Root cause: No pipeline checks ACTIVE non-crypto picks against live prices.
# This function loads active picks, fetches yfinance prices, and closes
# any that have hit TP or SL.

ACTIVE_PICKS_FILE = DATA_DIR / "active_picks.json"
MULTI_ASSET_PICKS = Path(__file__).resolve().parent.parent / "multi_asset" / "data" / "active_picks.json"
FOREX_FUTURES_FILE = Path(__file__).resolve().parent.parent / "audit_dashboard" / "data" / "forex_futures_picks.json"


def _parse_entry_dt(pick: dict) -> Optional[datetime]:
    """Best-effort parse of pick entry timestamp -> tz-aware UTC datetime."""
    for field in ("entry_time", "created_at", "timestamp", "entry_date"):
        raw = pick.get(field)
        if not raw:
            continue
        try:
            s = str(raw)
            if "T" in s:
                return datetime.fromisoformat(s.replace("Z", "+00:00"))
            return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


def min_hold_protect(pick: dict, current_state: dict) -> bool:
    """Return True if an in-profit position should be HELD past a would-be exit.

    Rules (see MIN_HOLD_HOURS comment for case study):
      1. PnL <= 0          -> False (never trap a losing position)
      2. age >= MIN_HOLD   -> False (old enough; let normal logic fire)
      3. first 4h candle after entry is decidedly NOT green -> False
         (no evidence of strength; let normal logic fire). When we cannot
         determine the candle, we proceed to step 4.
      4. otherwise         -> True  (hold; log it)

    `current_state` is expected to carry at least:
      - pnl_pct       (float, e.g. 0.0624 for +6.24%)
      - now           (datetime, optional; defaults to utcnow)
      - first_4h_green (bool|None, optional; True/False if known, None unknown)
    """
    pnl_pct = current_state.get("pnl_pct")
    if pnl_pct is None:
        # Fall back to whatever the pick already has computed.
        pnl_pct = _safe_float(pick.get("pnl_pct"))
    try:
        pnl_pct = float(pnl_pct)
    except (TypeError, ValueError):
        return False

    # Rule 1: never trap losers
    if pnl_pct <= 0:
        return False

    entry_dt = _parse_entry_dt(pick)
    if entry_dt is None:
        # No entry timestamp -> we cannot reason about age; default to allowing
        # the normal close path so we don't strand orphan picks forever.
        return False

    now = current_state.get("now") or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    hours_since_entry = (now - entry_dt).total_seconds() / 3600.0

    # Rule 2: old enough
    if hours_since_entry >= MIN_HOLD_HOURS:
        return False

    # Rule 3: first 4h candle decidedly not green
    first_4h_green = current_state.get("first_4h_green")
    if first_4h_green is False:
        return False

    # Rule 4: hold and log
    symbol = pick.get("symbol", "?")
    log.info(
        "min_hold_protect: holding %s (%.1fh, +%.2f%%)",
        symbol, hours_since_entry, pnl_pct * 100.0,
    )
    return True


def resolve_active_non_crypto(dry_run: bool = False) -> dict:
    """Check active non-crypto picks against live prices for TP/SL hits.

    Loads from multiple sources, fetches yfinance prices, and resolves
    any picks where price has crossed TP or SL.
    """
    report = {
        "checked": 0, "resolved": 0, "tp_hits": 0, "sl_hits": 0,
        "no_price": 0, "by_asset_class": {},
    }

    # Load active picks from multiple sources
    active_non_crypto = []
    for source_file in [ACTIVE_PICKS_FILE, MULTI_ASSET_PICKS, FOREX_FUTURES_FILE]:
        if not source_file.exists():
            continue
        try:
            with open(source_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            picks = data if isinstance(data, list) else data.get("picks", data.get("active", []))
            for p in picks:
                if _is_non_crypto(p) and is_unresolved(p):
                    p["_source_file"] = str(source_file)
                    active_non_crypto.append(p)
        except Exception as e:
            log.warning("Failed to load %s: %s", source_file, e)

    # Deduplicate by symbol + direction + strategy
    seen = set()
    unique_picks = []
    for p in active_non_crypto:
        key = f"{p.get('symbol', '')}_{p.get('direction', '')}_{p.get('strategy', p.get('source', ''))}"
        if key not in seen:
            seen.add(key)
            unique_picks.append(p)

    log.info("Found %d unique active non-crypto picks to check", len(unique_picks))

    resolved_picks = []
    for pick in unique_picks:
        symbol = pick.get("symbol", "")
        entry = _safe_float(pick.get("entry_price"))
        tp = _safe_float(pick.get("take_profit", pick.get("targetPrice", 0)))
        sl = _safe_float(pick.get("stop_loss", pick.get("stopPrice", 0)))
        direction = _infer_direction(pick)
        asset_class = str(pick.get("asset_class", pick.get("category", "UNKNOWN"))).upper()

        if entry <= 0:
            continue

        report["checked"] += 1
        if asset_class not in report["by_asset_class"]:
            report["by_asset_class"][asset_class] = {"checked": 0, "resolved": 0}
        report["by_asset_class"][asset_class]["checked"] += 1

        # Fetch live price
        live_price = fetch_price_for_pick(pick)
        if live_price is None or live_price <= 0:
            report["no_price"] += 1
            continue

        # Check TP/SL
        hit_tp = False
        hit_sl = False

        if direction == "LONG":
            if tp > 0 and live_price >= tp:
                hit_tp = True
            if sl > 0 and live_price <= sl:
                hit_sl = True
        else:  # SHORT
            if tp > 0 and live_price <= tp:
                hit_tp = True
            if sl > 0 and live_price >= sl:
                hit_sl = True

        # Min-hold protection: if this would close an in-profit position
        # inside its first MIN_HOLD_HOURS, skip the close so the trade can
        # develop. See LINK 8.82 -> 9.37 / MCL1! 95.92 -> 101.99 case study.
        if hit_tp or hit_sl:
            current_pnl = compute_pnl(entry, live_price, direction)
            if min_hold_protect(pick, {"pnl_pct": current_pnl}):
                # Short-circuit: hold the position; do not record a close.
                continue

        if hit_tp or hit_sl:
            exit_price = tp if hit_tp else sl
            pnl_pct = compute_pnl(entry, exit_price, direction)
            outcome = classify_outcome(pnl_pct)

            pick["exit_price"] = exit_price
            pick["pnl_pct"] = round(pnl_pct, 6)
            pick["status"] = outcome
            pick["exit_reason"] = "TP_HIT" if hit_tp else "SL_HIT"
            pick["resolved_at"] = datetime.now(timezone.utc).isoformat()
            pick["resolved_by"] = "non_crypto_resolver"
            pick["direction"] = direction

            resolved_picks.append(pick)
            report["resolved"] += 1
            report["by_asset_class"][asset_class]["resolved"] += 1
            if hit_tp:
                report["tp_hits"] += 1
            else:
                report["sl_hits"] += 1

            log.info("RESOLVED: %s %s %s -> %s PnL=%.2f%%",
                     symbol, direction, "TP_HIT" if hit_tp else "SL_HIT",
                     asset_class, pnl_pct)

    # Save resolved picks to closed_picks.json
    if resolved_picks and not dry_run:
        closed_picks = []
        if CLOSED_PICKS_FILE.exists():
            try:
                with open(CLOSED_PICKS_FILE, "r", encoding="utf-8") as f:
                    closed_picks = json.load(f)
            except Exception:
                pass

        existing_ids = {p.get("id", "") for p in closed_picks if p.get("id")}
        added = 0
        for rp in resolved_picks:
            pid = rp.get("id", f"{rp.get('symbol', '')}_{rp.get('strategy', '')}_{rp.get('resolved_at', '')}")
            if pid not in existing_ids:
                rp["id"] = pid
                closed_picks.append(rp)
                existing_ids.add(pid)
                added += 1

        with open(CLOSED_PICKS_FILE, "w", encoding="utf-8") as f:
            json.dump(closed_picks, f, indent=2, default=str)
        log.info("Added %d non-crypto resolved picks to closed_picks.json", added)

    # Log report
    log_file = DATA_DIR / "outcome_resolver_log.json"
    try:
        log_data = []
        if log_file.exists():
            log_data = json.load(open(log_file, "r", encoding="utf-8"))
        log_data.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": "non_crypto_resolver",
            **report,
        })
        if len(log_data) > 200:
            log_data = log_data[-200:]
        with open(log_file, "w", encoding="utf-8") as f:
            json.dump(log_data, f, indent=2, default=str)
    except Exception:
        pass

    return report


# ---------------------------------------------------------------------------
# Forex/Commodity Null-Exit-Price Healer (2026-04-04)
# ---------------------------------------------------------------------------
# Problem: 540+ forex/commodity/equity/bond picks in secondary data files
# (closed_picks_fast.json, augmented_training.json, forex_futures_picks.json,
# consolidated_portfolios.json) have status=CLOSED/WON/LOST/EXPIRED but
# exit_price=None and pnl_pct=None. These bypass the canonical
# closed_picks.json resolver so they never get healed.
#
# Root cause: The non-crypto resolver (resolve_active_non_crypto) only
# writes TP/SL hits to closed_picks.json. Picks that are closed by OTHER
# pipelines (e.g. expiry scripts, scanners that write closed_picks_fast.json
# directly) skip the resolver entirely. When yfinance fails to return a
# price for forex (EURUSD=X) or commodity (GC=F) symbols, those picks end
# up marked CLOSED with exit_price=None.
#
# Fix: Sweep secondary data files and heal null exit_price picks by
# fetching live yfinance price OR falling back to breakeven
# (exit_price = entry_price, exit_reason=RESOLVE_FAILED_BREAKEVEN), mirroring
# the crypto fallback already present in resolve_single_pick().

NON_CRYPTO_SECONDARY_FILES = [
    DATA_DIR / "closed_picks_fast.json",
    DATA_DIR / "augmented_training.json",
    Path(__file__).resolve().parent.parent / "audit_dashboard" / "data" / "forex_futures_picks.json",
    Path(__file__).resolve().parent.parent / "audit_dashboard" / "data" / "consolidated_portfolios.json",
]


def _extract_picks_from_obj(obj):
    """Return (picks_list, mutate_callback) pairs found under obj.
    Handles: top-level list, {picks: [...]}, {closed_picks: [...]},
    {portfolios: [{trades_list: [...]}, ...]}.
    """
    out = []
    if isinstance(obj, list):
        # Only accept if first item looks like a pick
        if obj and isinstance(obj[0], dict) and ("exit_price" in obj[0] or "entry_price" in obj[0]):
            out.append(obj)
        return out
    if isinstance(obj, dict):
        for key in ("picks", "closed_picks", "trades_list", "closed", "items", "history"):
            v = obj.get(key)
            if isinstance(v, list) and v and isinstance(v[0], dict) and ("exit_price" in v[0] or "entry_price" in v[0]):
                out.append(v)
        # Recurse into dict/list children (for portfolios[].trades_list etc.)
        for v in obj.values():
            if isinstance(v, (dict, list)):
                out.extend(_extract_picks_from_obj(v))
    return out


def heal_null_exit_prices_non_crypto(dry_run: bool = False) -> dict:
    """Heal forex/commodity/equity/bond closed picks that have null exit_price.

    Scans secondary data files that aren't touched by the canonical
    closed_picks.json resolver. Applies the breakeven-fallback pattern:
    attempt live yfinance fetch first, then fall back to
    exit_price=entry_price with exit_reason=RESOLVE_FAILED_BREAKEVEN so
    these picks stop corrupting backtest/audit aggregates.
    """
    report = {
        "files_scanned": 0, "files_modified": 0,
        "picks_scanned": 0, "healed_with_price": 0,
        "healed_breakeven": 0, "skipped": 0,
        "by_asset_class": {},
    }

    price_cache: dict = {}

    for source_file in NON_CRYPTO_SECONDARY_FILES:
        if not source_file.exists():
            continue
        try:
            with open(source_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            log.warning("heal_null_exit: failed to load %s: %s", source_file, e)
            continue

        report["files_scanned"] += 1
        pick_lists = _extract_picks_from_obj(data)
        if not pick_lists:
            continue

        file_modified = False
        for picks in pick_lists:
            for pick in picks:
                if not isinstance(pick, dict):
                    continue
                if not _is_non_crypto(pick):
                    continue

                report["picks_scanned"] += 1
                status = str(pick.get("status", "")).upper()
                exit_raw = pick.get("exit_price")
                entry = _safe_float(pick.get("entry_price"))

                # Only heal closed picks with null exit AND a valid entry
                if status not in ("CLOSED", "EXPIRED", "WON", "LOST"):
                    continue
                if exit_raw is not None and _safe_float(exit_raw) > 0:
                    continue
                if entry <= 0:
                    report["skipped"] += 1
                    continue

                asset_class = (
                    str(pick.get("asset_class", pick.get("category", "UNKNOWN"))).upper()
                    or ("FOREX" if str(pick.get("symbol", "")).endswith("=X")
                        else "COMMODITY" if str(pick.get("symbol", "")).endswith("=F")
                        else "UNKNOWN")
                )
                if asset_class not in report["by_asset_class"]:
                    report["by_asset_class"][asset_class] = {
                        "healed_with_price": 0, "healed_breakeven": 0,
                    }

                # Try live price fetch (yfinance + cached JSON fallback)
                sym = pick.get("symbol", "")
                if sym in price_cache:
                    live_price = price_cache[sym]
                else:
                    live_price = _fetch_yfinance_price(sym) if sym else None
                    price_cache[sym] = live_price

                direction = _infer_direction(pick)
                tp = _safe_float(pick.get("take_profit", pick.get("targetPrice", 0)))
                sl = _safe_float(pick.get("stop_loss", pick.get("stopPrice", 0)))

                if live_price and live_price > 0:
                    # Prefer TP/SL if crossed, else live price
                    effective_exit = live_price
                    exit_reason = "PRICE_HEALED"
                    if direction == "LONG":
                        if tp > 0 and live_price >= tp:
                            effective_exit = tp; exit_reason = "TP_HIT_HEALED"
                        elif sl > 0 and live_price <= sl:
                            effective_exit = sl; exit_reason = "SL_HIT_HEALED"
                    else:
                        if tp > 0 and live_price <= tp:
                            effective_exit = tp; exit_reason = "TP_HIT_HEALED"
                        elif sl > 0 and live_price >= sl:
                            effective_exit = sl; exit_reason = "SL_HIT_HEALED"

                    if not dry_run:
                        pick["exit_price"] = effective_exit
                        pnl_pct = compute_pnl(entry, effective_exit, direction)
                        pick["pnl_pct"] = round(pnl_pct, 6)
                        pick["status"] = classify_outcome(pnl_pct)
                        pick["exit_reason"] = exit_reason
                        pick["direction"] = direction
                        pick["resolved_at"] = datetime.now(timezone.utc).isoformat()
                        pick["resolved_by"] = "heal_null_exit_non_crypto"
                    report["healed_with_price"] += 1
                    report["by_asset_class"][asset_class]["healed_with_price"] += 1
                    file_modified = True
                else:
                    # Breakeven fallback — mirrors resolve_single_pick() pattern
                    if not dry_run:
                        pick["exit_price"] = entry
                        pick["pnl_pct"] = 0.0
                        pick["exit_reason"] = "RESOLVE_FAILED_BREAKEVEN"
                        pick["direction"] = direction
                        pick["resolved_at"] = datetime.now(timezone.utc).isoformat()
                        pick["resolved_by"] = "heal_null_exit_non_crypto_breakeven"
                        pick["_resolve_retry_needed"] = True
                    report["healed_breakeven"] += 1
                    report["by_asset_class"][asset_class]["healed_breakeven"] += 1
                    file_modified = True

        if file_modified and not dry_run:
            try:
                with open(source_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, default=str)
                report["files_modified"] += 1
                log.info("heal_null_exit: updated %s", source_file)
            except Exception as e:
                log.warning("heal_null_exit: failed to write %s: %s", source_file, e)

    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Outcome Resolver for closed picks")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview resolution without modifying files")
    parser.add_argument("--non-crypto", action="store_true",
                        help="Also resolve active non-crypto picks against live TP/SL")
    parser.add_argument("--heal-null-exit", action="store_true",
                        help="Sweep secondary files and heal forex/commodity picks with null exit_price")
    args = parser.parse_args()

    report = run_outcome_resolver(dry_run=args.dry_run)
    print_report(report)

    if args.non_crypto:
        print("\n  [NON-CRYPTO RESOLVER] Checking active non-crypto picks...")
        nc_report = resolve_active_non_crypto(dry_run=args.dry_run)
        print(f"  Checked: {nc_report['checked']} | Resolved: {nc_report['resolved']} "
              f"(TP: {nc_report['tp_hits']}, SL: {nc_report['sl_hits']}) | No price: {nc_report['no_price']}")
        for ac, counts in nc_report.get("by_asset_class", {}).items():
            print(f"    {ac}: checked={counts['checked']} resolved={counts['resolved']}")
    elif not args.dry_run:
        # Always run non-crypto resolver as part of the standard cycle
        nc_report = resolve_active_non_crypto(dry_run=args.dry_run)
        if nc_report["resolved"] > 0:
            print(f"\n  [NON-CRYPTO] Resolved {nc_report['resolved']} picks "
                  f"(TP: {nc_report['tp_hits']}, SL: {nc_report['sl_hits']})")

    # Heal null exit_price in secondary forex/commodity files
    # (always runs as part of standard cycle — this is idempotent).
    if args.heal_null_exit or not args.dry_run:
        print("\n  [HEAL NULL EXIT] Sweeping forex/commodity secondary files...")
        heal_report = heal_null_exit_prices_non_crypto(dry_run=args.dry_run)
        print(f"  Files scanned: {heal_report['files_scanned']} | "
              f"modified: {heal_report['files_modified']} | "
              f"picks scanned: {heal_report['picks_scanned']}")
        print(f"  Healed w/ live price: {heal_report['healed_with_price']} | "
              f"breakeven fallback: {heal_report['healed_breakeven']}")
        for ac, counts in heal_report.get("by_asset_class", {}).items():
            print(f"    {ac}: price={counts['healed_with_price']} "
                  f"breakeven={counts['healed_breakeven']}")

    if args.dry_run:
        print("\n  [DRY RUN] No files were modified.\n")


if __name__ == "__main__":
    main()
