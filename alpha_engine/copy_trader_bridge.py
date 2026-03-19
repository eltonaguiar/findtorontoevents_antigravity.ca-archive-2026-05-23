#!/usr/bin/env python3
"""
copy_trader_bridge.py - Bridge copy_trader_intel picks into Alpha Engine
========================================================================
Reads the 226+ picks from copy_trader_intel/data/active_picks.json,
applies directional filters (LONG >= 0.70, SHORT >= 0.90 confidence),
enriches with extracted strategy metadata, and returns them in the
same format that scanner.py expects.

Every bridged pick is tagged forward_test_only=True so it does NOT
affect live capital until validated.
"""

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# Paths relative to this file (alpha_engine/)
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_COPY_INTEL_DIR = os.path.join(_THIS_DIR, "..", "copy_trader_intel", "data")

COPY_INTEL_PICKS_FILE = os.path.join(_COPY_INTEL_DIR, "active_picks.json")
EXTRACTED_STRATEGIES_FILE = os.path.join(_COPY_INTEL_DIR, "extracted_strategies.json")

# Directional confidence thresholds (proven: LONGs have 69.4% WR)
LONG_MIN_CONFIDENCE = 0.70
SHORT_MIN_CONFIDENCE = 0.90


def _load_json(path: str) -> Any:
    """Load a JSON file, return None on failure."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _build_strategy_lookup(extracted: dict) -> Dict[str, dict]:
    """Build a lookup from strategy_id -> strategy metadata."""
    lookup: Dict[str, dict] = {}
    if not extracted or not isinstance(extracted, dict):
        return lookup
    for strat in extracted.get("strategies", []):
        sid = strat.get("strategy_id", "")
        if sid:
            lookup[sid] = strat
            # Also index by source_label for fuzzy matching
            label = strat.get("source_label", "")
            if label:
                lookup[label] = strat
    return lookup


def _normalize_direction(pick: dict) -> str:
    """Extract normalised direction from a pick."""
    direction = str(pick.get("direction", pick.get("signal_type", ""))).upper()
    if direction in ("BUY", "LONG"):
        return "LONG"
    if direction in ("SELL", "SHORT"):
        return "SHORT"
    return direction


def _enrich_pick(pick: dict, strategy_meta: Optional[dict]) -> dict:
    """Return a new pick dict in alpha_engine active_picks format."""
    direction = _normalize_direction(pick)
    confidence = float(pick.get("confidence", 0) or 0)
    ml_score = pick.get("ml_score")

    enriched = {
        "id": pick.get("id", ""),
        "strategy": pick.get("strategy", ""),
        "symbol": pick.get("symbol", ""),
        "category": pick.get("category", "crypto"),
        "signal_type": "BUY" if direction == "LONG" else "SELL",
        "direction": direction,
        "entry_price": pick.get("entry_price"),
        "entry_date": pick.get("entry_date", datetime.now(timezone.utc).strftime("%Y-%m-%d")),
        "take_profit": pick.get("take_profit"),
        "stop_loss": pick.get("stop_loss"),
        "confidence": confidence,
        "ml_score": ml_score,
        "exit_price": None,
        "exit_date": None,
        "exit_reason": None,
        "pnl_pct": None,
        "pnl_dollar": None,
        "status": pick.get("status", "OPEN"),
        "hold_days": None,
        "allocation": float(pick.get("allocation", 150) or 150),
        "position_sizing": "copy_trader",
        "risk_per_trade_pct": float(pick.get("risk_per_trade_pct", 0.02) or 0.02),
        # Forward-test gate
        "forward_test_only": True,
        "source": "copy_trader_intel",
        "source_system": "copy_trader_intel",
        # Carry over copy-trader-specific fields
        "elite_score": pick.get("elite_score", int(confidence * 100)),
        "elite_grade": pick.get("elite_grade", ""),
        "consensus_count": pick.get("consensus_count", 1),
        "consensus_sources": pick.get("consensus_sources", []),
        "cross_exchange_consensus": pick.get("cross_exchange_consensus", False),
        "trader_address": pick.get("trader_address", ""),
        "trader_pnl": pick.get("trader_pnl"),
        "forward_trades": pick.get("forward_trades"),
        "forward_wr": pick.get("forward_wr"),
        "forward_validated": pick.get("forward_validated", False),
        "reason": pick.get("reason", ""),
        "max_safe_leverage": pick.get("max_safe_leverage", 1.0),
        "timestamp": pick.get("timestamp", datetime.now(timezone.utc).isoformat()),
    }

    # Enrich with extracted strategy metadata if available
    if strategy_meta:
        rules = strategy_meta.get("rules", {})
        perf = strategy_meta.get("expected_performance", {})
        enriched["strategy_meta"] = {
            "strategy_id": strategy_meta.get("strategy_id", ""),
            "description": strategy_meta.get("description", ""),
            "tp_pct": rules.get("tp_pct"),
            "sl_pct": rules.get("sl_pct"),
            "max_leverage": rules.get("max_leverage"),
            "typical_hold_hours": rules.get("typical_hold_hours"),
            "expected_wr": perf.get("win_rate"),
            "profit_factor": perf.get("profit_factor"),
        }

    return enriched


def get_copy_trader_picks() -> List[dict]:
    """
    Main entry point for scanner.py.

    Returns a list of filtered, enriched picks from the copy_trader_intel
    pipeline, ready to be appended to the alpha engine signals list.

    Filters:
      - LONG picks: confidence >= 0.70  (proven 69.4% WR)
      - SHORT picks: confidence >= 0.90  (higher bar)
      - Status must be OPEN
      - Must have entry_price, take_profit, stop_loss
    """
    raw_picks = _load_json(COPY_INTEL_PICKS_FILE)
    if not raw_picks or not isinstance(raw_picks, list):
        print("  [COPY TRADER BRIDGE] No picks found in copy_trader_intel/data/active_picks.json")
        return []

    extracted = _load_json(EXTRACTED_STRATEGIES_FILE) or {}
    strat_lookup = _build_strategy_lookup(extracted)

    filtered: List[dict] = []
    skipped_low_conf = 0
    skipped_short = 0
    skipped_incomplete = 0

    for pick in raw_picks:
        if not isinstance(pick, dict):
            continue

        # Must be OPEN
        if str(pick.get("status", "")).upper() != "OPEN":
            continue

        # Must have valid pricing
        entry = pick.get("entry_price")
        tp = pick.get("take_profit")
        sl = pick.get("stop_loss")
        if not entry or not tp or not sl:
            skipped_incomplete += 1
            continue

        direction = _normalize_direction(pick)
        confidence = float(pick.get("confidence", 0) or 0)

        # Directional confidence filter
        if direction == "LONG" and confidence < LONG_MIN_CONFIDENCE:
            skipped_low_conf += 1
            continue
        elif direction == "SHORT" and confidence < SHORT_MIN_CONFIDENCE:
            skipped_short += 1
            continue
        elif direction not in ("LONG", "SHORT"):
            skipped_incomplete += 1
            continue

        # Look up extracted strategy metadata for enrichment
        strategy_name = pick.get("strategy", "")
        strat_meta = strat_lookup.get(strategy_name)
        if not strat_meta:
            # Try fuzzy: strip prefix and match on label
            for prefix in ("copy_hl_", "copy_hl_lb_", "copy_okx_", "copy_bybit_", "copy_bitget_", "copy_bingx_"):
                if strategy_name.startswith(prefix):
                    label = strategy_name[len(prefix):]
                    strat_meta = strat_lookup.get(label)
                    if strat_meta:
                        break

        enriched = _enrich_pick(pick, strat_meta)
        filtered.append(enriched)

    print(f"  [COPY TRADER BRIDGE] {len(filtered)} picks passed filters "
          f"(from {len(raw_picks)} total | "
          f"skipped: {skipped_low_conf} low-conf LONG, {skipped_short} low-conf SHORT, "
          f"{skipped_incomplete} incomplete)")

    return filtered


if __name__ == "__main__":
    picks = get_copy_trader_picks()
    print(f"\nTotal bridged picks: {len(picks)}")
    for p in picks[:5]:
        print(f"  {p['symbol']:12s} {p['direction']:5s} conf={p['confidence']:.2f} "
              f"strategy={p['strategy']} forward_test_only={p['forward_test_only']}")
