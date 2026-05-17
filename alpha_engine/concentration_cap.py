"""Concentration cap check for active picks (per-symbol + HHI).

Addresses the COMMODITY CT=F 75.6% / COT over-emission phantom-edge
pattern (PR #961 falsification audit) and mimo's per-class concentration
proposal — using verified-only thresholds and a clean, namespaced caller
contract.

Pure-function module. No global state. Single entry point::

    passes_concentration_cap(asset_class, symbol, active_picks)
        -> tuple[bool, str]   # (allow, reason_if_blocked)

Default policy::

    CRYPTO     max_per_symbol_pct=10  (lowered 15→10, 2026-05-17, APEUSDT gap-risk)
    COMMODITY  max_per_symbol_pct=30
    EQUITY     max_per_symbol_pct=10
    ETF        max_per_symbol_pct=15
    FOREX      max_per_symbol_pct=20
    BOND       max_per_symbol_pct=25
    FUTURES    max_per_symbol_pct=20

Counts are over currently-active picks for that asset class. If the new
pick would push the symbol's share above ``max_per_symbol_pct``, the
caller MUST reject before sizing.

Intentionally sidecar (no production caller in this commit).

Wiring Plan (per CLAUDE.md Wire-Up Rule):
    Target caller: ``audit_trail/quality_gates.py::passes_active_gate``.
    Pick dict has ``asset_class`` and ``symbol`` already; the
    ``active_picks`` snapshot is reachable via
    ``alpha_engine/data/active_picks.json``. Expected wire-up PR after
    #961 (COT dedup) merges so COMMODITY counts reflect post-dedup
    reality, not the 75.6% CT=F over-emission artifact.

NFA. Read-only.
"""
from __future__ import annotations
from collections import Counter
from typing import Iterable

DEFAULT_CAPS_PCT: dict[str, int] = {
    # 2026-05-17: CRYPTO lowered 15→10. ml_enhanced_APEUSDT_* had 7 correlated
    # SHORT variants open simultaneously when APEUSDT gapped 110% — all hit the
    # same exit at $0.2098 for -100% to -111% losses each. At 10% cap a symbol
    # is limited to ~5 picks per 50 active, reducing family-correlation gap risk.
    "CRYPTO": 10,
    "COMMODITY": 30,
    "EQUITY": 10,
    "ETF": 15,
    "FOREX": 20,
    "BOND": 50,     # 2026-05-15 M-013: raised 25→50 (BOND n small; single strategy OK)
    "FUTURES": 30,  # 2026-05-15 M-013: raised 20→30 (FUTURES still accumulating n)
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
    applying the cap; this prevents the off-by-one race where the Nth
    pick that pushes share past the cap still gets in.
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
