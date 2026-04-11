"""Forward-only trust gate — the version of the trust tier classifier that
does not depend on backtest data.

Peer finding r(BT,Fwd)=-0.91 (from repo's own backtest_forward_correlation.json)
confirms that backtest ranking is inversely predictive of forward performance
in this codebase. This gate is the validated correct design.

Gate B-alt (forward-only baseline):
    fwd_trades >= 15
    fwd_wr >= 0.52
    fwd_pf >= 1.3
    fwd_max_dd <= 0.15
    fwd_window_days >= 30

A-exception (forward-only exceptional, skips the window requirement):
    fwd_trades >= 25
    fwd_wr >= 0.65
    fwd_pf >= 1.8
    fwd_max_dd <= 0.10

Lower tiers follow stamp_pick_quality.py conventions:
    WATCH   fwd_trades >= 5 AND fwd_wr >= 0.45
    MONITOR fwd_trades >= 3 OR fwd_wr >= 0.35
    AVOID   fwd_trades >= 5 AND fwd_wr < 0.35
    UNKNOWN otherwise
"""
from __future__ import annotations

from enum import Enum


class TrustTier(str, Enum):
    PROVEN = "PROVEN"
    WATCH = "WATCH"
    MONITOR = "MONITOR"
    AVOID = "AVOID"
    UNKNOWN = "UNKNOWN"


GATE_B_ALT = {
    "fwd_trades": 15,
    "fwd_wr": 0.52,
    "fwd_pf": 1.3,
    "fwd_max_dd": 0.15,
    "fwd_window_days": 30,
}

A_EXCEPTION = {
    "fwd_trades": 25,
    "fwd_wr": 0.65,
    "fwd_pf": 1.8,
    "fwd_max_dd": 0.10,
}


def _passes_gate_b_alt(stats: dict) -> bool:
    return (
        stats.get("fwd_trades", 0) >= GATE_B_ALT["fwd_trades"]
        and stats.get("fwd_wr", 0.0) >= GATE_B_ALT["fwd_wr"]
        and stats.get("fwd_pf", 0.0) >= GATE_B_ALT["fwd_pf"]
        and stats.get("fwd_max_dd", 1.0) <= GATE_B_ALT["fwd_max_dd"]
        and stats.get("fwd_window_days", 0) >= GATE_B_ALT["fwd_window_days"]
    )


def _passes_a_exception(stats: dict) -> bool:
    return (
        stats.get("fwd_trades", 0) >= A_EXCEPTION["fwd_trades"]
        and stats.get("fwd_wr", 0.0) >= A_EXCEPTION["fwd_wr"]
        and stats.get("fwd_pf", 0.0) >= A_EXCEPTION["fwd_pf"]
        and stats.get("fwd_max_dd", 1.0) <= A_EXCEPTION["fwd_max_dd"]
    )


def classify_strategy(stats: dict) -> TrustTier:
    """Classify a single (asset_class, strategy) rollup row into a tier."""
    trades = stats.get("fwd_trades", 0)
    wr = stats.get("fwd_wr", 0.0)

    if _passes_gate_b_alt(stats) or _passes_a_exception(stats):
        return TrustTier.PROVEN
    # Fewer than 5 trades with suspiciously high WR → insufficient data, treat as UNKNOWN
    if trades < 5 and wr >= A_EXCEPTION["fwd_wr"]:
        return TrustTier.UNKNOWN
    if trades >= 5 and wr >= 0.45:
        return TrustTier.WATCH
    if trades >= 5 and wr < 0.35:
        return TrustTier.AVOID
    if trades >= 3 or wr >= 0.35:
        return TrustTier.MONITOR
    return TrustTier.UNKNOWN
