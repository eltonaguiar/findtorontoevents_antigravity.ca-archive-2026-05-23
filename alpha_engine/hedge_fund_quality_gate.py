"""Hedge-fund-grade quality gate — per-asset-class rejection rules.

Opt-in sidecar. No existing code path calls this by default; wire it at the
execution step (not generation) per feedback_gate_at_execution_not_generation.

Rules derived from tools/edge_by_asset_class.py on the 3,500-row closed
ledger (audit_dashboard/data/dashboard_data.json). Full derivation and
statistics in reports/HEDGE_FUND_EDGE_FINDINGS_2026_04_22.md.

Typical use:

    from alpha_engine.hedge_fund_quality_gate import passes_hedge_fund_gate
    ok, reason = passes_hedge_fund_gate(pick)
    if not ok:
        skip(pick, reason=reason)

Every rejection returns a specific reason string so the rejection reason
propagates to the audit log and downstream dashboards.
"""
from __future__ import annotations

from typing import Any

# ───────────────── CRYPTO rules ─────────────────
# These four symbols account for roughly 170 pct-pnl of the 195 pct-pnl
# lifetime drawdown on crypto (n=233 / 1650 = 14% of volume).
CRYPTO_BANNED_SYMBOLS = frozenset({
    "DOGEUSDT", "OPUSDT", "LINKUSDT", "ADAUSDT",
})
# Strategies with a large sample and realized negative PF.
CRYPTO_BANNED_STRATEGIES = frozenset({
    "macd_rsi_confluence",
})
# Confidence band that is the single worst performing bucket on crypto
# (882 picks, 53% of crypto volume, WR 29.9%, PF 0.69). Half-open interval.
CRYPTO_CONFIDENCE_DEAD_BAND = (0.60, 0.70)

# ───────────────── EQUITY rules ─────────────────
# Equity SHORTs are a tiny historical sample (n=4) and went 0/3. Equity LONG
# has realized PF 1.49, so the asymmetric rule matches the evidence.
EQUITY_ALLOWED_DIRECTIONS = frozenset({"LONG", "BUY"})
EQUITY_BANNED_SYMBOLS = frozenset({"AAPL"})
EQUITY_BANNED_STRATEGIES = frozenset({"Classic Momentum"})

# ───────────────── COMMODITY rules ─────────────────
# cta_commodity_momentum_term has PF 0.02 on n=46 — mechanical failure.
COMMODITY_BANNED_STRATEGIES = frozenset({"cta_commodity_momentum_term"})
# Confidence under 0.70 has PF 0.20-0.43 across 214 picks. Above 0.70
# (371 picks) has PF 1.34. Clear structural break.
COMMODITY_CONFIDENCE_MIN = 0.70

# ───────────────── FOREX rules ─────────────────
# Symbols with realized PF below 0.50 on n >= 44 each.
FOREX_BANNED_SYMBOLS = frozenset({
    "AUDUSD=X", "CADJPY=X", "EURJPY=X", "EURUSD=X",
})

# ───────────────── ETF rules ─────────────────
ETF_BANNED_SYMBOLS = frozenset({"IWM", "GLD"})

# ───────────────── BOND rules ─────────────────
# Sample too small (n=17) for structural claims. Allow all.


def _ac(pick: dict[str, Any]) -> str:
    ac = str(pick.get("asset_class") or pick.get("category") or "").upper().strip()
    return {"ETFS": "ETF", "BONDS": "BOND", "COMMODITIES": "COMMODITY", "STOCKS": "EQUITY"}.get(ac, ac)


def _direction(pick: dict[str, Any]) -> str:
    return str(pick.get("signal_type") or pick.get("direction") or "").upper().strip()


def _confidence(pick: dict[str, Any]) -> float | None:
    v = pick.get("confidence")
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _strategy(pick: dict[str, Any]) -> str:
    return str(pick.get("strategy") or "").strip()


def _symbol(pick: dict[str, Any]) -> str:
    return str(pick.get("symbol") or "").upper().strip()


