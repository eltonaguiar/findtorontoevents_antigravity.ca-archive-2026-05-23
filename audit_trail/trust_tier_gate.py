"""
Trust-Tier Rating Gate + Statistical Utilities
================================================

Proposed 2026-04-11 in docs/RATING_SYSTEM_ENHANCEMENT_2026-04-11.md.

This module provides three helpers that the rest of the scoring stack can
call as it moves toward a unified StrategyRating. None of them are opt-in by
default — the gate starts in SHADOW mode so we can observe what it WOULD
reject before flipping it on.

Peer-bus convergence finding (2026-04-09/10):
- PROVEN tier:    22.7% of volume,  69.1% WR,  +692.2% PnL
- PROBATION tier: 66.3% of volume,  41.8% WR,  -93.3% PnL
- SANDBOX tier:    6.2% of volume,  27.5% WR,  -347.4% PnL

The trust-tier blacklist already exists in alpha_engine/conviction_stack.py
and config/hc_gate_params.json but is only enforced on the HC path. This
helper promotes it to the universal admission path.

Env var controls:
    TRUST_TIER_STRICT = "shadow"  (default)  log-only, do not reject
                      = "1"                  hard reject blacklisted tiers
                      = "0"                  disable entirely (legacy)

Reference: agent bus messages from cursor-hc-audit, cursor-hc-filter-v3,
kimi-quant-review, kimi-hc-fix, and docs/SESSION_REPORT_2026-04-10_OPUS-4.6_EDGE-AUDIT.md.
"""
from __future__ import annotations

import logging
import math
import os
from typing import Any, Iterable, Optional

log = logging.getLogger(__name__)

# Trust tiers that should never be admitted to production volume.
# Mirrors trustTierBlacklist in config/hc_gate_params.json and the rejection
# list in alpha_engine/conviction_stack.py:793.
DEFAULT_BLACKLIST = frozenset(
    {"SANDBOX", "UNPROVEN", "PROBATION", "DEMOTED", "BANNED", "UNTRUSTED"}
)

# Counter for how many picks each mode has seen in the current process.
# Useful for dashboards and shadow-mode observability.
_counters: dict[str, int] = {
    "total": 0,
    "shadow_would_reject": 0,
    "strict_rejected": 0,
    "admitted": 0,
    "missing_trust": 0,
}


def _extract_trust_tier(pick: dict) -> str:
    """Normalize the trust_tier field across the many names producers use."""
    raw = (
        pick.get("trust_tier")
        or pick.get("trust_label")
        or pick.get("trustTier")
        or pick.get("trustLabel")
        or pick.get("trust")
        or ""
    )
    return str(raw).upper().strip()


def trust_tier_admits(
    pick: dict,
    blacklist: Optional[Iterable[str]] = None,
    mode: Optional[str] = None,
) -> tuple[bool, str]:
    """Return (admitted, reason) per the TRUST_TIER_STRICT env var.

    Modes:
        shadow (default) - always admit, but log+count what WOULD be rejected
        1                - hard reject blacklisted tiers
        0                - disable entirely (legacy behavior)

    Unknown/missing trust_tier is treated as UNPROVEN (the safer default).
    """
    _counters["total"] += 1
    bl = frozenset(str(x).upper() for x in (blacklist or DEFAULT_BLACKLIST))
    effective_mode = (mode or os.environ.get("TRUST_TIER_STRICT", "shadow")).lower()

    trust = _extract_trust_tier(pick)
    if not trust:
        trust = "UNPROVEN"
        _counters["missing_trust"] += 1

    if effective_mode == "0":
        _counters["admitted"] += 1
        return True, "trust_gate_disabled"

    if trust not in bl:
        _counters["admitted"] += 1
        return True, f"trust_tier_ok({trust})"

    # Blacklisted tier.
    if effective_mode == "shadow":
        _counters["shadow_would_reject"] += 1
        log.info(
            "TRUST_TIER_SHADOW would_reject symbol=%s strategy=%s trust=%s source=%s",
            pick.get("symbol", ""),
            pick.get("strategy", ""),
            trust,
            pick.get("source_system", pick.get("source", "")),
        )
        return True, f"shadow_would_reject({trust})"

    # strict mode (1) — hard reject
    _counters["strict_rejected"] += 1
    return False, f"trust_tier_blacklist({trust})"


def get_counters() -> dict[str, int]:
    """Return a copy of the shadow/strict counters for dashboards."""
    return dict(_counters)


def reset_counters() -> None:
    """Zero the counters. Useful for scan-boundary reporting."""
    for k in _counters:
        _counters[k] = 0


def wilson_lower_95(wins: int, n: int) -> float:
    """Wilson score lower bound at 95% confidence for a binomial proportion.

    Inverts the classic point-estimate problem: a strategy with 100% WR on
    n=2 has wilson_lower_95 = 0.094, not 1.0. A strategy with 60% WR on
    n=100 has wilson_lower_95 = 0.50 (still positive). This is the correct
    quantity to gate on, not the raw WR.
    """
    if n <= 0:
        return 0.0
    z = 1.96
    phat = wins / n
    denom = 1.0 + (z * z) / n
    center = (phat + (z * z) / (2.0 * n)) / denom
    margin = z * math.sqrt((phat * (1.0 - phat) / n) + (z * z) / (4.0 * n * n)) / denom
    return max(0.0, center - margin)


def halves_drift_pp(
    trades: list[dict],
    outcome_key: str = "status",
    win_values: Iterable[str] = ("WON", "WIN", "TP_HIT", "CLOSED_TP"),
) -> tuple[float, int, int, float, float]:
    """Split closed trades into first-half / second-half by insertion order
    and return (|h1_wr - h2_wr| * 100, h1_n, h2_n, h1_wr, h2_wr).

    Curve-fit detector: if the returned drift is > 15pp, the strategy's
    historical "edge" lived in one period and is not stable across time.
    The caller decides what to do with the flag; this function only measures.

    Expected: trades sorted by closed_at ascending. If the caller has a
    different sort key, pass a pre-sorted list.
    """
    n = len(trades)
    if n < 10:
        return 0.0, 0, 0, 0.0, 0.0
    wv = {str(v).upper() for v in win_values}
    mid = n // 2
    h1 = trades[:mid]
    h2 = trades[mid:]

    def _wr(xs: list[dict]) -> float:
        if not xs:
            return 0.0
        wins = sum(1 for t in xs if str(t.get(outcome_key, "")).upper() in wv)
        return wins / len(xs)

    h1_wr = _wr(h1)
    h2_wr = _wr(h2)
    drift = abs(h1_wr - h2_wr) * 100.0
    return drift, len(h1), len(h2), h1_wr, h2_wr


def is_stable_by_halves(
    trades: list[dict],
    max_drift_pp: float = 15.0,
    **halves_kwargs: Any,
) -> tuple[bool, float]:
    """Convenience: returns (stable, drift_pp). stable=True if drift<=threshold."""
    drift, h1_n, h2_n, _, _ = halves_drift_pp(trades, **halves_kwargs)
    if h1_n == 0 or h2_n == 0:
        # Not enough data to judge — stable by default (fail open).
        return True, drift
    return drift <= max_drift_pp, drift


__all__ = [
    "DEFAULT_BLACKLIST",
    "trust_tier_admits",
    "get_counters",
    "reset_counters",
    "wilson_lower_95",
    "halves_drift_pp",
    "is_stable_by_halves",
]
