from __future__ import annotations

from typing import Any


COMMODITY_SYMBOLS = {
    "GC=F", "SI=F", "CL=F", "NG=F", "HG=F", "ZC=F",
    "ZW=F", "ZS=F", "KC=F", "SB=F", "PL=F", "CT=F",
}

FUTURES_SYMBOLS = {
    "ES=F", "NQ=F", "YM=F", "ZN=F",
}

BOND_SYMBOLS = {
    "TLT", "IEF", "HYG", "ZN=F",
}

NON_CRYPTO_CATEGORIES = {"forex", "equity", "commodity", "futures", "bond"}


# ── Symbol blocklist (2026-04-13 cross-account paper-trading audit) ──────────
# These symbols are mass-deployed losers identified in the cross-account audit.
# Block from the next deploy cycle. Distinct concept from BLOCKED_SOURCE_SYSTEMS
# (which blocks strategies); this blocks specific instruments regardless of strategy.
#
# Format: symbol -> set of blocked sides ({"long", "short"} or {"long"} for one-side).
BLOCKED_SYMBOLS: dict[str, set[str]] = {
    "NYMEX:NG1!":      {"long", "short"},  # 2026-04-13 audit: -$47k unrealized, no SL set
    "CME_MINI:MNQ1!":  {"long", "short"},  # 2026-04-13 audit: -$2,696 realized on TRUSTOURSCORE
    "CME_MINI:MES1!":  {"long", "short"},  # 2026-04-13 audit: -$456 realized on TRUSTOURSCORE
    "NYSE:T":          {"long", "short"},  # 2026-04-13 audit: -4.8% across 4+ accounts, no stops
    # FETUSDT: LONG-only block. SHORT side may still be valid (luxalgo/dna_winner shorts ok).
    # Mass-deployed across all 11 accounts at ~0.244, all bleeding -2.5%, SL too far at 0.164.
    "BINANCE:FETUSDT": {"long"},           # 2026-04-13 audit: -2.5% x 11 accts, SL too wide
}


def _normalize_blocklist_symbol(symbol: Any) -> str:
    """Normalize a symbol for blocklist lookup (uppercase, strip)."""
    return str(symbol or "").strip().upper()


def is_symbol_blocked(symbol: str, side: str = "long") -> bool:
    """Return True if the symbol is blocked for the given side.

    Matches both the fully-qualified TradingView symbol (e.g. "BINANCE:FETUSDT")
    and the bare ticker (e.g. "FETUSDT") so callers don't have to know which form
    they are passing in.
    """
    sym = _normalize_blocklist_symbol(symbol)
    if not sym:
        return False
    side_norm = str(side or "long").strip().lower() or "long"

    # Direct match on fully-qualified key
    blocked_sides = BLOCKED_SYMBOLS.get(sym)
    if blocked_sides is None:
        # Try matching the bare ticker against any "EXCHANGE:TICKER" key
        for key, sides in BLOCKED_SYMBOLS.items():
            key_tail = key.split(":", 1)[1] if ":" in key else key
            if key_tail == sym or key == f"NYSE:{sym}" or key.endswith(f":{sym}"):
                blocked_sides = sides
                break
    if blocked_sides is None:
        return False
    return side_norm in blocked_sides


