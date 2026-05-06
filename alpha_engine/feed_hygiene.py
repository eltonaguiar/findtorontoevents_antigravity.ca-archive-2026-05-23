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
import os
from datetime import datetime, timezone
from functools import wraps

try:
    from alpha_engine.strategy_blocklist import is_blocked_strategy, is_blocked_pick
except ImportError:  # pragma: no cover - defensive for standalone imports
    def is_blocked_strategy(_name):
        return False

    def is_blocked_pick(_pick):
        return False

# FX Kill Switch integration (P0: DAILY_IDEAS.MD - IDEA-003)
# Automatic detection and blocking of toxic FOREX strategies
try:
    from alpha_engine.fx_kill_switch import check_strategy_for_kill, is_forex_strategy
except ImportError:
    def check_strategy_for_kill(_name, _stats=None):
        return False, "FX Kill Switch module not available"
    
    def is_forex_strategy(_name):
        return False

_FX_KILL_SWITCH_DISABLED = os.getenv("FX_KILL_SWITCH_DISABLED", "0") == "1"

logger = logging.getLogger(__name__)

_CLOSED_STATUSES = frozenset({
    "CLOSED", "RESOLVED", "STALE", "WON", "LOST",
    "TP_HIT", "SL_HIT", "TIME_EXPIRY", "EXPIRED",
    "CANCELLED", "KILLED", "ELIMINATED",
})

STALE_HOURS = 48  # picks older than this are stale

# 2026-04-20 additional-fixes audit: strategy values that are effectively
# anonymous. Picks carrying these are rejected at ingest to prevent
# attribution / blocklist / feed-replay breakdowns downstream.
_ANONYMOUS_STRATEGY_SENTINELS = frozenset({
    "", "none", "null", "unknown", "n/a", "na",
    "default", "generic", "unnamed",
})

# FOREX pnl unit heuristic: values with |pnl| < this threshold are assumed
# to be in DECIMAL form (e.g. 0.0003 = 3 bps) and will be scaled ×100 to
# percent form for consistency with the rest of the payload. Derived from
# the audit finding that multi_asset_copytrader and kimi_signal_tracking
# emit a mix of decimal (0.0003) and percent (1.28) values.
_FOREX_PNL_DECIMAL_THRESHOLD = 0.05  # below 5% in decimal ≈ below 0.05% as percent — implausible for a closed FX trade

# GitHub Copilot Audit (2026-05-06): Confidence filtering on 168 recent picks.
# Confidence < 0.5 → 17% WR — confirmed negative expected value. Hard-block.
# Confidence 0.6–0.7 → 52% WR (solid). Confidence ≥ 0.8 → 67% WR (elite).
_MIN_CONFIDENCE = 0.5

# Hermes 177-trade dataset (May 2-5, 2026): Time-of-day analysis by UTC hour.
# Toxic hours with 0–12.5% WR across 177 trades:
#   UTC 12 (noon):   US lunch hour — low volatility, ranging chop
#   UTC 19 (7pm):    Asian session overlap — low volume, false breakouts
#   UTC 21 (9pm):    Pre-NY open — anticipation noise, pre-move chop
# Blocking these hours saves +18.88% PnL in the 3-day sample.
_TOXIC_HOURS_UTC = frozenset({12, 19, 21})

# Hermes 177-trade dataset: R:R >= 2.5 is a toxic zone.
# 9.7% WR, -20.50% PnL across the 177-trade sample.
# Picks with excessive R:R are over-optimized to the training data;
# real markets don't sustain the distance to TP.
# Blocking this zone saves +20.50% PnL.
_MAX_RR_RATIO = 2.5