def passes_hedge_fund_gate(pick: dict[str, Any]) -> tuple[bool, str]:
    """Return (True, "OK") or (False, reason).

    Rules are per-AC, empirically derived from the 3,500-row closed ledger.
    See reports/HEDGE_FUND_EDGE_FINDINGS_2026_04_22.md for every threshold's
    sample size and realized PF / WR.
    """
    ac = _ac(pick)
    sym = _symbol(pick)
    strat = _strategy(pick)
    direction = _direction(pick)
    conf = _confidence(pick)

    if ac == "CRYPTO":
        if sym in CRYPTO_BANNED_SYMBOLS:
            return False, f"HF_GATE: CRYPTO banned symbol {sym} (lifetime PF < 0.50 on n>=52)"
        if strat in CRYPTO_BANNED_STRATEGIES:
            return False, f"HF_GATE: CRYPTO banned strategy {strat} (PF 0.72 on n=92)"
        lo, hi = CRYPTO_CONFIDENCE_DEAD_BAND
        if conf is not None and lo <= conf < hi:
            return False, f"HF_GATE: CRYPTO confidence {conf:.3f} in dead band [{lo:.2f},{hi:.2f}) (PF 0.69 on n=882)"
        return True, "OK"

    if ac == "EQUITY":
        if direction and direction not in EQUITY_ALLOWED_DIRECTIONS:
            return False, f"HF_GATE: EQUITY {direction} rejected (LONG-only historical edge; SHORT n=4 went 0/3)"
        if sym in EQUITY_BANNED_SYMBOLS:
            return False, f"HF_GATE: EQUITY banned symbol {sym} (PF 0.69 on n=15)"
        if strat in EQUITY_BANNED_STRATEGIES:
            return False, f"HF_GATE: EQUITY banned strategy {strat} (PF 0.92 on n=39)"
        return True, "OK"

    if ac == "COMMODITY":
        if strat in COMMODITY_BANNED_STRATEGIES:
            return False, f"HF_GATE: COMMODITY banned strategy {strat} (PF 0.02 on n=46)"
        if conf is not None and conf < COMMODITY_CONFIDENCE_MIN:
            return False, f"HF_GATE: COMMODITY confidence {conf:.3f} < {COMMODITY_CONFIDENCE_MIN} (PF 0.20-0.43 below; PF 1.34 above)"
        return True, "OK"

    if ac == "FOREX":
        if sym in FOREX_BANNED_SYMBOLS:
            return False, f"HF_GATE: FOREX banned symbol {sym} (lifetime PF < 0.50 on n>=44)"
        return True, "OK"

    if ac == "ETF":
        if sym in ETF_BANNED_SYMBOLS:
            return False, f"HF_GATE: ETF banned symbol {sym} (PF < 0.85)"
        return True, "OK"

    # BOND or unknown — too small / unhandled. Allow.
    return True, "OK"


def why_rejected(pick: dict[str, Any]) -> str | None:
    """Return the rejection reason if rejected, else None."""
    ok, reason = passes_hedge_fund_gate(pick)
    return None if ok else reason


def batch_evaluate(picks: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate a batch and return summary counters."""
    kept, rejected = 0, 0
    by_ac: dict[str, dict[str, int]] = {}
    reasons: dict[str, int] = {}
    for p in picks:
        ok, reason = passes_hedge_fund_gate(p)
        ac = _ac(p) or "UNKNOWN"
        by_ac.setdefault(ac, {"kept": 0, "rejected": 0})
        if ok:
            kept += 1
            by_ac[ac]["kept"] += 1
        else:
            rejected += 1
            by_ac[ac]["rejected"] += 1
            reasons[reason] = reasons.get(reason, 0) + 1
    return {
        "total": len(picks),
        "kept": kept,
        "rejected": rejected,
        "by_asset_class": by_ac,
        "rejection_reasons": dict(sorted(reasons.items(), key=lambda kv: -kv[1])),
    }


__all__ = [
    "passes_hedge_fund_gate",
    "why_rejected",
    "batch_evaluate",
    # Exposed for tests and for callers that want to inspect / override rules.
    "CRYPTO_BANNED_SYMBOLS", "CRYPTO_BANNED_STRATEGIES", "CRYPTO_CONFIDENCE_DEAD_BAND",
    "EQUITY_ALLOWED_DIRECTIONS", "EQUITY_BANNED_SYMBOLS", "EQUITY_BANNED_STRATEGIES",
    "COMMODITY_BANNED_STRATEGIES", "COMMODITY_CONFIDENCE_MIN",
    "FOREX_BANNED_SYMBOLS",
    "ETF_BANNED_SYMBOLS",
]
