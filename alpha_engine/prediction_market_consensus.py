"""
Prediction Market Consensus Engine

Aggregates signals from multiple prediction market sources:
  - Polymarket (probability + CLOB momentum)
  - Kalshi (multi-timeframe consensus)

The core idea: when MULTIPLE independent prediction market sources
agree on direction, the signal is exceptionally high-quality.
Smart money on Polymarket + regulated institutional money on Kalshi
agreeing = the strongest possible prediction market signal.

Merge rules:
  1. Cross-market agreement (Polymarket + Kalshi same direction) → STRONG
  2. Single source with high confidence → MODERATE
  3. Conflicting sources → suppress (skip or halve confidence)

Output: alpha_engine/data/prediction_market_picks.json
Auto-merges into active_picks.json when confidence >= MIN_CONFIDENCE.
"""

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data"
OUTPUT_FILE = DATA_DIR / "prediction_market_picks.json"
ACTIVE_PICKS_PATH = DATA_DIR / "active_picks.json"

# Minimum confidence to include in output
MIN_CONFIDENCE = 0.60
# Cross-source agreement bonus (added to base confidence)
CROSS_SOURCE_BONUS = 0.08
# Max confidence cap
MAX_CONFIDENCE = 0.90

# ---------------------------------------------------------------------------
# Lazy imports — avoids failures if one module has API issues
# ---------------------------------------------------------------------------

def _get_polymarket_picks():
    try:
        from alpha_engine.polymarket_signals import generate_polymarket_picks, fetch_crypto_markets
        markets = fetch_crypto_markets()
        return generate_polymarket_picks(markets)
    except Exception as e:
        logger.warning("Polymarket import failed: %s", e)
        try:
            # Fallback: read last saved file
            path = DATA_DIR / "polymarket_signals.json"
            if path.exists():
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                return data.get("picks", [])
        except Exception:
            pass
        return []


def _get_kalshi_picks():
    try:
        from alpha_engine.kalshi_signals import generate_kalshi_picks
        return generate_kalshi_picks()
    except Exception as e:
        logger.warning("Kalshi import failed: %s", e)
        try:
            path = DATA_DIR / "kalshi_signals.json"
            if path.exists():
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                return data.get("picks", [])
        except Exception:
            pass
        return []


# ---------------------------------------------------------------------------
# Consensus aggregation
# ---------------------------------------------------------------------------

def _normalize_direction(pick):
    """Normalize signal_type or direction field to LONG/SHORT."""
    st = (pick.get("signal_type") or pick.get("direction") or "").upper()
    if st in ("BUY", "LONG"):
        return "LONG"
    if st in ("SELL", "SHORT"):
        return "SHORT"
    return None