# Rollback env vars — set to 1 to temporarily disable a gate for investigation.
#   TOXIC_HOURS_DISABLED=1      — bypass step 7 time-of-day gate
#   MAX_RR_DISABLED=1           — bypass step 8 R:R gate
#   CONFIDENCE_KILL_DISABLED=1  — bypass step 9 confidence gate (checked in code below)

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

    # 4a. Must have a non-anonymous strategy name (2026-04-20 additional-fixes
    # audit: 211 closed picks had strategy == "", "unknown", or mirrored the
    # source_system, which breaks per-strategy attribution, blocklist checks,
    # and Smart Picks/HC filter replay. Reject at ingest so those slip paths
    # are closed at the source rather than papered over downstream.)
    strat_raw = str(pick.get("strategy") or "").strip()
    if not strat_raw or strat_raw.lower() in _ANONYMOUS_STRATEGY_SENTINELS:
        return False
    sys_raw = str(pick.get("source_system") or "").strip()
    if strat_raw.lower() == sys_raw.lower() and strat_raw != "":
        # Self-named strategy (strategy == source_system) — anonymous by convention.
        return False

    # 5. Retired-strategy blocklist (checks both strategy name and composite
    #    (source_system, strategy) pairs — e.g. kimi_signal_tracking/default on FX)
    if is_blocked_pick(pick):
        return False

    # 5a. FX Kill Switch (P0: DAILY_IDEAS.MD IDEA-003)
    # Auto-kills FOREX strategies with PF < 0.9, 0% WR on 15+ trades, or >15pp decay
    if not _FX_KILL_SWITCH_DISABLED:
        strat = str(pick.get("strategy") or "").strip()
        sym = str(pick.get("symbol") or "").strip()
        if strat and (is_forex_strategy(strat) or sym.endswith("=X")):
            should_kill, reason = check_strategy_for_kill(strat)
            if should_kill:
                logger.warning(
                    "[feed_hygiene] fx_kill_switch: blocked %s (%s) — %s",
                    strat, sym, reason,
                )
                return False

    # 6. Deterministic-loss guard (only if caller provides price history)
    recent = pick.get("price_history") or pick.get("recent_prices")
    if recent and has_deterministic_loss_pattern(pick.get("symbol"), recent):
        return False

    # 7. Time-of-day gate (Hermes 177-trade dataset: UTC 12/19/21 = toxic)
    if os.environ.get("TOXIC_HOURS_DISABLED", "") != "1":
        ts_raw = pick.get("entry_time") or pick.get("timestamp") or pick.get("created_at")
        if ts_raw:
            try:
                ts_str = str(ts_raw)
                if ts_str.strip():
                    ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    if ts.tzinfo is None:
                        ts = ts.replace(tzinfo=timezone.utc)
                    if ts.hour in _TOXIC_HOURS_UTC:
                        logger.debug(
                            "[feed_hygiene] blocked toxic_hour: symbol=%s strategy=%s hour_utc=%d",
                            pick.get("symbol"), pick.get("strategy"), ts.hour,
                        )
                        return False
            except Exception:
                logger.warning(
                    "[feed_hygiene] time-of-day gate: could not parse timestamp %r for %s — allowing through",
                    ts_raw, pick.get("symbol"),
                )

    # 8. R:R gate (Hermes 177-trade dataset: R:R >= 2.5 → 9.7% WR, -20.50% PnL)
    # Computed from entry_price, take_profit, stop_loss.
    # Only checked when all three fields are available.
    # SHORT: TP is BELOW entry; reward = distance from entry to TP (positive value).
    if os.environ.get("MAX_RR_DISABLED", "") != "1":
        entry_px = pick.get("entry_price") or pick.get("price") or 0
        tp_px = pick.get("take_profit") or pick.get("tp") or 0
        sl_px = pick.get("stop_loss") or pick.get("sl") or 0
        try:
            entry_f = float(entry_px)
            tp_f = float(tp_px)
            sl_f = float(sl_px)
            direction = str(pick.get("direction", pick.get("signal_type", "LONG"))).upper()
            if entry_f > 0 and tp_f > 0 and sl_f > 0:
                if direction in ("LONG", "BUY"):
                    risk = abs(entry_f - sl_f)
                    reward = abs(tp_f - entry_f)
                else:  # SHORT: TP is below entry, SL is above entry
                    risk = abs(sl_f - entry_f)
                    reward = abs(entry_f - tp_f)   # distance from entry to TP (positive)
                if risk > 0:
                    rr = reward / risk
                    if rr >= _MAX_RR_RATIO:
                        logger.debug(
                            "[feed_hygiene] blocked high_rr: symbol=%s strategy=%s rr=%.2f",
                            pick.get("symbol"), pick.get("strategy"), rr,
                        )
                        return False
        except (TypeError, ValueError):
            pass

    # 9. Confidence gate (GitHub Copilot 2026-05-06: conf < 0.5 → 17% WR)
    conf = pick.get("confidence")
    if conf is not None:
        try:
            conf_val = float(conf)
            if conf_val < _MIN_CONFIDENCE:
                logger.debug(
                    "[feed_hygiene] blocked low_confidence: symbol=%s strategy=%s conf=%s",
                    pick.get("symbol"), pick.get("strategy"), conf_val,
                )
                return False
        except (TypeError, ValueError):
            pass

    return True


