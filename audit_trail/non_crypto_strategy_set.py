"""
Non-Crypto Strategy Set — Quant-Grade Scoring Adjustments (2026-04-07)

Computes score adjustments for non-crypto picks (EQUITY, FOREX, COMMODITY, FUTURES, ETF)
based on:
  1. Multi-source consensus (2+ independent systems agreeing = highest conviction)
  2. R:R quality gate (high-conviction non-crypto should have R:R >= 1.5)
  3. Proven source tier (goldmine_stocks 67% WR, stocks_competition 79% WR)
  4. FOREX correlation awareness (DXY-based regime for forex pairs)
  5. Commodity vs equity signal differentiation

Why this matters (quant rationale):
  - FOREX/EQUITY have poor historical WR (30-35%) vs COMMODITY (58%) on this system
  - The bad WR comes from unfiltered signals using crypto-optimized strategies
  - Multi-source consensus dramatically improves WR by requiring independent agreement
  - This module gates non-crypto picks to only the highest-conviction signals

Called from: audit_trail/quality_gates.py → _apply_score_penalties()
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple


# ── Proven non-crypto source tiers ──────────────────────────────────────────
# Based on closed-pick analysis (as of 2026-04-05/07 audit)
_NC_TIER_1_SOURCES = frozenset({
    "stocks_competition",       # 79.2% WR, PF 3.76 (elite equity)
    "non_crypto_consensus",     # Cross-system consensus = highest conviction
    "non_crypto_enhanced",      # Consensus + TA validated
})

_NC_TIER_2_SOURCES = frozenset({
    "goldmine_stocks",          # 67% WR, +1.17% avg PnL (proven equity)
    "smart_money",              # Institutional analyst picks
    "proven_strategies",        # Walk-forward validated
})

_NC_TIER_3_SOURCES = frozenset({
    "multi_asset_copytrader",   # 55.7% WR on forex/commodity (2026-04-05)
    "cta_replicator",           # CTA-replicated futures/commodity
    "fast_stocks_competition",  # Fast-cycle equity competition
})

_NC_ALL_PROVEN = _NC_TIER_1_SOURCES | _NC_TIER_2_SOURCES | _NC_TIER_3_SOURCES

# Asset classes that require special non-crypto handling
_NC_ASSET_CLASSES = frozenset({
    "EQUITY", "STOCK", "FOREX", "COMMODITY", "FUTURES", "ETF", "BOND"
})

# Forex pairs with known directional bias based on USD strength
# (positive = bullish USD pair, negative = bearish USD pair)
_USD_PAIRS_LONG = frozenset({"USDCAD=X", "USDJPY=X", "USDCHF=X", "USD"})
_USD_PAIRS_SHORT = frozenset({"EURUSD=X", "GBPUSD=X", "AUDUSD=X", "NZDUSD=X"})


def _float(val: Any, default: float = 0.0) -> float:
    """Safe float conversion."""
    try:
        return float(val or 0)
    except (TypeError, ValueError):
        return default


def _is_non_crypto(pick: Dict[str, Any]) -> bool:
    """Return True if the pick is a non-crypto instrument."""
    ac = str(pick.get("asset_class", "") or pick.get("category", "") or "").upper()
    sym = str(pick.get("symbol", "") or "").upper()
    if ac in _NC_ASSET_CLASSES:
        return True
    # Symbol-based heuristics
    if "=X" in sym or "=F" in sym:
        return True
    return False


def _compute_rr(pick: Dict[str, Any]) -> float:
    """Compute risk:reward ratio from pick geometry."""
    entry = _float(pick.get("entry_price", 0))
    tp = _float(pick.get("take_profit", 0))
    sl = _float(pick.get("stop_loss", 0))
    direction = str(pick.get("direction", "LONG") or "LONG").upper()
    if entry <= 0 or tp <= 0 or sl <= 0:
        return 0.0
    if direction in ("LONG", "BUY"):
        # For LONG: TP must be above entry, SL must be below entry
        if tp <= entry or sl >= entry:
            return 0.0
        reward = tp - entry
        risk = entry - sl
    else:
        # For SHORT: TP must be below entry, SL must be above entry
        if tp >= entry or sl <= entry:
            return 0.0
        reward = entry - tp
        risk = sl - entry
    if risk <= 0:
        return 0.0
    return reward / risk


def compute_non_crypto_strategy_set_adjustment(
    pick: Dict[str, Any],
) -> Tuple[float, List[str]]:
    """
    Compute score delta and reason tags for a non-crypto pick.

    Returns:
        (delta, tags) — delta is added to score; tags are appended to penalties list
    """
    if not _is_non_crypto(pick):
        return 0.0, []

    delta = 0.0
    tags: List[str] = []
    source = str(pick.get("source_system", pick.get("source", "")) or "").lower()
    ac = str(pick.get("asset_class", "") or pick.get("category", "") or "UNKNOWN").upper()
    direction = str(pick.get("direction", "LONG") or "LONG").upper()

    # ── 1. Source tier bonus (additive on top of _SOURCE_SYSTEM_SCORES) ──────
    # _SOURCE_SYSTEM_SCORES already handles the main source bonus. This adds a
    # secondary "non-crypto proven source" classification bonus.
    if source in _NC_TIER_1_SOURCES:
        delta += 8
        tags.append(f"nc_tier1_source({source}):+8")
    elif source in _NC_TIER_2_SOURCES:
        delta += 5
        tags.append(f"nc_tier2_source({source}):+5")
    elif source in _NC_TIER_3_SOURCES:
        delta += 3
        tags.append(f"nc_tier3_source({source}):+3")

    # ── 2. Multi-source agreement bonus ─────────────────────────────────────
    # Cross-system consensus is the single best predictor for non-crypto wins.
    # agreement_count, consensus_count, or source_count >= 2 signals multi-system.
    agreement = max(
        int(pick.get("agreement_count") or 0),
        int(pick.get("consensus_count") or 0),
        int(pick.get("source_count") or 0),
        len(pick.get("agreeing_systems") or []),
        len(pick.get("agreeing_sources") or []),
        len(pick.get("source_systems") or []) if isinstance(pick.get("source_systems"), list) else 0,
    )
    # non_crypto_consensus source always implies consensus
    if source in ("non_crypto_consensus", "non_crypto_enhanced") and agreement < 2:
        agreement = 2  # conservative floor for consensus-generated picks

    if agreement >= 4:
        delta += 18
        tags.append(f"nc_consensus(n={agreement}):+18")
    elif agreement >= 3:
        delta += 12
        tags.append(f"nc_consensus(n={agreement}):+12")
    elif agreement >= 2:
        delta += 8
        tags.append(f"nc_consensus(n={agreement}):+8")

    # ── 3. R:R quality gate ──────────────────────────────────────────────────
    # Non-crypto HF-grade picks should have R:R >= 1.5 (vs 1.2 crypto minimum).
    # A R:R >= 2.0 is considered high-conviction.
    rr = _compute_rr(pick)
    if rr >= 2.5:
        delta += 10
        tags.append(f"nc_rr_high({rr:.2f}):+10")
    elif rr >= 2.0:
        delta += 7
        tags.append(f"nc_rr_good({rr:.2f}):+7")
    elif rr >= 1.5:
        delta += 4
        tags.append(f"nc_rr_ok({rr:.2f}):+4")
    elif 0 < rr < 1.2:
        delta -= 10
        tags.append(f"nc_rr_poor({rr:.2f}):-10")

    # ── 4. Forward win rate bonus for the pick's strategy ───────────────────
    # Picks whose strategy has proven forward WR >= 55% on non-crypto get bonus.
    fwd_wr = _float(pick.get("strat_fwd_wr") or pick.get("forward_wr"))
    fwd_trades = int(pick.get("strat_fwd_trades") or pick.get("forward_trades") or 0)
    if fwd_trades >= 10:
        if fwd_wr >= 0.65:
            delta += 12
            tags.append(f"nc_fwd_wr({fwd_wr:.0%},n={fwd_trades}):+12")
        elif fwd_wr >= 0.55:
            delta += 8
            tags.append(f"nc_fwd_wr({fwd_wr:.0%},n={fwd_trades}):+8")
        elif fwd_wr < 0.40 and fwd_trades >= 20:
            delta -= 10
            tags.append(f"nc_fwd_wr_low({fwd_wr:.0%},n={fwd_trades}):-10")

    # ── 5. Asset-class specific adjustments ──────────────────────────────────

    if ac in ("EQUITY", "STOCK"):
        # Equity picks should be directionally aligned with broad market.
        # We proxy this with the htf_bias field if available.
        htf = str(pick.get("htf_bias", "") or "").upper()
        if direction in ("LONG", "BUY") and htf in ("BULL", "BULLISH", "UP"):
            delta += 5
            tags.append("nc_equity_htf_aligned:+5")
        elif direction in ("SHORT", "SELL") and htf in ("BEAR", "BEARISH", "DOWN"):
            delta += 5
            tags.append("nc_equity_htf_aligned:+5")

    elif ac == "FOREX":
        # FOREX has poor overall WR (30.6%) — require slightly higher confidence.
        conf = _float(pick.get("confidence", 0))
        if conf >= 0.70:
            delta += 5
            tags.append(f"nc_forex_conf({conf:.2f}):+5")
        elif 0 < conf < 0.60:
            delta -= 8
            tags.append(f"nc_forex_low_conf({conf:.2f}):-8")

    elif ac in ("COMMODITY", "FUTURES"):
        # Commodities have better WR (57.9%) — reward these picks.
        delta += 5
        tags.append("nc_commodity_class_bonus:+5")

    return delta, tags
