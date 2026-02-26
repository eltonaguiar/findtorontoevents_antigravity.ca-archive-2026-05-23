"""
Discord Webhook Notifications — Cross-System Consensus Picks
=============================================================
Posts top consensus picks to Discord with:
  - Entry/TP/SL, confidence, agreeing systems
  - Reversal warning conditions (when to exit)
  - Tracking dashboard URL
  - Timestamp of pick issuance

Uses DISCORD_WEBHOOK_URL from environment (same as all other systems).

Usage:
    python -m cross_aggregation.discord_notify
    # or import and call:
    from cross_aggregation.discord_notify import send_consensus_alert
"""

import json
import os
import pathlib
import requests
from datetime import datetime, timezone
from typing import Optional

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")
USERNAME = "Cross-System Consensus"


def _fmt_price(val) -> str:
    """Format price without scientific notation."""
    if val is None or val == 0:
        return "$0"
    val = float(val)
    if val >= 1000:
        return f"${val:,.2f}"
    elif val >= 1:
        return f"${val:.4f}"
    elif val >= 0.001:
        return f"${val:.6f}"
    else:
        return f"${val:.10f}"
MONITOR_URL = "https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/monitor/"
UPDATES_URL = "https://findtorontoevents.ca/updates/"

# Embed colors
COLOR_GREEN = 0x22C55E
COLOR_RED = 0xEF4444
COLOR_YELLOW = 0xEAB308
COLOR_PURPLE = 0x8B5CF6
COLOR_BLUE = 0x3B82F6

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _fetch_fng() -> int:
    """Fetch Fear & Greed index. Returns 50 on failure."""
    try:
        r = requests.get("https://api.alternative.me/fng/?limit=1", timeout=10)
        return int(r.json()["data"][0]["value"])
    except Exception:
        return 50


def _health_label(fng: int) -> tuple:
    """Return (label, emoji, color) based on F&G."""
    if fng <= 15:
        return "PANIC", "\U0001f6a8", COLOR_RED
    elif fng <= 25:
        return "WARNING", "\u26a0\ufe0f", COLOR_YELLOW
    elif fng <= 35:
        return "CAUTION", "\U0001f7e1", COLOR_YELLOW
    else:
        return "SAFE", "\u2705", COLOR_GREEN


def _reversal_warnings(pick: dict, fng: int) -> list:
    """Generate reversal warning conditions for a pick."""
    warnings = []
    direction = pick.get("direction", "LONG")
    symbol = pick.get("symbol", "")
    sl = pick.get("sl", 0)
    entry = pick.get("entry", 0)

    if direction == "LONG":
        warnings.append(f"\U0001f534 **Exit if** {symbol} closes below SL `{_fmt_price(sl)}`")
        if fng <= 15:
            warnings.append(f"\u26a0\ufe0f **Watch:** F&G={fng} (Extreme Fear) \u2014 bounce may fail if F&G drops to single digits")
        warnings.append(f"\U0001f504 **Reversal signal:** 3+ systems flip to SHORT on {symbol}")
        if entry:
            breakeven = entry * 0.995  # 0.5% buffer for fees
            warnings.append(f"\U0001f6e1\ufe0f **Trail stop** to breakeven `{_fmt_price(breakeven)}` once +3% in profit")
    else:
        warnings.append(f"\U0001f534 **Exit if** {symbol} closes above SL `{_fmt_price(sl)}`")
        warnings.append(f"\U0001f504 **Reversal signal:** F&G rises above 25 (fear subsiding)")
        warnings.append(f"\U0001f504 **Reversal signal:** 3+ systems flip to LONG on {symbol}")

    return warnings