# Default stance: probation for all non-crypto unless a strategy explicitly earns
# the right to stay live. Thresholds reflect the current gap vs crypto.
NON_CRYPTO_STRATEGY_POLICY: dict[str, dict[str, Any]] = {
    "post-earnings-rev-scout": {
        "categories": {"equity"},
        "min_confidence": 0.68,
        "min_rr": 1.25,
        "min_elite_score": 55,
        "min_forward_trades": 2,
        "min_forward_wr": 0.40,
        "allow_without_forward": False,
    },
    "quality-momentum-scout": {
        "categories": {"equity"},
        "min_confidence": 0.68,
        "min_rr": 1.25,
        "min_elite_score": 55,
        "min_forward_trades": 2,
        "min_forward_wr": 0.50,
        "allow_without_forward": False,
    },
    "cot_positioning": {
        "categories": {"forex", "commodity", "futures", "bond", "equity"},
        "min_confidence": 0.55,
        "min_rr": 1.25,
        "min_elite_score": 60,
        "min_forward_trades": 20,
        "min_forward_wr": 0.35,
        "allow_without_forward": False,
    },
    "cta_tsmom_blend": {
        "categories": {"forex", "commodity", "futures", "bond", "equity"},
        "min_confidence": 0.68,
        "min_rr": 1.20,
        "min_elite_score": 58,
        "min_forward_trades": 4,
        "min_forward_wr": 0.50,
        "allow_without_forward": False,
    },
    "cta_commodity_momentum_term": {
        "categories": {"commodity", "futures"},
        "min_confidence": 0.67,
        "min_rr": 1.20,
        "min_elite_score": 58,
        "min_forward_trades": 2,
        "min_forward_wr": 0.50,
        "allow_without_forward": False,
    },
    "forex_rsi2_mean_reversion": {
        "categories": {"forex"},
        "min_confidence": 0.74,
        "min_rr": 1.40,
        "min_elite_score": 70,
        "min_forward_trades": 50,
        "min_forward_wr": 0.45,
        "allow_without_forward": False,
    },
    "carry_trade_momentum": {
        "categories": {"forex"},
        "min_confidence": 0.52,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.40,
        "allow_without_forward": True,  # New strategy, build forward record
    },
    # ── ETF strategies (new 2026-04-07) ──────────────────────────────────────
    # All start on probation (allow_without_forward=True) to build forward record.
    # Benchmarks: Antonacci dual-momentum 75%+ WR, Faber TAA ~65% WR in academic tests.
    "etf_dual_momentum": {
        "categories": {"etf"},
        "min_confidence": 0.50,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.45,
        "allow_without_forward": True,
    },
    "etf_sector_momentum": {
        "categories": {"etf"},
        "min_confidence": 0.50,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.45,
        "allow_without_forward": True,
    },
    "etf_risk_parity_rotation": {
        "categories": {"etf"},
        "min_confidence": 0.50,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.40,
        "allow_without_forward": True,
    },
    "etf_trend_following": {
        "categories": {"etf"},
        "min_confidence": 0.50,
        "min_rr": 1.50,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.45,
        "allow_without_forward": True,
    },
    # ── Futures strategies (new 2026-04-07) ──────────────────────────────────
    # CL=F removed (3.8% WR on 26 trades). Only index/metal/bond futures here.
    # Benchmarks: TSMOM 55-60% WR (Moskowitz 2012), ConnorsRSI2 73-76% WR on proxies.
    "futures_tsmom": {
        "categories": {"futures"},
        "min_confidence": 0.50,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.45,
        "allow_without_forward": True,
    },
    "futures_connors_rsi2": {
        "categories": {"futures"},
        "min_confidence": 0.55,
        "min_rr": 1.50,
        "min_elite_score": 55,
        "min_forward_trades": 5,
        "min_forward_wr": 0.55,
        "allow_without_forward": True,
    },
    "futures_cross_asset_momentum": {
        "categories": {"futures"},
        "min_confidence": 0.50,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.45,
        "allow_without_forward": True,
    },
    "futures_vol_regime_breakout": {
        "categories": {"futures"},
        "min_confidence": 0.50,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.45,
        "allow_without_forward": True,
    },
}


