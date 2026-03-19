#!/usr/bin/env python3
"""
Copy Trader Intelligence - Main Scanner
========================================
Runs both OKX and Hyperliquid scrapers, deduplicates picks by symbol
(boosting confidence when multiple traders agree), and saves consolidated
active_picks.json.

Usage:
    python copy_trader_intel/main.py              # Run all scrapers
    python copy_trader_intel/main.py --okx-only   # OKX only
    python copy_trader_intel/main.py --hl-only    # Hyperliquid only
"""

import json
import sys
import os
import time
from datetime import datetime, timezone
from pathlib import Path

# Ensure parent dir is on path for imports
sys.path.insert(0, str(Path(__file__).parent))

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


def run_okx_scraper() -> list:
    """Run OKX copy trader scraper, return list of picks."""
    try:
        from okx_scraper import scan_okx_traders, save_okx_results
        profiles, picks = scan_okx_traders(max_traders=10)
        save_okx_results(profiles, picks)
        return picks
    except Exception as e:
        print(f"  [ERROR] OKX scraper failed: {e}")
        import traceback
        traceback.print_exc()
        return []


def run_hyperliquid_scraper() -> list:
    """Run Hyperliquid copy trader scraper, return list of picks."""
    try:
        from hyperliquid_scraper import run_full_scan
        qualified, picks = run_full_scan()
        return picks
    except Exception as e:
        print(f"  [ERROR] Hyperliquid scraper failed: {e}")
        import traceback
        traceback.print_exc()
        return []


def deduplicate_picks(all_picks: list) -> list:
    """
    Deduplicate picks by symbol+direction.
    When multiple traders have the same symbol+direction:
    - Boost confidence by 0.05 per additional trader (capped at 0.95)
    - Keep the pick with the highest original confidence
    - Track all contributing traders
    """
    # Group by symbol+direction
    groups = {}
    for pick in all_picks:
        if not isinstance(pick, dict):
            continue
        symbol = pick.get("symbol", "")
        direction = pick.get("direction", pick.get("signal_type", ""))
        key = f"{symbol}__{direction}"

        if key not in groups:
            groups[key] = []
        groups[key].append(pick)

    deduped = []
    consensus_boosts = 0

    for key, picks in groups.items():
        if len(picks) == 1:
            deduped.append(picks[0])
            continue

        # Multiple traders agree on this symbol+direction
        # Pick the one with highest confidence as base
        picks.sort(key=lambda p: p.get("confidence", 0), reverse=True)
        best = picks[0].copy()

        # Boost confidence for consensus
        num_traders = len(picks)
        boost = min(0.15, (num_traders - 1) * 0.05)
        original_conf = best.get("confidence", 0.5)
        best["confidence"] = round(min(0.95, original_conf + boost), 3)
        best["ml_score"] = best["confidence"]

        # Track consensus info
        sources = []
        for p in picks:
            src = p.get("source_system", "unknown")
            name = p.get("trader_name", p.get("strategy", ""))
            sources.append(f"{src}:{name}")

        best["consensus_count"] = num_traders
        best["consensus_sources"] = sources
        best["reason"] = (f"CONSENSUS ({num_traders} traders) | " +
                          best.get("reason", ""))

        deduped.append(best)
        consensus_boosts += 1

    if consensus_boosts > 0:
        print(f"  Consensus: {consensus_boosts} symbols confirmed by multiple traders")

    return deduped


def save_consolidated_picks(picks: list):
    """Save final consolidated picks to active_picks.json."""
    now_iso = datetime.now(timezone.utc).isoformat()

    output_path = DATA_DIR / "active_picks.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(picks, f, indent=2, default=str)

    # Also save a metadata file
    meta_path = DATA_DIR / "scan_metadata.json"
    source_counts = {}
    for p in picks:
        src = p.get("source_system", "unknown")
        source_counts[src] = source_counts.get(src, 0) + 1

    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": now_iso,
            "total_picks": len(picks),
            "source_breakdown": source_counts,
            "consensus_picks": sum(1 for p in picks if p.get("consensus_count", 1) > 1),
            "symbols": sorted(set(p.get("symbol", "") for p in picks)),
        }, f, indent=2)

    print(f"  Saved {len(picks)} consolidated picks to {output_path}")
    return output_path


def main():
    """Run all scrapers, deduplicate, save consolidated picks."""
    print("=" * 70)
    print("  COPY TRADER INTELLIGENCE - CONSOLIDATED SCANNER")
    print(f"  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 70)

    okx_only = "--okx-only" in sys.argv
    hl_only = "--hl-only" in sys.argv

    all_picks = []

    # Run OKX scraper
    if not hl_only:
        print("\n--- OKX Copy Trading ---")
        okx_picks = run_okx_scraper()
        all_picks.extend(okx_picks)
        print(f"  OKX: {len(okx_picks)} picks")

    # Run Hyperliquid scraper
    if not okx_only:
        print("\n--- Hyperliquid ---")
        hl_picks = run_hyperliquid_scraper()
        all_picks.extend(hl_picks)
        print(f"  Hyperliquid: {len(hl_picks)} picks")

    if not all_picks:
        print("\n  [WARN] No picks generated from any scraper")
        # Save empty array so downstream doesn't break
        save_consolidated_picks([])
        return []

    # Deduplicate
    print(f"\n--- Deduplication ---")
    print(f"  Raw picks: {len(all_picks)}")
    deduped = deduplicate_picks(all_picks)
    print(f"  After dedup: {len(deduped)}")

    # Save
    save_consolidated_picks(deduped)

    # Summary
    print(f"\n{'=' * 70}")
    print(f"  SCAN COMPLETE")
    print(f"  Total picks: {len(deduped)}")
    sources = {}
    for p in deduped:
        src = p.get("source_system", "unknown")
        sources[src] = sources.get(src, 0) + 1
    for src, count in sorted(sources.items()):
        print(f"    {src}: {count} picks")
    consensus = sum(1 for p in deduped if p.get("consensus_count", 1) > 1)
    if consensus:
        print(f"    Multi-trader consensus: {consensus} picks")
    print(f"{'=' * 70}\n")

    return deduped


if __name__ == "__main__":
    main()