def aggregate_signals(polymarket_picks, kalshi_picks):
    """
    Aggregate Polymarket and Kalshi picks into consensus signals.

    Process:
    1. Group all picks by symbol
    2. For each symbol, look at the direction from each source
    3. Cross-source agreement -> boost confidence
    4. Conflict -> suppress or discard
    5. Return final list of consensus picks
    """
    # Build per-symbol buckets
    by_symbol = {}

    for pick in polymarket_picks:
        sym = (pick.get("symbol") or "").upper()
        if not sym:
            continue
        direction = _normalize_direction(pick)
        if not direction:
            continue
        conf = float(pick.get("confidence") or 0)
        if sym not in by_symbol:
            by_symbol[sym] = []
        by_symbol[sym].append({
            "source": pick.get("source_system") or "polymarket",
            "direction": direction,
            "confidence": conf,
            "strategy": pick.get("strategy") or "polymarket",
            "pick": pick,
        })

    for pick in kalshi_picks:
        sym = (pick.get("symbol") or "").upper()
        if not sym:
            continue
        direction = _normalize_direction(pick)
        if not direction:
            continue
        conf = float(pick.get("confidence") or 0)
        if sym not in by_symbol:
            by_symbol[sym] = []
        by_symbol[sym].append({
            "source": "kalshi",
            "direction": direction,
            "confidence": conf,
            "strategy": pick.get("strategy") or "kalshi",
            "pick": pick,
        })

    now = datetime.now(timezone.utc)
    consensus_picks = []
    used_ids: set = set()

    for symbol, sources in by_symbol.items():
        if not sources:
            continue

        # Count directions
        long_sources = [s for s in sources if s["direction"] == "LONG"]
        short_sources = [s for s in sources if s["direction"] == "SHORT"]

        has_conflict = bool(long_sources) and bool(short_sources)

        if has_conflict:
            # Sources disagree — compare confidence levels
            best_long_conf = max((s["confidence"] for s in long_sources), default=0)
            best_short_conf = max((s["confidence"] for s in short_sources), default=0)
            conf_gap = abs(best_long_conf - best_short_conf)

            if conf_gap < 0.10:
                # Too close to call — skip this symbol
                logger.info("Skipping %s: conflicting signals (gap=%.2f)", symbol, conf_gap)
                continue
            # Otherwise take the stronger side with reduced confidence
            winning_sources = long_sources if best_long_conf > best_short_conf else short_sources
            agree_direction = "LONG" if best_long_conf > best_short_conf else "SHORT"
            base_conf = max(s["confidence"] for s in winning_sources) * 0.80  # penalize conflict
        else:
            agree_direction = "LONG" if long_sources else "SHORT"
            winning_sources = long_sources if long_sources else short_sources
            base_conf = max(s["confidence"] for s in winning_sources)

        # Cross-source agreement bonus
        source_names = {s["source"] for s in winning_sources}
        cross_source = "polymarket" in source_names and "kalshi" in source_names
        if cross_source:
            base_conf = min(base_conf + CROSS_SOURCE_BONUS, MAX_CONFIDENCE)
            logger.info("Cross-source agreement on %s %s: conf=%.2f", symbol, agree_direction, base_conf)

        # Cap and floor
        final_conf = max(MIN_CONFIDENCE - 0.01, min(base_conf, MAX_CONFIDENCE))

        if final_conf < MIN_CONFIDENCE:
            continue

        # Determine strategy label
        strategies = list({s["strategy"] for s in winning_sources})
        if cross_source:
            strategy_label = "prediction_market_consensus"
        elif "kalshi" in source_names:
            strategy_label = "kalshi_mtf_consensus"
        else:
            strategy_label = winning_sources[0]["strategy"]

        # Build pick ID
        base_id = f"pmconsensus_{symbol}_{agree_direction[:1]}_{now.strftime('%Y%m%d%H%M')}"
        pick_id = base_id
        s = 0
        while pick_id in used_ids:
            s += 1
            pick_id = f"{base_id}_{s}"
        used_ids.add(pick_id)

        signal_type = "BUY" if agree_direction == "LONG" else "SELL"

        # Collect supporting evidence
        source_summaries = []
        for src in winning_sources[:4]:
            p = src["pick"]
            pd_extra = p.get("polymarket_data") or p.get("kalshi_data") or {}
            reason = pd_extra.get("reason") or src["strategy"]
            source_summaries.append({
                "source": src["source"],
                "direction": src["direction"],
                "confidence": src["confidence"],
                "reason": reason[:120],
            })

        consensus_picks.append({
            "id": pick_id,
            "strategy": strategy_label,
            "symbol": symbol,
            "category": "crypto",
            "signal_type": signal_type,
            "entry_price": None,
            "entry_date": now.strftime("%Y-%m-%d"),
            "take_profit": None,
            "stop_loss": None,
            "confidence": round(final_conf, 3),
            "ml_score": None,
            "status": "SIGNAL",
            "source_system": "prediction_market_consensus",
            "created_at": now.isoformat(),
            "has_conflict": has_conflict,
            "cross_source_agreement": cross_source,
            "sources": [s["source"] for s in winning_sources],
            "strategies": strategies,
            "consensus_data": {
                "long_sources": len(long_sources),
                "short_sources": len(short_sources),
                "winning_direction": agree_direction,
                "cross_source": cross_source,
                "source_details": source_summaries,
            },
        })

    # Sort by confidence descending
    consensus_picks.sort(key=lambda p: p["confidence"], reverse=True)
    logger.info(
        "Consensus: %d picks from %d symbols (%d cross-source agreements)",
        len(consensus_picks),
        len(by_symbol),
        sum(1 for p in consensus_picks if p["cross_source_agreement"])
    )
    return consensus_picks


# ---------------------------------------------------------------------------
# Merge into active_picks.json
# ---------------------------------------------------------------------------

