# -*- coding: utf-8 -*-
"""
FreshPicks Discord Notifications — New Picks Only
==================================================
Sends ONLY new buy/sell signals to the dedicated #fresh-picks channel.
No status updates, no system health — just actionable picks.

Each pick includes:
  - Symbol, direction (LONG/SHORT), strategy name
  - Entry price, TP, SL, confidence
  - Date/time in EST timezone
  - Dashboard link for the originating system

Uses DISCORD_FRESHPICKS_WEBHOOK from environment.

Usage:
    from cross_aggregation.freshpicks_notify import send_fresh_pick, send_fresh_picks_batch
    send_fresh_pick(system="Mercury 2", pick={...}, dashboard_url="https://...")

    # Or standalone:
    python -m cross_aggregation.freshpicks_notify
"""

import json
import os
import requests
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_FRESHPICKS", "")

# EST timezone (UTC-5)
EST = timezone(timedelta(hours=-5))

# Embed colors by direction
COLORS = {
    "LONG": 0x22C55E,   # green
    "SHORT": 0xEF4444,  # red
    "CARRY": 0xEAB308,  # yellow
    "BUY": 0x22C55E,
    "SELL": 0xEF4444,
}


def _now_est() -> str:
    """Current time in EST as formatted string."""
    return datetime.now(EST).strftime("%Y-%m-%d %I:%M %p EST")


def _post(payload: dict) -> bool:
    """Post to FreshPicks webhook. Returns True on success."""
    if not WEBHOOK_URL:
        print("  [FreshPicks] No DISCORD_WEBHOOK_FRESHPICKS set, skipping")
        return False
    try:
        r = requests.post(WEBHOOK_URL, json=payload, timeout=10)
        print(f"  [FreshPicks] Sent ({r.status_code})")
        return r.status_code in (200, 204)
    except Exception as e:
        print(f"  [FreshPicks] Failed: {e}")
        return False


def send_fresh_pick(
    system: str,
    pick: Dict,
    dashboard_url: str = "",
    extra_fields: Optional[List[Dict]] = None,
) -> bool:
    """
    Send a single new pick to the #fresh-picks channel.

    Args:
        system: System name (e.g., "Mercury 2", "Claws of Doom", "KIMI")
        pick: Dict with keys: symbol, direction, entry_price, tp_price/take_profit,
              sl_price/stop_loss, confidence, strategy/strategy_name, reason
        dashboard_url: Link to the system's dashboard
        extra_fields: Optional additional embed fields
    """
    symbol = pick.get("symbol", "???")
    direction = pick.get("direction", pick.get("signal", "LONG")).upper()
    strategy = pick.get("strategy_name", pick.get("strategy", pick.get("algorithm", "unknown")))
    entry = pick.get("entry_price", pick.get("price", 0))
    tp = pick.get("tp_price", pick.get("take_profit", pick.get("target_price", 0)))
    sl = pick.get("sl_price", pick.get("stop_loss", pick.get("stop_price", 0)))
    confidence = pick.get("confidence", 0)
    reason = pick.get("reason", pick.get("reasons", ""))
    if isinstance(reason, list):
        reason = "; ".join(reason)

    # Format confidence (handle both 0-1 and 0-100 scales)
    conf_display = f"{confidence * 100:.0f}%" if confidence <= 1 else f"{confidence:.0f}%"

    # TP/SL percentages
    tp_pct = ((tp / entry - 1) * 100) if entry and tp else 0
    sl_pct = ((1 - sl / entry) * 100) if entry and sl else 0

    color = COLORS.get(direction, 0x888888)
    dir_emoji = "🟢" if direction in ("LONG", "BUY") else "🔴" if direction in ("SHORT", "SELL") else "🟡"

    fields = [
        {"name": "Entry", "value": f"${entry:,.2f}" if entry >= 1 else f"${entry:.6f}", "inline": True},
        {"name": f"Target (+{tp_pct:.1f}%)", "value": f"${tp:,.2f}" if tp >= 1 else f"${tp:.6f}", "inline": True},
        {"name": f"Stop (-{sl_pct:.1f}%)", "value": f"${sl:,.2f}" if sl >= 1 else f"${sl:.6f}", "inline": True},
        {"name": "Confidence", "value": conf_display, "inline": True},
        {"name": "Strategy", "value": strategy, "inline": True},
        {"name": "System", "value": system, "inline": True},
    ]

    if extra_fields:
        fields.extend(extra_fields)

    description = reason[:200] if reason else ""
    if dashboard_url:
        description += f"\n[View Dashboard]({dashboard_url})"

    embed = {
        "title": f"{dir_emoji} {direction}: {symbol}",
        "color": color,
        "fields": fields,
        "description": description,
        "footer": {"text": f"{system} | {_now_est()}"},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    return _post({"embeds": [embed]})


def send_fresh_picks_batch(
    system: str,
    picks: List[Dict],
    dashboard_url: str = "",
) -> int:
    """
    Send multiple picks. Returns count of successfully sent.
    Discord allows max 10 embeds per message, so we batch.
    """
    if not picks:
        return 0
    sent = 0
    for pick in picks:
        if send_fresh_pick(system, pick, dashboard_url):
            sent += 1
    return sent


# --- Standalone mode: scan all system data dirs for new picks ---
if __name__ == "__main__":
    import pathlib

    REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

    SYSTEMS = {
        "Mercury 2": {
            "data": REPO_ROOT / "mercury2" / "data",
            "picks_file": "active_picks.json",
            "dashboard": "https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/mercury2/",
        },
        "Claws of Doom": {
            "data": REPO_ROOT / "ml_battleground" / "system_f_clawsofdoom" / "data",
            "picks_file": "picks.json",
            "picks_key": "picks",
            "dashboard": "https://eltonaguiar.github.io/CLAWSOFDOOM/",
        },
    }

    total = 0
    for name, cfg in SYSTEMS.items():
        picks_path = cfg["data"] / cfg["picks_file"]
        if not picks_path.exists():
            continue
        try:
            data = json.load(open(picks_path))
            if isinstance(data, list):
                picks = data
            elif isinstance(data, dict):
                picks = data.get(cfg.get("picks_key", "picks"), [])
            else:
                picks = []
            if picks:
                sent = send_fresh_picks_batch(name, picks, cfg["dashboard"])
                total += sent
                print(f"  {name}: {sent}/{len(picks)} picks sent")
        except Exception as e:
            print(f"  {name}: error — {e}")

    print(f"  Total fresh picks sent: {total}")
