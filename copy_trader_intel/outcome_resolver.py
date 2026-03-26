#!/usr/bin/env python3
"""
copy_trader_intel/outcome_resolver.py

Resolves copy-trader pick outcomes by checking live price against TP/SL.
Runs in copy-trader-forward-test.yml after portfolio tracker.

Binance API failover per CLAUDE.md: api, api1, api2, api3 mirrors.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("ct_outcome_resolver")

DATA_DIR = Path(__file__).parent / "data"

# Files containing copy-trader active picks
PICK_FILES = [
    DATA_DIR / "active_picks.json",
    DATA_DIR / "highscore_active_picks.json",
    DATA_DIR / "clone_active_picks.json",
    DATA_DIR / "consensus_active_picks.json",
]

# Binance REST mirrors (CLAUDE.md failover rule: always 3+)
BINANCE_SPOT_MIRRORS = [
    "https://api.binance.com/api/v3/ticker/price?symbol={symbol}",
    "https://api1.binance.com/api/v3/ticker/price?symbol={symbol}",
    "https://api2.binance.com/api/v3/ticker/price?symbol={symbol}",
    "https://api3.binance.com/api/v3/ticker/price?symbol={symbol}",
]
BINANCE_FAPI_MIRROR = "https://fapi.binance.com/fapi/v1/ticker/price?symbol={symbol}"

# Strategies whose picks should be ignored (confirmed bad actors)
BLOCKED_STRATEGIES = {
    "binance_smart_money",
}

# Max age for an OPEN pick before force-expiring (72 hours)
MAX_HOLD_HOURS = 72


def _fetch_price(symbol: str) -> float | None:
    """Fetch current price from Binance spot with failover."""
    symbol = symbol.upper().replace("-PERP", "").replace("/", "")
    for url_template in BINANCE_SPOT_MIRRORS:
        url = url_template.format(symbol=symbol)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.loads(r.read())
                price = float(data.get("price", 0))
                if price > 0:
                    return price
        except Exception:
            time.sleep(0.2)
    # Try futures (perps) as fallback
    try:
        url = BINANCE_FAPI_MIRROR.format(symbol=symbol)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read())
            price = float(data.get("price", 0))
            if price > 0:
                return price
    except Exception:
        pass
    return None


def _resolve_pick(pick: dict) -> dict:
    """
    Check if an OPEN pick has hit TP or SL.
    Returns the pick (possibly updated with outcome).
    """
    if pick.get("status", "").upper() not in ("OPEN", "ACTIVE", ""):
        return pick

    strategy = pick.get("strategy", "")
    if strategy in BLOCKED_STRATEGIES:
        log.debug("Skipping blocked strategy: %s", strategy)
        return pick

    symbol = pick.get("symbol", "")
    if not symbol:
        return pick

    entry = _safe_float(pick.get("entry_price"))
    tp = _safe_float(pick.get("take_profit"))
    sl = _safe_float(pick.get("stop_loss"))
    direction = pick.get("direction", pick.get("signal_type", "LONG")).upper()
    if direction in ("BUY", "LONG"):
        direction = "LONG"
    else:
        direction = "SHORT"

    if not entry or not tp or not sl:
        return pick  # can't resolve without prices

    # Force-expire very old picks
    open_time_str = pick.get("open_time") or pick.get("entry_date") or ""
    if open_time_str:
        try:
            ts = datetime.fromisoformat(open_time_str.replace("Z", "+00:00"))
            age_hours = (datetime.now(timezone.utc) - ts).total_seconds() / 3600
            if age_hours > MAX_HOLD_HOURS:
                current = _fetch_price(symbol)
                pnl = _calc_pnl(entry, current or entry, direction)
                pick.update({
                    "status": "CLOSED",
                    "exit_reason": "TIME_EXPIRED",
                    "outcome": "WON" if pnl > 0 else "LOST" if pnl < 0 else "FLAT",
                    "exit_price": current or entry,
                    "pnl_pct": round(pnl, 4),
                    "closed_at": datetime.now(timezone.utc).isoformat(),
                })
                log.info("TIME_EXPIRED %s %s %s → pnl=%.4f", symbol, direction, strategy, pnl)
                return pick
        except Exception:
            pass

    current = _fetch_price(symbol)
    if current is None:
        log.warning("Could not fetch price for %s", symbol)
        return pick

    # Check TP / SL hit
    outcome = None
    if direction == "LONG":
        if current >= tp:
            outcome = "TP_HIT"
            exit_price = tp
            pnl = (tp - entry) / entry
        elif current <= sl:
            outcome = "SL_HIT"
            exit_price = sl
            pnl = (sl - entry) / entry
        else:
            pick["unrealized_pnl_pct"] = round((current - entry) / entry, 4)
    else:  # SHORT
        if current <= tp:
            outcome = "TP_HIT"
            exit_price = tp
            pnl = (entry - tp) / entry
        elif current >= sl:
            outcome = "SL_HIT"
            exit_price = sl
            pnl = (entry - sl) / entry
        else:
            pick["unrealized_pnl_pct"] = round((entry - current) / entry, 4)

    if outcome:
        result = "WON" if outcome == "TP_HIT" else "LOST"
        pick.update({
            "status": "CLOSED",
            "exit_reason": outcome,
            "outcome": result,
            "exit_price": round(exit_price, 6),
            "pnl_pct": round(pnl, 4),
            "closed_at": datetime.now(timezone.utc).isoformat(),
            "forward_validated": True,
        })
        log.info("%s %s %s %s → %s pnl=%.4f", symbol, direction, strategy, outcome, result, pnl)
    else:
        log.debug("OPEN %s %s current=%.6f entry=%.6f tp=%.6f sl=%.6f",
                  symbol, direction, current, entry, tp, sl)

    return pick


def _safe_float(val) -> float | None:
    try:
        v = float(val)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def _calc_pnl(entry: float, current: float, direction: str) -> float:
    if direction == "LONG":
        return (current - entry) / entry
    return (entry - current) / entry


def _process_file(filepath: Path) -> tuple[int, int]:
    """Process one pick file. Returns (total_picks, resolved_count)."""
    if not filepath.exists():
        log.debug("File not found: %s", filepath)
        return 0, 0

    try:
        raw = filepath.read_text(encoding="utf-8")
        data = json.loads(raw)
    except Exception as e:
        log.error("Failed to read %s: %s", filepath, e)
        return 0, 0

    # Handle both list format and dict-with-picks format
    if isinstance(data, list):
        picks = data
        wrapper = None
    elif isinstance(data, dict):
        # Find the picks list - could be 'picks', 'activePicks', etc.
        for key in ("picks", "activePicks", "active_picks", "signals"):
            if key in data and isinstance(data[key], list):
                picks = data[key]
                wrapper = (data, key)
                break
        else:
            log.warning("No picks list found in %s", filepath)
            return 0, 0
    else:
        return 0, 0

    total = len(picks)
    resolved = 0
    updated = []

    for pick in picks:
        if not isinstance(pick, dict):
            updated.append(pick)
            continue
        original_status = pick.get("status", "OPEN")
        pick = _resolve_pick(pick)
        if pick.get("status") != original_status:
            resolved += 1
        updated.append(pick)

    # Write back
    if wrapper:
        wrapper[0][wrapper[1]] = updated
        output = wrapper[0]
    else:
        output = updated

    try:
        filepath.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
        log.info("Wrote %s: %d/%d picks resolved", filepath.name, resolved, total)
    except Exception as e:
        log.error("Failed to write %s: %s", filepath, e)

    return total, resolved


def main() -> None:
    log.info("=== Copy Trader Outcome Resolver ===")
    total_all = 0
    resolved_all = 0

    for fp in PICK_FILES:
        t, r = _process_file(fp)
        total_all += t
        resolved_all += r

    log.info("Done: %d/%d picks resolved across %d files",
             resolved_all, total_all, len(PICK_FILES))


if __name__ == "__main__":
    main()
