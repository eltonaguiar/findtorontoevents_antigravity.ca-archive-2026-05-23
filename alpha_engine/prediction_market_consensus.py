"""
Prediction Market Consensus Engine

Builds high-conviction crypto signals only when independent prediction-market
categories agree:

- Polymarket wallet copy signals from proven traders
- Reverse-engineered Polymarket market signals
- Kalshi market consensus

This is intentionally stricter than the raw source feeds. The goal is not to
emit every market view; it is to surface the overlap between proven wallets and
prediction-market structure.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DATA_DIR = Path(__file__).resolve().parent / "data"
OUTPUT_FILE = DATA_DIR / "prediction_market_picks.json"
ACTIVE_PICKS_PATH = DATA_DIR / "active_picks.json"

POLYMARKET_WALLET_PICKS = ROOT_DIR / "copy_trader_intel" / "data" / "polymarket_picks.json"
POLYMARKET_SIGNAL_FILE = DATA_DIR / "polymarket_signals.json"
KALSHI_SIGNAL_FILE = DATA_DIR / "kalshi_signals.json"

MIN_CONFIDENCE = 0.55  # Lowered from 0.60 — was filtering 80%+ of valid PM signals (Kimi K6)
MAX_CONFIDENCE = 0.95  # Raised from 0.90 — high-conf PM signals are often correct
MIN_SOURCE_CATEGORIES = 2
MIN_SCORE_GAP = 0.08

SOURCE_WEIGHTS = {
    "wallet_copy": 1.00,
    "kalshi": 0.85,
    "polymarket_reverse": 0.65,
}


def _load_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def _normalize_direction(pick: dict[str, Any]) -> str | None:
    direction = str(pick.get("direction", pick.get("signal_type", ""))).upper()
    if direction in ("BUY", "LONG"):
        return "LONG"
    if direction in ("SELL", "SHORT"):
        return "SHORT"
    return None


def _contributor_id(pick: dict[str, Any]) -> str:
    for key in ("trader_address", "strategy", "id", "source_system"):
        value = str(pick.get(key, "") or "").strip()
        if value:
            return value
    return "unknown"


def _collapse_source_picks(
    picks: list[dict[str, Any]],
    *,
    source_category: str,
) -> list[dict[str, Any]]:
    """
    Collapse a raw source into one best directional entry per symbol+direction.
    Multiple agreeing wallet traders on the same symbol get a small confidence
    bonus, but they still count as one source category for final consensus.
    """
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for pick in picks:
        if not isinstance(pick, dict):
            continue
        symbol = str(pick.get("symbol", "")).upper()
        direction = _normalize_direction(pick)
        confidence = float(pick.get("confidence", 0) or 0)
        if not symbol or not direction or confidence <= 0:
            continue

        key = (symbol, direction)
        bucket = grouped.setdefault(
            key,
            {
                "symbol": symbol,
                "direction": direction,
                "source_category": source_category,
                "contributors": set(),
                "items": [],
                "best_pick": pick,
                "max_confidence": confidence,
            },
        )
        bucket["contributors"].add(_contributor_id(pick))
        bucket["items"].append(pick)
        if confidence > bucket["max_confidence"]:
            bucket["max_confidence"] = confidence
            bucket["best_pick"] = pick

    collapsed: list[dict[str, Any]] = []
    for bucket in grouped.values():
        contributor_bonus = min((len(bucket["contributors"]) - 1) * 0.03, 0.10)
        collapsed_confidence = min(0.95, bucket["max_confidence"] + contributor_bonus)
        collapsed.append(
            {
                "symbol": bucket["symbol"],
                "direction": bucket["direction"],
                "source_category": source_category,
                "confidence": round(collapsed_confidence, 3),
                "contributor_count": len(bucket["contributors"]),
                "best_pick": bucket["best_pick"],
                "contributors": sorted(bucket["contributors"]),
            }
        )
    return collapsed


def _get_polymarket_wallet_picks() -> list[dict[str, Any]]:
    data = _load_json(POLYMARKET_WALLET_PICKS)
    if isinstance(data, list) and data:
        return data
    try:
        from copy_trader_intel.polymarket_scraper import scan_polymarket_traders, save_polymarket_results

        profiles, picks = scan_polymarket_traders()
        save_polymarket_results(profiles, picks)
        return picks
    except Exception as exc:
        logger.warning("Polymarket wallet scan failed: %s", exc)
        return []


def _get_polymarket_reverse_picks() -> list[dict[str, Any]]:
    data = _load_json(POLYMARKET_SIGNAL_FILE)
    if isinstance(data, dict):
        picks = data.get("picks")
        if isinstance(picks, list):
            return picks
    try:
        from alpha_engine.polymarket_signals import fetch_crypto_markets, generate_polymarket_picks

        markets = fetch_crypto_markets()
        return generate_polymarket_picks(markets)
    except Exception as exc:
        logger.warning("Polymarket reverse-engineered import failed: %s", exc)
        return []


def _get_kalshi_picks() -> list[dict[str, Any]]:
    data = _load_json(KALSHI_SIGNAL_FILE)
    if isinstance(data, dict):
        picks = data.get("picks")
        if isinstance(picks, list):
            return picks
    try:
        from alpha_engine.kalshi_signals import generate_kalshi_picks

        return generate_kalshi_picks()
    except Exception as exc:
        logger.warning("Kalshi import failed: %s", exc)
        return []


def aggregate_signals(
    wallet_picks: list[dict[str, Any]],
    polymarket_picks: list[dict[str, Any]],
    kalshi_picks: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    wallet_entries = _collapse_source_picks(wallet_picks, source_category="wallet_copy")
    reverse_entries = _collapse_source_picks(polymarket_picks, source_category="polymarket_reverse")
    kalshi_entries = _collapse_source_picks(kalshi_picks, source_category="kalshi")

    by_symbol: dict[str, list[dict[str, Any]]] = {}
    for entry in wallet_entries + reverse_entries + kalshi_entries:
        by_symbol.setdefault(entry["symbol"], []).append(entry)

    now = datetime.now(timezone.utc)
    consensus_picks: list[dict[str, Any]] = []
    used_ids: set[str] = set()

    for symbol, entries in by_symbol.items():
        long_entries = [entry for entry in entries if entry["direction"] == "LONG"]
        short_entries = [entry for entry in entries if entry["direction"] == "SHORT"]

        def _score(rows: list[dict[str, Any]]) -> float:
            return sum(SOURCE_WEIGHTS[row["source_category"]] * row["confidence"] for row in rows)

        long_score = _score(long_entries)
        short_score = _score(short_entries)
        if long_score == 0 and short_score == 0:
            continue

        if abs(long_score - short_score) < MIN_SCORE_GAP:
            logger.info("Skipping %s: conflicting consensus too close (gap=%.3f)", symbol, abs(long_score - short_score))
            continue

        winning_direction = "LONG" if long_score > short_score else "SHORT"
        winning_entries = long_entries if winning_direction == "LONG" else short_entries
        losing_entries = short_entries if winning_direction == "LONG" else long_entries
        source_categories = {entry["source_category"] for entry in winning_entries}
        if len(source_categories) < MIN_SOURCE_CATEGORIES:
            continue

        winner_score = max(long_score, short_score)
        loser_score = min(long_score, short_score)
        conflict_penalty = min(loser_score * 0.20, 0.08) if losing_entries else 0.0
        final_confidence = min(
            MAX_CONFIDENCE,
            0.58 + (winner_score * 0.22) + ((len(source_categories) - 1) * 0.05) - conflict_penalty,
        )
        if final_confidence < MIN_CONFIDENCE:
            continue

        wallet_support = next((entry for entry in winning_entries if entry["source_category"] == "wallet_copy"), None)
        base_id = f"pmconsensus_{symbol}_{winning_direction[:1]}_{now.strftime('%Y%m%d%H%M')}"
        pick_id = base_id
        suffix = 0
        while pick_id in used_ids:
            suffix += 1
            pick_id = f"{base_id}_{suffix}"
        used_ids.add(pick_id)

        details = []
        strategies = []
        for entry in winning_entries:
            best_pick = entry["best_pick"]
            strategies.append(str(best_pick.get("strategy") or entry["source_category"]))
            details.append(
                {
                    "source_category": entry["source_category"],
                    "confidence": entry["confidence"],
                    "contributors": entry["contributor_count"],
                    "strategy": best_pick.get("strategy"),
                    "reason": str(best_pick.get("reason", "") or "")[:160],
                }
            )

        reason = (
            f"Prediction-market consensus: {', '.join(sorted(source_categories))} agree "
            f"{winning_direction} {symbol}"
        )
        if wallet_support:
            wallet_pick = wallet_support["best_pick"]
            trader_name = wallet_pick.get("trader_name") or wallet_pick.get("strategy") or "wallet cluster"
            reason += f"; lead wallet source={trader_name}"

        consensus_picks.append(
            {
                "id": pick_id,
                "strategy": "prediction_market_consensus",
                "symbol": symbol,
                "category": "crypto",
                "signal_type": "BUY" if winning_direction == "LONG" else "SELL",
                "direction": winning_direction,
                "entry_price": None,
                "entry_date": now.strftime("%Y-%m-%d"),
                "take_profit": None,
                "stop_loss": None,
                "confidence": round(final_confidence, 3),
                "ml_score": None,
                "status": "SIGNAL",
                "source_system": "prediction_market_consensus",
                "created_at": now.isoformat(),
                "has_conflict": bool(losing_entries),
                "cross_source_agreement": True,
                "sources": sorted(source_categories),
                "strategies": sorted(set(strategies)),
                "consensus_data": {
                    "winner_score": round(winner_score, 4),
                    "loser_score": round(loser_score, 4),
                    "long_score": round(long_score, 4),
                    "short_score": round(short_score, 4),
                    "source_category_count": len(source_categories),
                    "wallet_copy_present": wallet_support is not None,
                    "source_details": details,
                },
                "reason": reason,
            }
        )

    consensus_picks.sort(key=lambda item: float(item.get("confidence", 0) or 0), reverse=True)
    logger.info("Prediction-market consensus generated %d picks", len(consensus_picks))
    return consensus_picks


def merge_into_active_picks(consensus_picks: list[dict[str, Any]]) -> int:
    """Merge prediction-market consensus picks into active_picks.json."""
    active_data = _load_json(ACTIVE_PICKS_PATH)
    if active_data is None:
        active_picks = []
        is_dict_format = False
    elif isinstance(active_data, dict):
        active_picks = active_data.get("picks", [])
        is_dict_format = True
    else:
        active_picks = active_data
        is_dict_format = False

    filtered_active_picks: list[dict[str, Any]] = []
    removed_stale = 0
    for pick in active_picks:
        if not isinstance(pick, dict):
            filtered_active_picks.append(pick)
            continue
        strategy = str(pick.get("strategy", "")).strip()
        source_system = str(pick.get("source_system", "")).lower()
        source = str(pick.get("source", "")).lower()
        if (
            strategy == "prediction_market_consensus"
            and (
                source_system == "prediction_market_consensus"
                or source == "prediction_market_consensus"
            )
        ):
            removed_stale += 1
            continue
        filtered_active_picks.append(pick)
    active_picks = filtered_active_picks

    existing_keys: set[str] = set()
    for pick in active_picks:
        if not isinstance(pick, dict):
            continue
        symbol = str(pick.get("symbol", "")).upper()
        direction = _normalize_direction(pick)
        source = str(pick.get("source_system", "")).lower()
        if symbol and direction:
            existing_keys.add(f"{symbol}_{direction}_{source}")

    merged = 0
    skipped = 0
    for pick in consensus_picks:
        if float(pick.get("confidence", 0) or 0) < MIN_CONFIDENCE:
            skipped += 1
            continue
        symbol = str(pick.get("symbol", "")).upper()
        direction = _normalize_direction(pick)
        key = f"{symbol}_{direction}_prediction_market_consensus"
        if key in existing_keys:
            skipped += 1
            continue

        merged_pick = dict(pick)
        merged_pick["status"] = "ACTIVE"
        merged_pick["entry_price"] = merged_pick.get("entry_price") or 0
        merged_pick["take_profit"] = merged_pick.get("take_profit") or 0
        merged_pick["stop_loss"] = merged_pick.get("stop_loss") or 0

        active_picks.append(merged_pick)
        existing_keys.add(key)
        merged += 1

    if removed_stale > 0 or merged > 0:
        payload = {"picks": active_picks} if is_dict_format else active_picks
        with open(ACTIVE_PICKS_PATH, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, default=str)

    logger.info(
        "Merged %d prediction-market consensus picks (%d skipped, %d stale removed)",
        merged,
        skipped,
        removed_stale,
    )
    return merged


def run_consensus(auto_merge: bool = True) -> list[dict[str, Any]]:
    logger.info("=== Prediction Market Consensus Engine ===")

    logger.info("[1/3] Loading Polymarket wallet-copy picks...")
    wallet_picks = _get_polymarket_wallet_picks()
    logger.info("  %d wallet-copy picks", len(wallet_picks))

    logger.info("[2/3] Loading reverse-engineered market signals...")
    polymarket_picks = _get_polymarket_reverse_picks()
    logger.info("  %d reverse-engineered Polymarket picks", len(polymarket_picks))

    logger.info("[3/3] Loading Kalshi signals...")
    kalshi_picks = _get_kalshi_picks()
    logger.info("  %d Kalshi picks", len(kalshi_picks))

    consensus_picks = aggregate_signals(wallet_picks, polymarket_picks, kalshi_picks)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": "prediction_market_consensus",
        "wallet_input": len(wallet_picks),
        "polymarket_input": len(polymarket_picks),
        "kalshi_input": len(kalshi_picks),
        "pick_count": len(consensus_picks),
        "picks": consensus_picks,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)
    logger.info("Saved consensus picks to %s", OUTPUT_FILE)

    if auto_merge:
        merge_into_active_picks(consensus_picks)
    return consensus_picks


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    print("=" * 70)
    print("  Prediction Market Consensus")
    print("  Wallet Copy + Polymarket Reverse + Kalshi")
    print("=" * 70)

    picks = run_consensus(auto_merge=True)
    print(f"\nResults: {len(picks)} consensus picks\n")
    for pick in picks:
        sources = ",".join(pick.get("sources", []))
        print(
            f"  {'LONG ' if pick['direction'] == 'LONG' else 'SHORT'} "
            f"{pick['symbol']:<12s} conf={pick['confidence']:.2f} [{sources}]"
        )
        for detail in pick.get("consensus_data", {}).get("source_details", [])[:3]:
            print(f"    - {detail['source_category']}: {detail['reason']}")
        print()


if __name__ == "__main__":
    main()
