#!/usr/bin/env python3
"""
circuit_breaker_aggregator.py — Unified circuit breaker decision layer.

Reads three breaker state files:
  * drawdown_circuit_breaker.json
  * circuit_breaker_state.json   (portfolio)
  * macro_circuit_breaker.json

Returns a single unified decision so production_scanner.py only needs one call.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_DIR = SCRIPT_DIR / "data"

DRAWDOWN_CB_PATH = DATA_DIR / "drawdown_circuit_breaker.json"
PORTFOLIO_CB_PATH = DATA_DIR / "circuit_breaker_state.json"
MACRO_CB_PATH = DATA_DIR / "macro_circuit_breaker.json"

LEVEL_ORDER = {"GREEN": 0, "YELLOW": 1, "RED": 2, "HALT": 3}

CATASTROPHIC_KEYWORDS = (
    "recession",
    "crash",
    "black swan",
    "liquidity crisis",
    "systemic failure",
    "contagion",
    "depression",
)


def _load_json(path: Path) -> dict:
    try:
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _state_age_hours(path: Path) -> float:
    state = _load_json(path)
    ts = state.get("timestamp", "") or state.get("activated_at", "")
    if not ts:
        return 999.0
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0
    except Exception:
        return 999.0


def _level_from_drawdown(state: dict) -> str:
    level = state.get("level", "CLEAR")
    if level == "CIRCUIT_BREAKER_CRITICAL":
        return "HALT"
    if level == "CIRCUIT_BREAKER_ACTIVE":
        return "RED"
    return "GREEN"


def _level_from_portfolio(state: dict) -> str:
    return state.get("level", "GREEN")


def _level_from_macro(state: dict) -> str:
    if not state.get("active", False):
        return "GREEN"
    reason = str(state.get("reason", "")).lower()
    level = state.get("level", "YELLOW")
    if any(kw in reason for kw in CATASTROPHIC_KEYWORDS):
        return "HALT"
    if level in ("RED", "HALT"):
        return level
    if level == "YELLOW":
        return "YELLOW"
    # Default active macro breaker to RED so it triggers restrictions
    return "RED"


def get_unified_breaker_state() -> dict:
    """
    Return unified circuit breaker decision across drawdown, portfolio, and macro.

    Returns:
        {
            "level": "GREEN|YELLOW|RED|HALT",
            "max_picks": int,
            "min_confidence": float,
            "reasons": [str],
            "details": {
                "drawdown_level": str,
                "portfolio_level": str,
                "macro_level": str,
                "drawdown_state": dict,
                "portfolio_state": dict,
                "macro_state": dict,
            },
        }
    """
    dd_state = _load_json(DRAWDOWN_CB_PATH)
    pf_state = _load_json(PORTFOLIO_CB_PATH)
    macro_state = _load_json(MACRO_CB_PATH)

    dd_level = _level_from_drawdown(dd_state)
    pf_level = _level_from_portfolio(pf_state)
    macro_level = _level_from_macro(macro_state)

    # Ignore stale states (>2 hours old). 2026-04-27 fix: previously ONLY the
    # `*_level` was reset to GREEN here while the per-breaker overrides
    # (`pf_state["max_picks"]`, `min_confidence`) were still applied below via
    # min()/max() — so a 5-week-stale `circuit_breaker_state.json` with
    # level=HALT, max_picks=0, min_confidence=1.0 silently kept production
    # locked even though the aggregator reported level=GREEN. Symptom on
    # 2026-04-27: alpha_engine_fast workflow ran every 30 min successfully but
    # produced 0 new picks for ~115h; log line: "[CIRCUIT BREAKER AGGREGATOR]
    # Level: GREEN | max_picks=0 | min_conf=1.00".
    # Fix: when a state file is stale, treat it as an empty `{}` so its keys
    # don't leak into the per-breaker override step below.
    if _state_age_hours(DRAWDOWN_CB_PATH) > 2.0:
        dd_level, dd_state = "GREEN", {}
    if _state_age_hours(PORTFOLIO_CB_PATH) > 2.0:
        pf_level, pf_state = "GREEN", {}
    if _state_age_hours(MACRO_CB_PATH) > 2.0:
        macro_level, macro_state = "GREEN", {}

    levels = [dd_level, pf_level, macro_level]
    worst_level = max(levels, key=lambda x: LEVEL_ORDER.get(x, 0))

    reasons = []
    if dd_level != "GREEN":
        reasons.append(f"Drawdown: {dd_state.get('reason', dd_level)}")
    if pf_level != "GREEN":
        reasons.append(f"Portfolio: {pf_state.get('reason', pf_level)}")
    if macro_level != "GREEN":
        reasons.append(f"Macro: {macro_state.get('reason', macro_level)}")

    # Base actions by worst level
    if worst_level == "GREEN":
        max_picks, min_conf = 100, 0.55
    elif worst_level == "YELLOW":
        max_picks, min_conf = 50, 0.70
    elif worst_level == "RED":
        max_picks, min_conf = 20, 0.85
    else:  # HALT
        max_picks, min_conf = 0, 1.0

    # Apply most restrictive settings from individual breakers (stale state
    # was reset to {} above, so its overrides no longer leak in here).
    max_picks = min(
        max_picks,
        pf_state.get("max_picks", max_picks),
        macro_state.get("max_picks", max_picks),
    )
    min_conf = max(
        min_conf,
        pf_state.get("min_confidence", min_conf),
        macro_state.get("min_confidence", min_conf),
    )

    return {
        "level": worst_level,
        "max_picks": int(max_picks),
        "min_confidence": float(min_conf),
        "reasons": reasons,
        "details": {
            "drawdown_level": dd_level,
            "portfolio_level": pf_level,
            "macro_level": macro_level,
            "drawdown_state": dd_state,
            "portfolio_state": pf_state,
            "macro_state": macro_state,
        },
    }