# ── TP/SL percentage caps by asset class ──────────────────────────────
# These are hard ceilings applied *after* strategy-level TP/SL calculation.
# Even if ATR or analyst targets suggest wider levels, these caps keep
# non-crypto picks in realistic swing-trade territory.
NON_CRYPTO_TP_SL_CAPS: dict[str, tuple[float, float]] = {
    # (max_tp_pct, max_sl_pct) relative to entry price
    # 2026-03-29: Tightened crypto caps based on SL distance analysis:
    #   SL < 1% = 60% WR, +0.48% avg | SL 2-3% = 37% WR, -5.05% avg
    #   SL > 5% = 45% WR, -16.88% avg — catastrophic tail losses
    "crypto":    (0.050, 0.020),   # 5.0% TP, 2.0% SL — data shows 2% is the quality cliff
    # 2026-04-01: Tightened from 1.5%/1.0% — forex daily ATR is 0.3-0.8%.
    # 23 closed trades at wider levels showed 4.3% WR: 22L hit SL, only 1W.
    # TP > 0.5% never gets hit on forex daily; SL > 0.5% = catastrophic drawdown.
    "forex":     (0.005, 0.004),   # 0.5% TP, 0.4% SL — achievable in 1-2 days
    "equity":    (0.080, 0.050),   # 8.0% TP, 5.0% SL
    "etf":       (0.050, 0.030),   # 5.0% TP, 3.0% SL
    "commodity": (0.030, 0.020),   # 3.0% TP, 2.0% SL (commodities move 1-3%/day)
    "futures":   (0.030, 0.020),   # 3.0% TP, 2.0% SL (aligned with commodity)
    "bond":      (0.030, 0.020),   # 3.0% TP, 2.0% SL
}


def clamp_non_crypto_tp_sl(pick: dict[str, Any]) -> dict[str, Any]:
    """Enforce asset-class TP/SL percentage caps on a pick dict.

    Mutates and returns the pick.  Works for both LONG and SHORT directions.
    Fields expected: entry_price, take_profit, stop_loss, direction,
    and one of category / asset_class / symbol for classification.
    """
    entry = _to_float(pick.get("entry_price"))
    tp = _to_float(pick.get("take_profit"))
    sl = _to_float(pick.get("stop_loss"))
    if entry <= 0 or tp <= 0 or sl <= 0:
        return pick

    category = normalize_asset_category(
        pick.get("category"),
        pick.get("symbol"),
        pick.get("asset_class"),
    )
    caps = NON_CRYPTO_TP_SL_CAPS.get(category)
    if not caps:
        return pick

    max_tp_pct, max_sl_pct = caps
    direction = str(pick.get("direction", "LONG")).upper()

    if direction == "LONG":
        max_tp = entry * (1.0 + max_tp_pct)
        max_sl = entry * (1.0 - max_sl_pct)
        if tp > max_tp:
            pick["take_profit"] = round(max_tp, 6)
        if sl < max_sl:
            pick["stop_loss"] = round(max_sl, 6)
    else:  # SHORT
        max_tp = entry * (1.0 - max_tp_pct)
        max_sl = entry * (1.0 + max_sl_pct)
        if tp < max_tp:
            pick["take_profit"] = round(max_tp, 6)
        if sl > max_sl:
            pick["stop_loss"] = round(max_sl, 6)

    # Recalculate RR if present
    new_tp = _to_float(pick.get("take_profit"))
    new_sl = _to_float(pick.get("stop_loss"))
    risk = abs(entry - new_sl)
    if risk > 0:
        pick["rr"] = round(abs(new_tp - entry) / risk, 2)
        pick["risk_reward"] = pick["rr"]

    return pick


def _to_float(value: Any) -> float:
    try:
        if value is None or value == "":
            return 0.0
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _normalize_wr(value: Any) -> float:
    wr = _to_float(value)
    return wr / 100.0 if wr > 1.0 else wr


def _normalize_strategy(value: Any) -> str:
    return str(value or "").strip().lower()