def merge_into_active_picks(consensus_picks):
    """Merge consensus picks into active_picks.json."""
    active_path = ACTIVE_PICKS_PATH

    if active_path.exists():
        with open(active_path, encoding="utf-8") as f:
            active_data = json.load(f)
    else:
        active_data = []

    # Normalise to list
    if isinstance(active_data, dict):
        active_picks = active_data.get("picks", [])
        is_dict_format = True
    else:
        active_picks = active_data
        is_dict_format = False

    # Build dedup key set (symbol + signal_type + source)
    existing_keys = set()
    for p in active_picks:
        sym = (p.get("symbol") or "").upper()
        st = (p.get("signal_type") or "").upper()
        src = (p.get("source_system") or "").lower()
        if sym and st:
            existing_keys.add(f"{sym}_{st}_{src}")

    merged = 0
    skipped = 0

    for pick in consensus_picks:
        conf = float(pick.get("confidence") or 0)
        if conf < MIN_CONFIDENCE:
            skipped += 1
            continue

        sym = (pick.get("symbol") or "").upper()
        st = (pick.get("signal_type") or "").upper()
        src = "prediction_market_consensus"
        key = f"{sym}_{st}_{src}"

        if key in existing_keys:
            skipped += 1
            continue

        # Activate the pick
        p = dict(pick)
        p["status"] = "ACTIVE"
        p["entry_price"] = p.get("entry_price") or 0
        p["take_profit"] = p.get("take_profit") or 0
        p["stop_loss"] = p.get("stop_loss") or 0

        active_picks.append(p)
        existing_keys.add(key)
        merged += 1

    logger.info("Merged %d consensus picks into active_picks (%d skipped)", merged, skipped)

    if merged > 0:
        if is_dict_format:
            active_data["picks"] = active_picks
            save_data = active_data
        else:
            save_data = active_picks

        with open(active_path, "w", encoding="utf-8") as f:
            json.dump(save_data, f, indent=2, default=str)

    return merged


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_consensus(auto_merge=True):
    """
    Run the full prediction market consensus pipeline.

    1. Fetch Polymarket picks (probability + CLOB momentum)
    2. Fetch Kalshi picks (MTF consensus)
    3. Aggregate into consensus signals
    4. Optionally merge into active_picks.json

    Returns list of consensus pick dicts.
    """
    logger.info("=== Prediction Market Consensus Engine ===")

    logger.info("[1/3] Fetching Polymarket picks...")
    polymarket_picks = _get_polymarket_picks()
    logger.info("  %d Polymarket picks", len(polymarket_picks))

    logger.info("[2/3] Fetching Kalshi picks...")
    kalshi_picks = _get_kalshi_picks()
    logger.info("  %d Kalshi picks", len(kalshi_picks))

    logger.info("[3/3] Running consensus aggregation...")
    consensus_picks = aggregate_signals(polymarket_picks, kalshi_picks)
    logger.info("  %d consensus picks generated", len(consensus_picks))

    # Save to prediction_market_picks.json
    os.makedirs(DATA_DIR, exist_ok=True)
    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": "prediction_market_consensus",
        "polymarket_input": len(polymarket_picks),
        "kalshi_input": len(kalshi_picks),
        "pick_count": len(consensus_picks),
        "picks": consensus_picks,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str)
    logger.info("Saved to %s", OUTPUT_FILE)

    # Auto-merge into active picks
    if auto_merge:
        merged = merge_into_active_picks(consensus_picks)
        logger.info("Merged %d new picks into active_picks.json", merged)

    return consensus_picks


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    print("=" * 70)
    print("  Prediction Market Consensus Engine")
    print("  Polymarket + Kalshi → High-Conviction Crypto Signals")
    print("=" * 70)
    print()

    picks = run_consensus(auto_merge=True)

    print(f"\nResults: {len(picks)} consensus picks\n")
    for p in picks:
        cross = " [CROSS-SOURCE ✓]" if p.get("cross_source_agreement") else ""
        sources = "+".join(p.get("sources", []))
        print(
            f"  {'LONG ' if p['signal_type'] == 'BUY' else 'SHORT'} {p['symbol']:<12s} "
            f"conf={p['confidence']:.2f}  [{sources}]{cross}"
        )
        cdata = p.get("consensus_data", {})
        for detail in cdata.get("source_details", [])[:2]:
            print(f"    ↳ [{detail['source']}] {detail['reason'][:80]}")
        print()

    print("=" * 70)


if __name__ == "__main__":
    main()
