"""Helpers for /audit active-pick conviction signals and display tiers."""

from __future__ import annotations

from typing import Any, Dict

NEGATIVE_DISPLAY_TIERS = {"AVOID", "BANNED", "DEMOTED", "PROBATION", "SANDBOX", "UNTRUSTED"}


def _float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _ratio(value: Any) -> float:
    val = _float(value)
    if val > 1:
        return val / 100.0
    return val


def _int(value: Any) -> int:
    return int(round(_float(value)))


def _forward_wr_ratio(pick: Dict[str, Any]) -> float:
    return max(
        _ratio(pick.get("strat_fwd_wr")),
        _ratio(pick.get("strategy_fwd_wr")),
        _ratio(pick.get("forward_wr")),
    )


def _forward_trade_count(pick: Dict[str, Any]) -> int:
    return max(
        _int(pick.get("strat_fwd_total")),
        _int(pick.get("strat_fwd_trades")),
        _int(pick.get("strategy_fwd_trades")),
        _int(pick.get("forward_trades")),
        _int(pick.get("sym_track_total")),
    )


def _source_agreement_count(pick: Dict[str, Any]) -> int:
    agreement = _int(pick.get("agreement_count") or pick.get("agreement_level"))
    source_systems = pick.get("source_systems", [])
    if isinstance(source_systems, str):
        source_systems = [s.strip() for s in source_systems.split(",") if s.strip()]
    if isinstance(source_systems, (list, tuple, set)):
        agreement = max(agreement, len(source_systems))
    return agreement


def has_strong_trust_signal(pick: Dict[str, Any]) -> bool:
    """Trust counts only when a registry label is backed by usable evidence."""
    tier = str(pick.get("trust_tier") or "").upper().strip()
    trust_score = max(
        _float(pick.get("at_issue_trust_score")),
        _float(pick.get("trust_score")),
    )
    if tier in NEGATIVE_DISPLAY_TIERS:
        return False
    if trust_score >= 7:
        return True
    return tier == "PROVEN" and _forward_wr_ratio(pick) >= 0.55 and _forward_trade_count(pick) >= 10


def conviction_signal_count(pick: Dict[str, Any]) -> int:
    """Independent conviction signals for active-pick highlighting."""
    signals = 0
    score = _float(pick.get("score") or pick.get("elite_score"))
    if score >= 70:
        signals += 1
    if has_strong_trust_signal(pick):
        signals += 1
    if _forward_wr_ratio(pick) >= 0.55 and _forward_trade_count(pick) >= 10:
        signals += 1
    if _source_agreement_count(pick) >= 3:
        signals += 1
    return signals


def classify_display_tier(pick: Dict[str, Any], strong: bool | None = None) -> str:
    """Route picks into user-facing display tiers without depending on raw PROVEN alone."""
    score = _float(pick.get("score"))
    tier = str(pick.get("trust_tier") or "").upper().strip()
    forward_wr = _forward_wr_ratio(pick)
    forward_n = _forward_trade_count(pick)
    trust_ok = tier not in NEGATIVE_DISPLAY_TIERS

    if strong is None:
        strong = conviction_signal_count(pick) >= 2
    if strong and trust_ok and score >= 70 and forward_wr >= 0.65 and forward_n >= 10:
        return "ELITE"
    if trust_ok and score >= 55 and forward_wr >= 0.50 and forward_n >= 5:
        return "PREMIUM"
    if score >= 40:
        return "STANDARD"
    return "WATCH"
