"""
Active-Feed Hygiene — shared validation for all active_picks.json writers.

P0 fix for feed contamination: zero-entry rows, resolved rows, and stale rows
must NEVER appear in any active_picks.json file.

Usage:
    from alpha_engine.feed_hygiene import sanitize_active_picks
    clean = sanitize_active_picks(raw_picks)
    json.dump(clean, f)
"""

import logging
from datetime import datetime, timezone

try:
    from alpha_engine.strategy_blocklist import is_blocked_strategy, is_blocked_pick
except ImportError:  # pragma: no cover - defensive for standalone imports
    def is_blocked_strategy(_name):
        return False

    def is_blocked_pick(_pick):
        return False

logger = logging.getLogger(__name__)

_CLOSED_STATUSES = frozenset({
    "CLOSED", "RESOLVED", "STALE", "WON", "LOST",
    "TP_HIT", "SL_HIT", "TIME_EXPIRY", "EXPIRED",
    "CANCELLED", "KILLED", "ELIMINATED",
})

STALE_HOURS = 48  # picks older than this are stale

# Renamed symbols and known dead symbols for feed cleanup.
# 2026-04-18: MATICUSDT alias REMOVED. Scanners emitting MATICUSDT are bugged —
# the ticker is dead on Binance. Silent remap to POLUSDT was masking the bug
# and producing 889 deterministic fee-constant losses. MATICUSDT now fails
# dead-symbol check (below) so scanners get an explicit rejection they can log.
# Any intentional Polygon exposure must name POLUSDT directly.
_SYMBOL_ALIASES = {}

_DEAD_SYMBOLS = {
    "LUNAUSDT",
    "USTUSDT",
    "FTTUSDT",
    "SRMUSDT",
    # 2026-04-18: MATICUSDT was rebranded to POLUSDT on Binance. The ticker is
    # dead but scanners kept hitting it, getting stale price 0.3794, opening
    # "trades" that all TIME_EXIT at exactly -0.15% (the fee constant). 889
    # such deterministic losses in closed_picks.json through 2026-04-18 21:47
    # UTC. Blocking at the write path so no new MATIC picks are emitted;
    # legitimate Polygon exposure should use POLUSDT. Note: _SYMBOL_ALIASES
    # above also maps MATICUSDT -> POLUSDT; that remap still happens first,
    # and this dead-list is an extra guard for any path that skips alias
    # resolution. See docs/ANALYSIS_TRADING_FORENSIC_2026_04_18.md.
    "MATICUSDT",
    "MATICUSD",
}


def has_deterministic_loss_pattern(symbol, recent_prices, threshold_stdev=0.01) -> bool:
    """Detect symbols returning stale/near-identical prices across scans.

    Catches the next MATIC-style rebrand incident where a symbol returns stale
    identical prices across scans (e.g. MATICUSDT stuck at 0.3794 post-rebrand,
    producing 889 deterministic fee-constant losses). Computes the normalized
    stdev of recent_prices; if stdev/mean < threshold_stdev, the feed is flat
    and the symbol should be rejected before a pick is emitted.
    """
    try:
        prices = [float(p) for p in (recent_prices or []) if p is not None]
    except (TypeError, ValueError):
        return False
    if len(prices) < 3:
        return False
    mean = sum(prices) / len(prices)
    if mean <= 0:
        return False
    var = sum((p - mean) ** 2 for p in prices) / len(prices)
    stdev = var ** 0.5
    return (stdev / mean) < threshold_stdev


def _normalize_symbol(symbol: str) -> str:
    s = str(symbol or "").upper().replace("-", "").replace("/", "")
    if s.endswith("USD") and not s.endswith("USDT"):
        s = s + "T"
    return _SYMBOL_ALIASES.get(s, s)


