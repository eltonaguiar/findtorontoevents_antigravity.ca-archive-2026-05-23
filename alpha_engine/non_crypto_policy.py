from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


# ── Fix B / C: re-entry cooldown + daily session cap ──────────────────────────
_DATA_DIR = Path(__file__).resolve().parent / "data"
_RECENT_EXITS_PATH = _DATA_DIR / "recent_exits.json"
_CLOSED_PICKS_PATH = _DATA_DIR / "closed_picks.json"
_ACTIVE_PICKS_PATH = _DATA_DIR / "active_picks.json"

_COOLDOWN_SL_MIN = 60
_COOLDOWN_TP_MIN = 15


def _load_json(path: Path) -> Any:
    try:
        if not path.exists():
            return None
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _write_json_atomic(path: Path, data: Any) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)
        tmp.replace(path)
    except Exception:
        pass


def record_recent_exit(symbol: str, exit_kind: str, exit_ts: Optional[str] = None) -> None:
    """Write/update recent_exits.json with the latest SL/TP/EXPIRED exit for a symbol.

    Called from the outcome resolver at resolution time. Safe on missing file.
    """
    if not symbol:
        return
    kind = (exit_kind or "").upper()
    if kind not in ("SL", "TP", "EXPIRED"):
        # Best-effort normalization from exit_reason strings
        if "SL" in kind:
            kind = "SL"
        elif "TP" in kind:
            kind = "TP"
        elif "TIME" in kind or "EXPIR" in kind:
            kind = "EXPIRED"
        else:
            return
    ts = exit_ts or datetime.now(timezone.utc).isoformat()
    data = _load_json(_RECENT_EXITS_PATH) or {}
    if not isinstance(data, dict):
        data = {}
    data[str(symbol).upper()] = {"last_exit_ts": ts, "last_exit_kind": kind}
    _write_json_atomic(_RECENT_EXITS_PATH, data)


def is_symbol_cooling_down(symbol: str, now: Optional[datetime] = None) -> dict[str, Any]:
    """Check whether a symbol is in a re-entry cooldown window.

    Returns a dict {"blocked": bool, "reason": str, "minutes_since": float|None}.
    SL cools for 60min; TP cools for 15min. EXPIRED does not cool.
    """
    if not symbol:
        return {"blocked": False, "reason": "", "minutes_since": None}
    data = _load_json(_RECENT_EXITS_PATH) or {}
    entry = data.get(str(symbol).upper()) if isinstance(data, dict) else None
    if not entry:
        return {"blocked": False, "reason": "", "minutes_since": None}
    try:
        last = datetime.fromisoformat(str(entry.get("last_exit_ts", "")).replace("Z", "+00:00"))
    except Exception:
        return {"blocked": False, "reason": "", "minutes_since": None}
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    _now = now or datetime.now(timezone.utc)
    if _now.tzinfo is None:
        _now = _now.replace(tzinfo=timezone.utc)
    delta_min = (_now - last).total_seconds() / 60.0
    kind = str(entry.get("last_exit_kind", "")).upper()
    if kind == "SL" and delta_min < _COOLDOWN_SL_MIN:
        return {"blocked": True, "reason": f"cooldown_sl_{int(_COOLDOWN_SL_MIN - delta_min)}min_left", "minutes_since": delta_min}
    if kind == "TP" and delta_min < _COOLDOWN_TP_MIN:
        return {"blocked": True, "reason": f"cooldown_tp_{int(_COOLDOWN_TP_MIN - delta_min)}min_left", "minutes_since": delta_min}
    return {"blocked": False, "reason": "", "minutes_since": delta_min}


def count_trades_today(now: Optional[datetime] = None) -> int:
    """Count picks entered today (UTC day) across active + closed ledgers."""
    _now = now or datetime.now(timezone.utc)
    if _now.tzinfo is None:
        _now = _now.replace(tzinfo=timezone.utc)
    today = _now.date().isoformat()
    count = 0
    for path in (_CLOSED_PICKS_PATH, _ACTIVE_PICKS_PATH):
        data = _load_json(path)
        picks = []
        if isinstance(data, list):
            picks = data
        elif isinstance(data, dict):
            picks = data.get("picks") or data.get("active") or []
        for p in picks:
            if not isinstance(p, dict):
                continue
            entry_ts = (
                p.get("entry_date")
                or p.get("entry_time")
                or p.get("created_at")
                or p.get("timestamp")
                or ""
            )
            if not entry_ts:
                continue
            if str(entry_ts)[:10] == today:
                count += 1
    return count


def is_daily_cap_reached(now: Optional[datetime] = None) -> dict[str, Any]:
    """Block when count_trades_today >= MAX_TRADES_PER_DAY (default 3)."""
    try:
        cap = int(os.environ.get("MAX_TRADES_PER_DAY", "3"))
    except Exception:
        cap = 3
    n = count_trades_today(now=now)
    if n >= cap:
        return {"blocked": True, "reason": "daily_cap_reached", "count": n, "cap": cap}
    return {"blocked": False, "reason": "", "count": n, "cap": cap}


