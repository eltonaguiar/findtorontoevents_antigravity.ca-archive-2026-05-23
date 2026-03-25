#!/usr/bin/env python3
"""
Agent 1: Polymarket Whale Tracker

Thin wrapper around the shared Polymarket wallet-intelligence scanner in
copy_trader_intel. This keeps the agent workflow and the copy-trader workflow
on the same trader-vetting logic.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "data"
OUTPUT_FILE = DATA_DIR / "whale_tracker.json"
WHALE_SIGNALS_FILE = DATA_DIR / "whale_signals.json"


def _save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, default=str)


def _to_agent_signal(pick: dict[str, Any]) -> dict[str, Any]:
    signal = dict(pick)
    signal["source_system"] = "polymarket_whale_tracker"
    signal["status"] = "OPEN"
    signal.setdefault("entry_price", 0)
    signal.setdefault("take_profit", 0)
    signal.setdefault("stop_loss", 0)
    signal.setdefault("entry_date", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    signal.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    signal["whale_data"] = {
        "wallet": pick.get("trader_address"),
        "username": pick.get("trader_name"),
        "leaderboard_rank": pick.get("leaderboard_rank"),
        "leaderboard_pnl": pick.get("trader_pnl"),
        "history_trades": pick.get("history_trades"),
        "history_wr": pick.get("history_wr"),
        "history_total_pnl": pick.get("history_total_pnl"),
        "copy_signal": pick.get("copy_signal", {}),
    }
    return signal


def scan_whales(top_n: int = 20) -> dict[str, Any]:
    """
    Run the shared Polymarket wallet-intel scan and emit agent-compatible
    whale signals.
    """
    try:
        from copy_trader_intel.polymarket_scraper import scan_polymarket_traders, save_polymarket_results
    except Exception as exc:
        logger.error("Failed to import shared Polymarket scanner: %s", exc)
        return {"traders": [], "signals": [], "error": str(exc)}

    logger.info("=" * 60)
    logger.info("  Polymarket Whale Tracker")
    logger.info("=" * 60)

    profiles, picks = scan_polymarket_traders(max_traders=50)
    save_polymarket_results(profiles, picks)

    selected_profiles = profiles[:top_n]
    allowed_wallets = {profile["wallet"] for profile in selected_profiles}
    signals = [_to_agent_signal(pick) for pick in picks if pick.get("trader_address") in allowed_wallets]

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "polymarket_whale_tracker",
        "total_traders_scanned": len(selected_profiles),
        "total_signals": len(signals),
        "traders": [
            {
                "wallet": profile["wallet"],
                "username": profile.get("user_name", ""),
                "rank": profile.get("leaderboard_rank"),
                "pnl": profile.get("leaderboard_pnl"),
                "crypto_decisions": profile.get("crypto_decisions"),
                "crypto_win_rate": profile.get("crypto_win_rate"),
                "crypto_total_pnl": profile.get("crypto_total_pnl"),
            }
            for profile in selected_profiles
        ],
        "signals": signals,
    }

    _save_json(OUTPUT_FILE, summary)
    _save_json(WHALE_SIGNALS_FILE, signals)
    logger.info("Saved %d whale signals to %s", len(signals), WHALE_SIGNALS_FILE)
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = scan_whales()
    print(f"\nWhale Tracker Complete:")
    print(f"  Traders scanned: {result.get('total_traders_scanned', 0)}")
    print(f"  Signals generated: {result.get('total_signals', 0)}")
    for sig in result.get("signals", [])[:10]:
        print(f"  {sig.get('direction','?'):5s} {sig.get('symbol','?'):12s} conf={sig.get('confidence',0):.2f} — {str(sig.get('reason',''))[:80]}")
