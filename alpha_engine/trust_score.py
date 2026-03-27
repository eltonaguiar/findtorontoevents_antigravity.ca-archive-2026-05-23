"""
TRUST SCORE (0-10) — Simple, transparent quality rating.

Unlike elite_score (complex, 15+ components, anti-predictive mid-range),
trust_score is designed to be:
- Simple: 4 components, each 0-3 points
- Transparent: user can see exactly why a pick scored high/low
- Verified: each component is backed by our closed picks data
- Actionable: TRUST >= 7 = trade, < 7 = skip

Components (based on verified predictive power from 500+ closed picks):
1. Freshness (+2 max): fresh signals are more valuable than stale ones
2. Symbol Historical Edge (+3 max): some symbols consistently win
3. Multi-Source Agreement (+3 max): independent methodologies agreeing
4. Regime Alignment (+2 max): pick direction matches market regime
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"


def compute_trust_score(pick, strategy_perf=None, regime=None, closed_picks=None):
    """Compute trust score 0-10 for a single pick."""
    score = 0
    breakdown = {}

    # --- Component 1: Freshness (0-1) ---
    ts = pick.get("timestamp") or pick.get("created_at") or pick.get("scan_timestamp")
    freshness = 0
    if ts:
        try:
            ts_str = str(ts).replace("Z", "+00:00")
            if "T" not in ts_str and " " in ts_str:
                ts_str = ts_str.replace(" ", "T")
            dt = datetime.fromisoformat(ts_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age_hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
            if age_hours < 1:
                freshness = 2
            elif age_hours < 4:
                freshness = 1
        except (ValueError, TypeError):
            pass
    score += freshness
    breakdown["freshness"] = freshness

    # --- Component 2: Symbol Historical Edge (0-3) ---
    symbol_edge = 0
    strategy = pick.get("strategy", "")
    symbol = pick.get("symbol", "")

    if strategy_perf and strategy in strategy_perf:
        sp = strategy_perf[strategy]
        wr = sp.get("win_rate", 0)
        trades = sp.get("closed_picks", sp.get("total_trades", 0))
        if trades >= 10 and wr >= 0.60:
            symbol_edge = 3
        elif trades >= 5 and wr >= 0.50:
            symbol_edge = 2
        elif trades >= 5 and wr >= 0.40:
            symbol_edge = 1

    # Proven ML strategies always get max symbol edge
    PROVEN = {
        "ml_enhanced_BNBUSDT_15m_B_lightgbm",
        "ml_enhanced_FETUSDT_1d_B_lightgbm",
        "ml_enhanced_RENDERUSDT_1h_D_ensemble_stack",
        "ml_enhanced_RENDERUSDT_4h_D_ensemble_stack",
        "copy_hl_NMTD_25M",
    }
    if strategy in PROVEN:
        symbol_edge = 3

    score += symbol_edge
    breakdown["symbol_edge"] = symbol_edge

    # --- Component 3: Multi-Source Agreement (0-3) ---
    agreement = 0
    agree_count = (
        pick.get("source_count")
        or pick.get("agreement_count")
        or pick.get("cross_system_agreement_count")
        or 0
    )
    extra = pick.get("extra", {}) or {}
    if isinstance(extra, str):
        try:
            extra = json.loads(extra)
        except (json.JSONDecodeError, TypeError):
            extra = {}

    # Check for multi-source agreement.
    # Some pipelines under-populate agreement_count but do preserve merged
    # source lineage, so use the broader lineage as a fallback signal.
    source_systems = (
        pick.get("pm_source_systems")
        or pick.get("source_systems")
        or extra.get("sources")
        or []
    )
    if isinstance(source_systems, str):
        source_systems = [s.strip() for s in source_systems.split(",") if s.strip()]
    unique_source_count = len(
        {str(s).strip() for s in source_systems if str(s).strip()}
    )

    consensus = extra.get("consensus_count") or pick.get("source_count") or agree_count
    if consensus >= 3 or unique_source_count >= 5:
        agreement = 3
    elif consensus >= 2 or unique_source_count >= 3:
        agreement = 2
    elif consensus >= 1 or unique_source_count >= 2:
        agreement = 1

    # Boost if multiple independent methodologies agree
    has_ml = pick.get("ml_score") is not None and pick.get("ml_score", 0) > 0.5
    has_copy = "copy" in strategy.lower() or "clone" in strategy.lower()
    has_technical = bool(extra.get("htf_bias") and extra.get("htf_bias") != "neutral")
    independent_sources = sum([bool(has_ml), bool(has_copy), bool(has_technical)])
    if independent_sources >= 2:
        agreement = max(agreement, 2)

    score += agreement
    breakdown["agreement"] = agreement

    # --- Component 4: Regime Alignment (0-2) ---
    regime_pts = 0
    direction = (pick.get("signal_type", "") or pick.get("direction", "")).upper()
    pick_regime = (
        regime
        or pick.get("regime_at_entry")
        or pick.get("htf_bias")
        or extra.get("fast_regime")
        or extra.get("regime")
        or "UNKNOWN"
    )
    pick_regime_upper = str(pick_regime).upper()

    if direction in ("BUY", "LONG"):
        if any(r in pick_regime_upper for r in ("BULL", "STRONG_BULL", "MARKUP")):
            regime_pts = 2
        elif any(
            r in pick_regime_upper for r in ("CHOP", "RANG", "NEUTRAL", "UNKNOWN")
        ):
            regime_pts = 1
        # BEAR + LONG = 0
    elif direction in ("SELL", "SHORT"):
        if any(
            r in pick_regime_upper
            for r in ("BEAR", "STRONG_BEAR", "MARKDOWN", "CAPITULATION")
        ):
            regime_pts = 2
        elif any(
            r in pick_regime_upper for r in ("CHOP", "RANG", "NEUTRAL", "UNKNOWN")
        ):
            regime_pts = 1
        # BULL + SHORT = 0

    score += regime_pts
    breakdown["regime_alignment"] = regime_pts

    # --- Labels ---
    if score >= 8:
        label = "EXCELLENT"
    elif score >= 7:
        label = "TRUSTWORTHY"
    elif score >= 5:
        label = "MODERATE"
    elif score >= 3:
        label = "LOW"
    else:
        label = "AVOID"

    return {
        "trust_score": score,
        "trust_breakdown": breakdown,
        "trust_label": label,
    }


def enrich_picks_with_trust_score(picks, strategy_perf=None, regime=None):
    """Tag every pick with trust_score, trust_breakdown, trust_label."""
    if strategy_perf is None:
        perf_path = DATA_DIR / "strategy_performance.json"
        if perf_path.exists():
            try:
                strategy_perf = json.loads(perf_path.read_text(encoding="utf-8"))
            except Exception:
                strategy_perf = {}
        else:
            strategy_perf = {}

    for pick in picks:
        result = compute_trust_score(pick, strategy_perf, regime)
        pick["trust_score"] = result["trust_score"]
        pick["trust_breakdown"] = result["trust_breakdown"]
        pick["trust_label"] = result["trust_label"]

    return picks


if __name__ == "__main__":
    import sys

    sys.stdout = open(
        sys.stdout.fileno(), mode="w", encoding="utf-8", closefd=False, errors="replace"
    )

    active = json.loads((DATA_DIR / "active_picks.json").read_text(encoding="utf-8"))
    enriched = enrich_picks_with_trust_score(active)

    from collections import Counter

    labels = Counter(p.get("trust_label", "?") for p in enriched)
    print(f"Trust Score Distribution ({len(enriched)} picks):")
    for label, count in sorted(labels.items()):
        print(f"  {label}: {count}")

    trustworthy = [p for p in enriched if p.get("trust_score", 0) >= 7]
    print(f"\nTrustworthy (>= 7): {len(trustworthy)} picks")
    for p in sorted(trustworthy, key=lambda x: -x.get("trust_score", 0))[:10]:
        print(
            f"  {p['trust_score']:2d} {p.get('symbol', '?'):12s} {p.get('trust_label', '')} | {p.get('trust_breakdown', {})}"
        )
