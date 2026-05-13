"""Concentration cap check for active picks (per-symbol + HHI).

Pure-function module. No global state. Single entry point::

    passes_concentration_cap(asset_class, symbol, active_picks)
        -> tuple[bool, str]   # (allow, reason_if_blocked)

Default policy::

    CRYPTO     max_per_symbol_pct=15
    COMMODITY  max_per_symbol_pct=30
    EQUITY     max_per_symbol_pct=10
    ETF        max_per_symbol_pct=15
    FOREX      max_per_symbol_pct=20
    BOND       max_per_symbol_pct=25
    FUTURES    max_per_symbol_pct=20

Counts are over currently-active picks for that asset class. If the new
pick would push the symbol's share above the cap, the caller MUST reject
before sizing.

Intentionally sidecar; wired opt-in via env flag CONCENTRATION_CAP_ENABLED
inside ``audit_trail/quality_gates.py::passes_active_gate``.

Wiring Plan (per CLAUDE.md Wire-Up Rule):
    Caller: ``audit_trail/quality_gates.py::passes_active_gate``.
    Activation env flag CONCENTRATION_CAP_ENABLED. Active-picks snapshot
    flows through the 30s TTL cache helper in quality_gates.py.
    Default-OFF until #961 (COT dedup) lands so COMMODITY counts reflect
    post-dedup reality, not the 75.6% CT=F over-emission artefact.

NFA. Read-only.
"""
from __future__ import annotations
from collections import Counter
from typing import Iterable

DEFAULT_CAPS_PCT: dict[str, int] = {
    "CRYPTO": 15,
    "COMMODITY": 30,
    "EQUITY": 10,
    "ETF": 15,
    "FOREX": 20,
    "BOND": 25,
    "FUTURES": 20,
}

MIN_ACTIVE_FOR_CAP = 10  # below this, do not apply cap (avoids cold-start lockout)


def _class_of(p: dict) -> str:
    return (p.get("asset_class") or "").upper()


def _sym_of(p: dict) -> str:
    return (p.get("symbol") or "").upper()


def class_symbol_counts(active_picks: Iterable[dict],
                        asset_class: str) -> Counter:
    """Return Counter of symbols among active picks for the given class."""
    ac = (asset_class or "").upper()
    return Counter(_sym_of(p) for p in active_picks if _class_of(p) == ac)


def share_pct(counts: Counter, symbol: str) -> float:
    total = sum(counts.values())
    if total == 0:
        return 0.0
    return 100.0 * counts.get((symbol or "").upper(), 0) / total


def passes_concentration_cap(asset_class: str,
                             symbol: str,
                             active_picks: Iterable[dict],
                             caps_pct: dict[str, int] | None = None,
                             min_active: int = MIN_ACTIVE_FOR_CAP
                             ) -> tuple[bool, str]:
    """Return (allow, reason). Reason is '' when allow=True.

    Counts the NEW pick optimistically (i.e. as if already added) before
    applying the cap; prevents off-by-one race.
    """
    caps = caps_pct or DEFAULT_CAPS_PCT
    ac = (asset_class or "").upper()
    sym = (symbol or "").upper()
    cap = caps.get(ac)
    if cap is None:
        return True, ""
    counts = class_symbol_counts(active_picks, ac)
    total_after = sum(counts.values()) + 1
    if total_after < min_active:
        return True, ""
    sym_after = counts.get(sym, 0) + 1
    share_after = 100.0 * sym_after / total_after
    if share_after > cap:
        return False, (
            f"concentration_cap_blocked: {ac}/{sym} would be "
            f"{share_after:.1f}% > {cap}% cap (n={sym_after}/{total_after})"
        )
    return True, ""


def class_hhi(active_picks: Iterable[dict], asset_class: str) -> float:
    """Herfindahl-Hirschman Index (0-10000) for symbol concentration.

    >2500 = highly concentrated. <1500 = diversified.
    """
    counts = class_symbol_counts(active_picks, asset_class)
    total = sum(counts.values())
    if total == 0:
        return 0.0
    shares = [100.0 * v / total for v in counts.values()]
    return sum(s * s for s in shares)


def class_hhi_verdict(hhi: float) -> str:
    if hhi >= 2500:
        return "HIGH_CONCENTRATION"
    if hhi >= 1500:
        return "MODERATE_CONCENTRATION"
    return "DIVERSIFIED"