def send_consensus_alert(
    picks: list,
    fng: Optional[int] = None,
    previous_picks: Optional[list] = None,
):
    """
    Send consensus picks to Discord.

    Args:
        picks: List of consensus pick dicts from aggregator
        fng: Fear & Greed index (fetched if None)
        previous_picks: Previous consensus picks (for detecting changes)
    """
    if not WEBHOOK_URL:
        print("[Discord] No DISCORD_WEBHOOK_URL set, skipping notification")
        return

    if fng is None:
        fng = _fetch_fng()

    health_label, health_emoji, health_color = _health_label(fng)
    now = datetime.now(timezone.utc)
    now_str = now.strftime("%Y-%m-%d %H:%M UTC")

    if not picks:
        # No consensus — send info-only embed
        embeds = [{
            "title": "\U0001f6ab Cross-System Consensus \u2014 No Picks",
            "description": (
                f"**{now_str}**\n"
                f"{health_emoji} Market Health: **{health_label}** (F&G: {fng})\n\n"
                "No symbol has >=3 systems agreeing on direction.\n"
                f"\U0001f517 [Live Monitor]({MONITOR_URL})"
            ),
            "color": COLOR_PURPLE,
            "timestamp": now.isoformat(),
            "footer": {"text": "Cross-System Consensus | Threshold: 3 systems | Not financial advice"},
        }]
        _post(embeds)
        return

    # Build pick embeds (max 3 picks per message to stay under Discord limits)
    embeds = []

    # Header embed
    total_long = sum(1 for p in picks if p.get("direction") == "LONG")
    total_short = sum(1 for p in picks if p.get("direction") == "SHORT")
    header_desc = (
        f"**{now_str}**\n"
        f"{health_emoji} Market Health: **{health_label}** (F&G: {fng})\n"
        f"\U0001f4ca {len(picks)} consensus picks: {total_long} LONG, {total_short} SHORT\n"
        f"\U0001f517 [Live Monitor]({MONITOR_URL}) | [Updates]({UPDATES_URL})"
    )

    embeds.append({
        "title": f"\u26a1 Cross-System Consensus \u2014 {len(picks)} Top Picks",
        "description": header_desc,
        "color": health_color,
        "timestamp": now.isoformat(),
    })

    # Individual pick embeds
    for pick in picks[:5]:  # Max 5
        symbol = pick.get("symbol", "?")
        direction = pick.get("direction", "?")
        confidence = pick.get("confidence", 0)
        entry = pick.get("entry", 0)
        tp = pick.get("tp", 0)
        sl = pick.get("sl", 0)
        agreement = pick.get("agreement_count", 0)
        total_sys = pick.get("total_systems", 0)
        sources = pick.get("source_systems", [])
        unique_sources = sorted(set(sources))

        color = COLOR_GREEN if direction == "LONG" else COLOR_RED
        dir_emoji = "\U0001f7e2" if direction == "LONG" else "\U0001f534"

        # Risk/reward
        if entry and tp and sl:
            if direction == "LONG":
                reward = abs(tp - entry)
                risk = abs(entry - sl)
            else:
                reward = abs(entry - tp)
                risk = abs(sl - entry)
            rr = reward / risk if risk > 0 else 0
        else:
            rr = 0

        # Reversal warnings
        warnings = _reversal_warnings(pick, fng)
        warnings_text = "\n".join(warnings) if warnings else "_No specific warnings_"

        fields = [
            {"name": "Entry", "value": f"`{_fmt_price(entry)}`", "inline": True},
            {"name": "Take Profit", "value": f"`{_fmt_price(tp)}`" if tp else "`--`", "inline": True},
            {"name": "Stop Loss", "value": f"`{_fmt_price(sl)}`" if sl else "`--`", "inline": True},
            {"name": "Confidence", "value": f"`{confidence:.0%}`", "inline": True},
            {"name": "R:R", "value": f"`{rr:.1f}`" if rr else "`--`", "inline": True},
            {"name": "Agreement", "value": f"`{agreement}/{total_sys}` systems", "inline": True},
            {"name": "Sources", "value": ", ".join(f"`{s}`" for s in unique_sources), "inline": False},
            {"name": "\u26a0\ufe0f Reversal Warnings", "value": _truncate(warnings_text), "inline": False},
        ]

        embeds.append({
            "title": f"{dir_emoji} {symbol} \u2014 {direction}",
            "color": color,
            "fields": fields,
            "footer": {
                "text": f"Issued: {now_str} | Track: {MONITOR_URL} | Not financial advice",
            },
        })

    _post(embeds)


def send_tp_hit_alert(pick: dict, live_price: float, fng: int = 50):
    """Send celebration alert when a consensus pick hits TP."""
    if not WEBHOOK_URL:
        return

    symbol = pick.get("symbol", "?")
    direction = pick.get("direction", "?")
    entry = pick.get("entry", 0)
    tp = pick.get("tp", 0)
    agreement = pick.get("agreement_count", 0)
    total_sys = pick.get("total_systems", 0)

    if direction == "LONG":
        pnl = (live_price - entry) / entry * 100 if entry else 0
    else:
        pnl = (entry - live_price) / entry * 100 if entry else 0

    now = datetime.now(timezone.utc)

    embeds = [{
        "title": f"\U0001f3c6 CONSENSUS TP HIT \u2014 {symbol} +{pnl:.2f}%",
        "description": (
            f"**{symbol} {direction}** hit take profit!\n\n"
            f"Entry: `{_fmt_price(entry)}` \u2192 TP: `{_fmt_price(tp)}` \u2192 Live: `{_fmt_price(live_price)}`\n"
            f"PnL: **+{pnl:.2f}%**\n"
            f"Agreement: {agreement}/{total_sys} systems\n"
            f"F&G at entry: {fng}\n\n"
            f"\U0001f517 [Live Monitor]({MONITOR_URL})"
        ),
        "color": COLOR_GREEN,
        "timestamp": now.isoformat(),
        "footer": {"text": "Cross-System Consensus | Paper trade | Not financial advice"},
    }]

    _post(embeds)