def normalize_asset_category(
    category: Any = None,
    symbol: Any = "",
    asset_class: Any = None,
) -> str:
    raw = str(category or asset_class or "").strip().lower()
    raw = {
        "stock": "equity",
        "stocks": "equity",
        "etf": "equity",
        "index": "equity",
        "fx": "forex",
    }.get(raw, raw)

    sym = str(symbol or "").upper().strip()
    if sym.endswith("=X"):
        return "forex"
    if sym in BOND_SYMBOLS:
        return "bond"
    if sym in COMMODITY_SYMBOLS:
        return "commodity"
    if raw in NON_CRYPTO_CATEGORIES:
        return raw
    if sym in FUTURES_SYMBOLS or sym.endswith("=F"):
        return "futures"
    if raw:
        return raw
    return "equity"


def is_non_crypto(
    category: Any = None,
    symbol: Any = "",
    asset_class: Any = None,
) -> bool:
    return normalize_asset_category(category, symbol, asset_class) in NON_CRYPTO_CATEGORIES


def evaluate_non_crypto_candidate(candidate: dict[str, Any], *, context: str = "live") -> dict[str, Any]:
    category = normalize_asset_category(
        candidate.get("category"),
        candidate.get("symbol"),
        candidate.get("asset_class"),
    )
    strategy = _normalize_strategy(candidate.get("strategy"))

    # Symbol blocklist check (applies to both crypto and non-crypto so FETUSDT
    # LONG-only blocks land here too). Runs before any category short-circuit.
    direction = str(candidate.get("direction", "LONG")).lower()
    if is_symbol_blocked(candidate.get("symbol", ""), direction):
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": "symbol_blocklisted_paper_audit_2026_04_13",
        }

    if category not in NON_CRYPTO_CATEGORIES:
        return {
            "allowed": True,
            "category": category,
            "strategy": strategy,
            "reason": "not_non_crypto",
        }

    if not strategy:
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": "missing_strategy",
        }

    policy = NON_CRYPTO_STRATEGY_POLICY.get(strategy)
    if not policy:
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": "strategy_on_probation",
        }

    if category not in policy["categories"]:
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": f"category_{category}_not_approved",
        }

    if candidate.get("paper_trade"):
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": "paper_trade_only",
        }

    if context == "smart_picks" and candidate.get("has_conflict"):
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": "conflicting_non_crypto_signal",
        }

    confidence = _to_float(candidate.get("confidence"))
    if confidence < policy["min_confidence"]:
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": f"confidence_below_{policy['min_confidence']:.2f}",
        }

    rr = max(
        _to_float(candidate.get("rr")),
        _to_float(candidate.get("rr_ratio")),
        _to_float(candidate.get("risk_reward")),
    )
    if rr and rr < policy["min_rr"]:
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": f"rr_below_{policy['min_rr']:.2f}",
        }

    elite_score = max(_to_float(candidate.get("elite_score")), _to_float(candidate.get("score")))
    if elite_score and elite_score < policy["min_elite_score"]:
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": f"elite_below_{policy['min_elite_score']:.0f}",
        }

    forward_trades = int(
        max(
            _to_float(candidate.get("strat_fwd_trades")),
            _to_float(candidate.get("forward_trades")),
            _to_float(candidate.get("history_trades")),
        )
    )
    forward_wr = max(
        _normalize_wr(candidate.get("strat_fwd_wr")),
        _normalize_wr(candidate.get("forward_wr")),
        _normalize_wr(candidate.get("history_wr")),
    )

    if forward_trades < policy["min_forward_trades"]:
        if not policy.get("allow_without_forward", False):
            return {
                "allowed": False,
                "category": category,
                "strategy": strategy,
                "reason": f"forward_sample_below_{policy['min_forward_trades']}",
            }
    elif forward_wr < policy["min_forward_wr"]:
        return {
            "allowed": False,
            "category": category,
            "strategy": strategy,
            "reason": f"forward_wr_below_{policy['min_forward_wr']:.2f}",
        }

    return {
        "allowed": True,
        "category": category,
        "strategy": strategy,
        "reason": "approved_non_crypto_strategy",
    }