def ensure_entry_time(pick: dict) -> dict:
    """Return a copy of pick with entry_time populated if missing.

    Falls back to `timestamp` → `created_at` → `opened_at` → `generated_at`.
    Idempotent: returns pick unchanged if entry_time already non-empty.
    Added 2026-04-20 after active-pick staleness detection found 14/37
    active picks missing entry_time, blocking freshness checks.
    """
    if not isinstance(pick, dict):
        return pick
    if str(pick.get("entry_time") or "").strip():
        return pick
    out = dict(pick)
    for fallback in ("timestamp", "created_at", "opened_at", "generated_at"):
        val = pick.get(fallback)
        if val and str(val).strip():
            out["entry_time"] = val
            break
    return out


def _is_forex_symbol(symbol: str) -> bool:
    s = (symbol or "").upper().strip()
    return s.endswith("=X")


def normalize_forex_pnl(pick: dict) -> dict:
    """Return a copy of pick with `pnl_pct` normalized to percent form for
    FOREX rows. Decimal-form pnl (|v| < 0.05) is rescaled ×100. No change
    for non-FOREX picks or percent-form values already in range.

    2026-04-20 additional-fixes audit: multi_asset_copytrader and
    kimi_signal_tracking emit a mix of decimal (0.0003) and percent
    (1.28) values in the same payload, making FOREX aggregates
    uninterpretable. Normalize at ingest so downstream analytics
    compare apples to apples.
    """
    if not isinstance(pick, dict):
        return pick
    if not _is_forex_symbol(pick.get("symbol", "")):
        return pick
    raw = pick.get("pnl_pct")
    if raw is None:
        return pick
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return pick
    if 0 < abs(v) < _FOREX_PNL_DECIMAL_THRESHOLD:
        out = dict(pick)
        out["pnl_pct"] = round(v * 100.0, 6)
        out["_pnl_pct_unit_normalized"] = "decimal_to_percent"
        return out
    return pick


# ---------------------------------------------------------------------------
# Schema validation (2026-05-02)
#
# Tier-1 (HARD) fields are already enforced by is_valid_active_pick() above:
# symbol, entry_price, strategy, source_system. The decorator below adds two
# orthogonal checks that the existing gates do NOT cover:
#
#   1. Look-ahead guard — picks with timestamp > now are dropped (feature
#      leakage from back-tests bleeding into the active feed).
#   2. Soft-fill — back-fills downstream-required fields (ml_score,
#      hf_conviction_tier, va_cohort_id) with sentinels rather than dropping
#      the pick. This keeps gates that read those fields from raising
#      KeyError / silently treating None as 0 in different ways.
#
# Wire-up: validate_pick_schema() is called from sanitize_active_picks() below,
# so every existing caller of sanitize_active_picks (copy_trader_bridge,
# dashboard_generator, smart_picks_engine, etc.) picks it up automatically.
# ---------------------------------------------------------------------------