def check_emission_gates(symbol: str, now: Optional[datetime] = None) -> dict[str, Any]:
    """Unified gate: cooldown + daily cap. Returns status dict.

    Callers at the pick-emission path should invoke this and, if blocked, tag
    the pick with status="cooldown_blocked" or status="daily_cap_reached".
    """
    cap = is_daily_cap_reached(now=now)
    if cap.get("blocked"):
        return {"blocked": True, "status": "daily_cap_reached", "reason": cap["reason"], "detail": cap}
    cool = is_symbol_cooling_down(symbol, now=now)
    if cool.get("blocked"):
        return {"blocked": True, "status": "cooldown_blocked", "reason": cool["reason"], "detail": cool}
    return {"blocked": False, "status": "ok", "reason": "", "detail": {"daily": cap, "cooldown": cool}}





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
        "min_confidence": 0.60,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.35,
        "allow_without_forward": True,  # 2026-04-19: Allow on probation to build forward record
        # ORIGINAL was min_forward_trades=50 (impossible gate — strategy can never
        # accumulate 50 trades if blocked at every scan). Lowered to 5 + probation
        # so the strategy can actually build a forward history. Backtest claim:
        # 57.6% WR on 118 trades (Connors RSI2 mean reversion), so the edge exists.
        # Also lowered min_confidence 0.74→0.60, min_rr 1.40→1.20, min_elite_score 70→50
        # to align with other probationary forex strategies.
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
    # Faber TAA (10-month / 200-day SMA) — Faber, JoWM 2007/2013/2020.
    # Published edge: Sharpe ~0.76, MaxDD ~-17%, avg-win/loss ~2.3, PF ~1.4,
    # per-trade WR ~45%. Baseline confidence 0.55 reflects moderate Sharpe;
    # min_rr 1.0 because exit is SMA-trail (no fixed TP), and forward gate
    # opens at 5 trades / 40% WR while we build a forward record.
    "etf_faber_tactical": {
        "categories": {"etf"},
        "min_confidence": 0.55,
        "min_rr": 1.0,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.40,
        "allow_without_forward": True,  # New strategy, build forward record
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
    # ── Bond strategies (new 2026-04-16) ──────────────────────────────────────
    # Connors & Alvarez (2008) "Short Term Trading Strategies That Work" Ch. 7.
    # Published edge: TLT 2002-2018 → WR 73%, PF 2.1, avg hold 4d, Sharpe 1.1.
    # Probation gate: 0.55 forward WR (18pt margin under 73% claim).
    "bond_connors_rsi2": {
        "categories": {"bond"},
        "min_confidence": 0.60,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.55,  # Aligns with Connors 73% claim, 18pt margin
        "allow_without_forward": True,
    },
    # ── Commodity TSMOM (Moskowitz, Ooi & Pedersen 2012) ────────────────────
    # 12-month time-series momentum on commodity futures with vol-targeted
    # sizing.  Conservative forward-WR floor (0.45) sits below the published
    # Sharpe to allow the strategy to build live track record on probation.
    "commodity_tsmom_12m": {
        "categories": {"commodity", "futures"},
        "min_confidence": 0.55,
        "min_rr": 1.20,
        "min_elite_score": 50,
        "min_forward_trades": 5,
        "min_forward_wr": 0.45,  # Below the published Sharpe but conservative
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
    # 2026-04-19: WIDENED from (0.005, 0.004) to (0.0075, 0.005) — aligned with
    # production_scanner.py TP_CAP_FOREX=0.0075 / SL_CAP_FOREX=0.005 and config.py
    # CATEGORY_RISK forex TP=0.0075. Previous 0.5%/0.4% caps were the tightest of
    # four conflicting cap locations and silently overrode the wider settings in
    # those files, preventing picks from ever reaching TP.
    "forex":     (0.0075, 0.005),  # 0.75% TP, 0.5% SL — aligned with production_scanner.py & config.py
    # 2026-04-19: WIDENED from (0.005, 0.004). Forex daily ATR 0.3-0.8% means
    # 0.5%/0.4% caps were triggering on noise, preventing picks from ever
    # reaching TP. All three forex cap locations now aligned at 0.75%/0.5%.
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

    # Fix B + C: emission gates — re-entry cooldown + daily session cap.
    # Applied before strategy policy checks so any non-crypto pick is blocked
    # when the symbol just exited or the daily cap is reached.
    try:
        gate = check_emission_gates(str(candidate.get("symbol") or ""))
        if gate.get("blocked"):
            return {
                "allowed": False,
                "category": category,
                "strategy": strategy,
                "reason": gate.get("reason") or gate.get("status") or "emission_gate_blocked",
                "status": gate.get("status"),
            }
    except Exception:
        pass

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
