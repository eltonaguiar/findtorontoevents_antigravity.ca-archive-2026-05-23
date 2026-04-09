"""
Python mirror of audit_dashboard/hc_filter.js — v3 9-gate High Conviction filter.

Backtest validated: 94.9% train WR / 91.9% test WR on 3,429 closed trades.
Keep in sync when JS changes — run `python tools/validate_dashboard_parity.py`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping, Optional

_REPO = Path(__file__).resolve().parents[1]
_CONFIG_PATH = _REPO / "config" / "hc_gate_params.json"

_PARAMS_CACHE: dict[str, Any] | None = None

_EMBEDDED_DEFAULTS: dict[str, Any] = {
    "scoreAbsoluteFloor": 40,
    "scoreCompoundFloor": 50,
    "scoreCompoundTrustMin": 8,
    "trustTierBlacklist": ["SANDBOX", "UNPROVEN", "DEMOTED"],
    "trustScoreMinCrypto": 6,
    "trustScoreMinOther": 5,
    "forwardTradesMin": 5,
    "forwardWRMinPct": 45,
    "confidenceMax": 0.90,
    "confidenceFwdTradesMax": 20,
    "confidenceExtremeMax": 0.95,
    "confidenceExtremeFwdTradesMax": 30,
    "longBlockedInBear": True,
    "bearRegimes": ["bear", "trending_down", "crash", "distribution"],
    "shortBlockedInBull": True,
    "bullRegimes": ["bull", "trending_up", "strong_bull"],
    "shortInBullRequiresProven": True,
    "rejectWalkForwardFailing": True,
    "independentGroupsMin": 3,
    "tierSABypassIndependentConsensus": False,
    "signalGroups": {
        "ml_engine": [
            "alpha_engine", "alpha_engine_fast", "ml_crypto_pred", "ml_crypto_pred_v12",
            "mercury2", "predictions", "crypto_ml_edge", "dna_winner_picks",
        ],
        "technical": [
            "luxalgo_filters", "rapid_fire", "breakout_b_ml", "breakout_c_spike",
            "baby_strats_forward", "tsmom_strategy", "super_signals",
        ],
        "regime_group": [
            "regime_terminal", "battleground", "quan_engine", "fear_greed_contrarian",
        ],
        "prediction_market": [
            "pm_whale_signals", "pm_kalshi_signals", "prediction_market_consensus",
            "pm_momentum_signals",
        ],
        "copy_trader": [
            "copy_trader_highscore", "copy_trader_intel", "copy_trader_clones",
            "copy_trader_consensus",
        ],
        "ai_challenge": [
            "ai_challenge_antigravity", "ai_challenge_grok", "ai_challenge_mercury",
            "claude_gainer_st", "chatgpt_combined", "kimi_riseoftheclaw",
        ],
        "fundamentals": [
            "pead_earnings_drift", "quality_minus_junk", "quality_value", "earnings_drift",
        ],
    },
    "corrPairs": {
        "ETHUSDT": ["SOLUSDT", "AVAXUSDT", "NEARUSDT"],
        "SOLUSDT": ["ETHUSDT", "AVAXUSDT", "NEARUSDT"],
        "BTCUSDT": ["ETHUSDT", "BNBUSDT"],
        "BNBUSDT": ["BTCUSDT"],
        "AVAXUSDT": ["ETHUSDT", "SOLUSDT"],
        "NEARUSDT": ["ETHUSDT", "SOLUSDT"],
    },
}


def _num(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def reset_params_cache() -> None:
    global _PARAMS_CACHE
    _PARAMS_CACHE = None


def get_hc_gate_params() -> dict[str, Any]:
    global _PARAMS_CACHE
    if _PARAMS_CACHE is not None:
        return _PARAMS_CACHE
    merged = dict(_EMBEDDED_DEFAULTS)
    if _CONFIG_PATH.exists():
        try:
            raw = json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
            raw.pop("_doc", None)
            merged.update(raw)
        except Exception:
            pass
    _PARAMS_CACHE = merged
    return merged


def _corr_same_direction_blocked(
    symbol: str,
    direction: str,
    passed_registry: dict[str, str],
    corr_pairs: dict[str, list[str]],
) -> bool:
    u = symbol.upper()
    if not u or u not in corr_pairs:
        return False
    for other in corr_pairs[u]:
        ou = str(other).upper()
        if passed_registry.get(ou) == direction:
            return True
    return False


def count_independent_groups(pick: Mapping[str, Any], groups: dict[str, list[str]]) -> int:
    raw = pick.get("source_systems") or pick.get("agreeing_sources") or ""
    if isinstance(raw, list):
        sources = [
            re.sub(r"_(standalone|live_signals|signal_tracking)$", "", s.strip().lower())
            for s in raw
        ]
    else:
        sources = [s.strip().lower() for s in re.split(r"[,;|]", str(raw)) if s.strip()]
    if not sources:
        return 0
    seen: set[str] = set()
    for src in sources:
        for gname, members in groups.items():
            if gname in seen:
                continue
            for m in members:
                if m.lower() in src:
                    seen.add(gname)
                    break
    return len(seen)


def passes_high_conviction_pick(
    pick: Mapping[str, Any] | None,
    *,
    passed_registry: dict[str, str] | None = None,
) -> bool:
    """Same logic as passesHighConvictionPick() in audit_dashboard/hc_filter.js (v3).

    If ``passed_registry`` is set (symbol UPPER -> direction UPPER), Gate 9 correlation runs.
    If ``None`` (default), Gate 9 is skipped — matches JS when globalThis._hcPassedSyms is unset.
    """
    p = pick or {}
    params = get_hc_gate_params()

    sc = _num(p.get("score"))
    trust = _num(p.get("trust_score") or p.get("trust_score_1"))
    trust_tier = str(p.get("trust_tier") or "").upper()
    fwd_wr = _num(p.get("strat_fwd_wr") or p.get("forward_wr"))
    if fwd_wr > 1.5:
        fwd_wr = fwd_wr / 100.0
    raw_fwd_n = p.get("strat_fwd_trades") if p.get("strat_fwd_trades") is not None else p.get("forward_trades", 0)
    fwd_n = int(_num(raw_fwd_n))
    cf = _num(p.get("confidence"))
    if cf > 1:
        cf = cf / 100.0
    direction = str(p.get("direction") or p.get("signal_type") or "LONG").upper()
    regime = str(
        p.get("regime_at_entry") or p.get("market_regime") or p.get("regime") or ""
    ).lower()
    asset_class = str(p.get("asset_class") or p.get("asset_class_type") or "").upper()
    if asset_class in ("STOCKS", "PENNY_STOCK", "EQUITIES"):
        asset_class = "EQUITY"
    if asset_class == "COMMODITIES":
        asset_class = "COMMODITY"
    if not asset_class:
        asset_class = "CRYPTO"

    # GATE 1
    if sc < params.get("scoreAbsoluteFloor", 40):
        return False
    if sc < params.get("scoreCompoundFloor", 50) and trust < params.get("scoreCompoundTrustMin", 8):
        return False

    # GATE 2
    bl = [s.upper() for s in (params.get("trustTierBlacklist") or [])]
    if trust_tier in bl:
        return False

    # GATE 3
    if fwd_n < params.get("forwardTradesMin", 5):
        return False
    if fwd_wr < (params.get("forwardWRMinPct", 45) / 100.0):
        return False

    # GATE 4
    trust_floor = params.get("trustScoreMinCrypto", 6) if asset_class == "CRYPTO" else params.get("trustScoreMinOther", 5)
    if trust < trust_floor:
        return False

    # GATE 5
    cx_max = params.get("confidenceExtremeMax", 0.95)
    cx_fwd = params.get("confidenceExtremeFwdTradesMax", 30)
    if cf > cx_max and fwd_n < cx_fwd:
        return False
    c_max = params.get("confidenceMax", 0.90)
    c_fwd = params.get("confidenceFwdTradesMax", 20)
    if cf > c_max and fwd_n < c_fwd:
        return False

    # GATE 6
    bear_list = params.get("bearRegimes", ["bear", "trending_down", "crash", "distribution"])
    bull_list = params.get("bullRegimes", ["bull", "trending_up", "strong_bull"])
    if params.get("longBlockedInBear") and direction == "LONG":
        for br in bear_list:
            if br in regime:
                return False
    if params.get("shortBlockedInBull") and direction == "SHORT":
        for bu in bull_list:
            if bu in regime:
                if params.get("shortInBullRequiresProven") and trust_tier != "PROVEN":
                    return False

    # GATE 7
    wf = str(p.get("wf_verdict") or p.get("wf_verdict_class") or p.get("walk_forward_verdict") or "").upper()
    if params.get("rejectWalkForwardFailing") and wf == "FAILING":
        return False

    # GATE 8
    ig_min = int(params.get("independentGroupsMin", 0))
    if ig_min > 0:
        raw_src = p.get("source_systems") or p.get("agreeing_sources") or ""
        has_sources = (isinstance(raw_src, list) and len(raw_src) > 0) or (
            isinstance(raw_src, str) and raw_src.strip()
        )
        if has_sources:
            ngrp = count_independent_groups(p, params.get("signalGroups", {}))
            if ngrp < ig_min:
                return False

    # GATE 9
    if passed_registry is not None:
        sym_u = str(p.get("symbol") or "").upper()
        cp = params.get("corrPairs") or {}
        if isinstance(cp, dict) and _corr_same_direction_blocked(
            sym_u, direction, passed_registry, cp
        ):
            return False

    return True


def filter_high_conviction_ordered(
    picks: list[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Python mirror of filterHighConvictionOrdered() — preserves Gate 9 batch semantics."""
    reg: dict[str, str] = {}
    out: list[dict[str, Any]] = []
    for raw in picks:
        if not isinstance(raw, dict):
            continue
        p = dict(raw)
        if passes_high_conviction_pick(p, passed_registry=reg):
            sym_u = str(p.get("symbol") or "").upper()
            d = str(p.get("direction") or p.get("signal_type") or "LONG").upper()
            if sym_u:
                reg[sym_u] = d
            out.append(p)
    return out


def passes_high_conviction_heuristics_only(pick: Mapping[str, Any] | None) -> bool:
    """Alias for v3 — all logic is gate-based now, no tier shortcut."""
    return passes_high_conviction_pick(pick)


def passes_high_conviction_with_stamped_tier(
    pick: Mapping[str, Any] | None, tier: str | None
) -> bool:
    """Dashboard behavior if hf_conviction_tier were set from the classifier output."""
    p = dict(pick or {})
    if tier in ("S", "A", "B"):
        p["hf_conviction_tier"] = tier
    return passes_high_conviction_pick(p)