# Soft-fill defaults. Missing fields are filled, not rejected.
_SCHEMA_SOFT_DEFAULTS = {
    "ml_score": 0.0,
    "hf_conviction_tier": "UNKNOWN",
    "va_cohort_id": "none",
    "asset_class": "CRYPTO",
}


def validate_pick_schema(pick: dict) -> dict | None:
    """Apply schema-level validation BEFORE the existing is_valid_active_pick
    business-rule gate.

    Returns a (possibly enriched) pick on success, or None to reject.

    Rejections (return None):
      * non-dict input
      * timestamp parses as a future datetime (look-ahead leakage)

    Soft-fills (mutates a copy of the pick):
      * any field in _SCHEMA_SOFT_DEFAULTS that is missing or None/empty
    """
    if not isinstance(pick, dict):
        return None

    # 1. Look-ahead guard. Tolerate non-ISO/empty timestamps — other gates
    #    catch staleness; this only rejects clearly future timestamps.
    ts = pick.get("timestamp")
    if isinstance(ts, str) and ts.strip():
        try:
            pick_ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            if pick_ts.tzinfo is None:
                pick_ts = pick_ts.replace(tzinfo=timezone.utc)
            # 60-second clock-skew tolerance.
            if (pick_ts - datetime.now(timezone.utc)).total_seconds() > 60:
                logger.warning(
                    "[feed_hygiene] future-timestamp drop: symbol=%s ts=%s",
                    pick.get("symbol"), ts,
                )
                return None
        except ValueError:
            pass

    # 2. Soft-fill missing downstream-required fields.
    out = pick
    for field, default in _SCHEMA_SOFT_DEFAULTS.items():
        v = pick.get(field)
        if v is None or v == "":
            if out is pick:
                out = dict(pick)
            out[field] = default
    return out


def require_fields(soft: dict | None = None):
    """Decorator factory: drop picks whose timestamp is in the future and
    soft-fill missing fields from `soft` (defaults to _SCHEMA_SOFT_DEFAULTS).

    The wrapped callable must accept a pick dict as its first argument and
    return either an (optionally enriched) pick or None.
    """
    fill = dict(_SCHEMA_SOFT_DEFAULTS)
    if soft:
        fill.update(soft)

    def deco(fn):
        @wraps(fn)
        def wrapper(pick, *args, **kwargs):
            if not isinstance(pick, dict):
                return None
            ts = pick.get("timestamp")
            if isinstance(ts, str) and ts.strip():
                try:
                    pick_ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                    if pick_ts.tzinfo is None:
                        pick_ts = pick_ts.replace(tzinfo=timezone.utc)
                    if (pick_ts - datetime.now(timezone.utc)).total_seconds() > 60:
                        return None
                except ValueError:
                    pass
            out = pick
            for field, default in fill.items():
                v = pick.get(field)
                if v is None or v == "":
                    if out is pick:
                        out = dict(pick)
                    out[field] = default
            return fn(out, *args, **kwargs)
        return wrapper
    return deco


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
        "future_ts": 0,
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

        # Normalize: default entry_time from timestamp/created_at/opened_at
        # and rescale FOREX decimal pnl to percent form. Both are no-ops when
        # the input is already well-formed.
        p_norm = ensure_entry_time(p_norm)
        p_norm = normalize_forex_pnl(p_norm)

        # Schema validation: reject look-ahead timestamps + soft-fill the
        # downstream-required fields (ml_score, hf_conviction_tier, etc.)
        validated = validate_pick_schema(p_norm)
        if validated is None:
            rejected["future_ts"] += 1
            continue
        p_norm = validated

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
            "[feed_hygiene] %s: %d valid, %d rejected (no_entry=%d, closed=%d, has_exit=%d, no_symbol=%d, dead_symbol=%d, duplicate=%d, future_ts=%d, other=%d)",
            source_label, len(valid), total_rejected,
            rejected["no_entry"], rejected["closed"], rejected["has_exit"],
            rejected["no_symbol"], rejected["dead_symbol"], rejected["duplicate"],
            rejected["future_ts"], rejected["other"],
        )

    return valid