def send_reversal_alert(symbol: str, old_direction: str, new_direction: str, reason: str, fng: int = 50):
    """Send alert when consensus flips direction on a symbol."""
    if not WEBHOOK_URL:
        return

    now = datetime.now(timezone.utc)
    embeds = [{
        "title": f"\U0001f504 CONSENSUS REVERSAL \u2014 {symbol} {old_direction} \u2192 {new_direction}",
        "description": (
            f"**WARNING:** The cross-system consensus has flipped on {symbol}.\n\n"
            f"Previous: **{old_direction}**\n"
            f"Now: **{new_direction}**\n"
            f"Reason: {reason}\n"
            f"F&G: {fng}\n\n"
            f"\u26a0\ufe0f If you followed the previous {old_direction} pick, review your position.\n"
            f"\U0001f517 [Live Monitor]({MONITOR_URL})"
        ),
        "color": COLOR_YELLOW,
        "timestamp": now.isoformat(),
        "footer": {"text": "Cross-System Consensus | Reversal Warning | Not financial advice"},
    }]

    _post(embeds)


def _truncate(text: str, max_len: int = 1024) -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len - 3] + "..."


def _post(embeds: list):
    if not WEBHOOK_URL:
        return
    payload = {"username": USERNAME, "embeds": embeds}
    try:
        resp = requests.post(WEBHOOK_URL, json=payload, timeout=15)
        if resp.status_code in (200, 204):
            print(f"[Discord] Sent {len(embeds)} embed(s) OK")
        else:
            print(f"[Discord] Failed: {resp.status_code} {resp.text[:200]}")
    except Exception as e:
        print(f"[Discord] Error: {e}")


def _load_sent_keys() -> dict:
    """Load dedup state: {pick_key: timestamp_iso}."""
    sent_path = REPO_ROOT / "data" / "discord_consensus_sent.json"
    if sent_path.exists():
        try:
            return json.loads(sent_path.read_text())
        except (json.JSONDecodeError, ValueError):
            return {}
    return {}


def _save_sent_keys(sent: dict):
    """Save dedup state, pruning entries older than 24 hours."""
    sent_path = REPO_ROOT / "data" / "discord_consensus_sent.json"
    now = datetime.now(timezone.utc)
    # Prune entries older than 24h to prevent unbounded growth
    pruned = {}
    for k, ts in sent.items():
        try:
            dt = datetime.fromisoformat(ts)
            if (now - dt).total_seconds() < 86400:
                pruned[k] = ts
        except (ValueError, TypeError):
            pass
    sent_path.parent.mkdir(parents=True, exist_ok=True)
    sent_path.write_text(json.dumps(pruned, indent=2))


def _consensus_pick_key(pick: dict) -> str:
    """Stable dedup key for a consensus pick."""
    sym = pick.get("symbol", "")
    direction = pick.get("direction", "")
    entry = round(float(pick.get("entry", 0)), 4)
    return f"{sym}__{direction}__{entry}"


def main():
    """Run standalone: load aggregated picks and send to Discord."""
    agg_path = REPO_ROOT / "data" / "aggregated_picks.json"
    if not agg_path.exists():
        print(f"No aggregated picks at {agg_path}")
        return

    picks = json.loads(agg_path.read_text())
    fng = _fetch_fng()

    # ── Dedup: only send picks we haven't sent in the last 6 hours ──
    sent_keys = _load_sent_keys()
    now = datetime.now(timezone.utc)
    new_picks = []
    for p in picks:
        key = _consensus_pick_key(p)
        if key in sent_keys:
            try:
                last_sent = datetime.fromisoformat(sent_keys[key])
                hours_ago = (now - last_sent).total_seconds() / 3600
                if hours_ago < 6:
                    print(f"  [DEDUP] Skipping {key} — sent {hours_ago:.1f}h ago")
                    continue
            except (ValueError, TypeError):
                pass
        new_picks.append(p)
        sent_keys[key] = now.isoformat()

    if not new_picks:
        print(f"[Discord] All {len(picks)} picks already sent within 6h — skipping")
        _save_sent_keys(sent_keys)
        return

    # Check for previous picks to detect reversals
    prev_path = REPO_ROOT / "data" / "aggregated_picks_prev.json"
    previous = json.loads(prev_path.read_text()) if prev_path.exists() else []

    # Detect reversals
    prev_by_sym = {p["symbol"]: p["direction"] for p in previous}
    for pick in picks:
        sym = pick["symbol"]
        if sym in prev_by_sym and prev_by_sym[sym] != pick["direction"]:
            send_reversal_alert(
                sym, prev_by_sym[sym], pick["direction"],
                f"Consensus flipped: was {prev_by_sym[sym]}, now {pick['direction']}",
                fng,
            )

    # Save current as previous for next run
    prev_path.write_text(json.dumps(picks, indent=2))

    # Send consensus alert (only new/refreshed picks)
    send_consensus_alert(new_picks, fng, previous)
    _save_sent_keys(sent_keys)
    print(f"[Discord] Sent consensus alert: {len(new_picks)} new picks (skipped {len(picks) - len(new_picks)} dupes), F&G={fng}")


if __name__ == "__main__":
    main()