def is_valid_active_pick(pick: dict) -> bool:
    """Return True if pick belongs in active_picks.json."""
    if not isinstance(pick, dict):
        return False

    # 1. Must have valid entry_price > 0 (UNLESS it's an exempt pick type)
    is_classifier = pick.get("regime") is not None and pick.get("signal") in ["LONG", "SHORT", "NEUTRAL"]
    is_aggregated = pick.get("source_system") == "aggregated_picks" or pick.get("strategy") == "SignalAggregator"
    is_research = "KIMI_CLAW" in str(pick.get("source_file", "")) or pick.get("paper_only") is True

    try:
        entry = float(pick.get("entry_price") or 0)
    except (TypeError, ValueError):
        entry = 0.0

    if entry <= 0 and not (is_classifier or is_aggregated or is_research):
        return False

    # 2. Must NOT be resolved/closed
    status = str(pick.get("status", "")).upper().strip()
    if status in _CLOSED_STATUSES:
        return False

    # 3. Must NOT have exit indicators
    try:
        exit_px = float(pick.get("exit_price") or 0)
    except (TypeError, ValueError):
        exit_px = 0.0
    if exit_px > 0:
        return False

    if pick.get("resolved_at") or pick.get("closed_at") or pick.get("exit_time"):
        return False

    # 4. Must have a symbol
    if not pick.get("symbol"):
        return False

    # 5. Retired-strategy blocklist (checks both strategy name and composite
    #    (source_system, strategy) pairs — e.g. kimi_signal_tracking/default on FX)
    if is_blocked_pick(pick):
        return False

    # 6. Deterministic-loss guard (only if caller provides price history)
    recent = pick.get("price_history") or pick.get("recent_prices")
    if recent and has_deterministic_loss_pattern(pick.get("symbol"), recent):
        return False

    return True


def sanitize_active_picks(picks: list, source_label: str = "unknown") -> list:
    """Filter a list of picks, returning only valid active ones.

    Logs rejected picks for audit trail.
    """
    if not isinstance(picks, list):
        logger.warning("[feed_hygiene] %s: expected list, got %s", source_label, type(picks).__name__)
        return []

    valid = []
    rejected = {
        "no_entry": 0,
        "closed": 0,
        "has_exit": 0,
        "no_symbol": 0,
        "dead_symbol": 0,
        "duplicate": 0,
        "other": 0,
    }
    seen_keys = set()

    for p in picks:
        if not isinstance(p, dict):
            rejected["other"] += 1
            continue

        symbol = _normalize_symbol(p.get("symbol", ""))
        p_norm = dict(p)
        if symbol:
            p_norm["symbol"] = symbol

        if symbol in _DEAD_SYMBOLS:
            rejected["dead_symbol"] += 1
            continue

        direction = str(p_norm.get("direction", p_norm.get("signal_type", ""))).upper().strip()
        dedupe_key = (
            p_norm.get("strategy", ""),
            symbol,
            direction,
            p_norm.get("source_system", ""),
        )
        if symbol and direction and dedupe_key in seen_keys:
            rejected["duplicate"] += 1
            continue

        if is_valid_active_pick(p_norm):
            valid.append(p_norm)
            if symbol and direction:
                seen_keys.add(dedupe_key)
        else:
            # Categorize rejection
            entry = 0
            try:
                entry = float(p_norm.get("entry_price") or 0)
            except (TypeError, ValueError):
                pass
            status = str(p_norm.get("status", "")).upper()

            if entry <= 0:
                rejected["no_entry"] += 1
            elif status in _CLOSED_STATUSES:
                rejected["closed"] += 1
            elif p_norm.get("exit_price") or p_norm.get("resolved_at"):
                rejected["has_exit"] += 1
            elif not p_norm.get("symbol"):
                rejected["no_symbol"] += 1
            else:
                rejected["other"] += 1

    total_rejected = sum(rejected.values())
    if total_rejected > 0:
        logger.info(
            "[feed_hygiene] %s: %d valid, %d rejected (no_entry=%d, closed=%d, has_exit=%d, no_symbol=%d, dead_symbol=%d, duplicate=%d, other=%d)",
            source_label, len(valid), total_rejected,
            rejected["no_entry"], rejected["closed"], rejected["has_exit"],
            rejected["no_symbol"], rejected["dead_symbol"], rejected["duplicate"],
            rejected["other"],
        )

    return valid
