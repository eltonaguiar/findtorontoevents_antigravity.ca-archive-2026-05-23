#!/usr/bin/env python3
"""
FC-CRYPTO PRO — Top Actionable Picks from All Systems
======================================================
Scans ALL active picks across 12+ trading systems, filters for:
  1. System forward WR > 50% (proven performers only)
  2. Entry room remaining > 40% (not too late to enter)
  3. Scored by: system_WR * (1 - entry_room_used)

Triggered by Discord webhook (!fc-crypto-pro) or manual dispatch.
Posts results as rich embed to Discord.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
import time
import urllib.request
from datetime import datetime, timezone

# ── Config ──────────────────────────────────────────────────────
MIN_SYSTEM_WR = 0.50        # Only systems with >50% forward WR
MAX_ENTRY_ROOM_USED = 0.60  # Skip picks where price already >60% to TP
MIN_CLOSED_TRADES = 3       # Need at least 3 closed trades to trust WR

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

SYSTEMS: dict[str, dict] = {
    "mercury2": {
        "name": "Mercury 2",
        "active": "mercury2/data/active_picks.json",
        "closed": "mercury2/data/closed_picks.json",
    },
    "alpha_engine": {
        "name": "Alpha Engine",
        "active": "alpha_engine/data/active_picks.json",
        "closed": "alpha_engine/data/closed_picks.json",
    },
    "kimi": {
        "name": "KIMI Rise of the Claw",
        "active": "KIMI_RISEOFTHECLAW/data/active_picks.json",
        "closed": None,
    },
    "crypto_ml_edge": {
        "name": "Crypto ML Edge",
        "active": "crypto_ml_edge/data/active_picks.json",
        "closed": None,
    },
    "claws_of_doom": {
        "name": "Claws of Doom (F)",
        "active": "ml_battleground/system_f_clawsofdoom/data/active_picks.json",
        "closed": "ml_battleground/system_f_clawsofdoom/data/closed_picks.json",
    },
    "claude_gainer": {
        "name": "Claude Gainer ML",
        "active": "claude_gainer_ml/tracker/claude_live_picks.json",
        "closed": None,
    },
    "ml_bg_a": {
        "name": "Battleground A",
        "active": "ml_battleground/system_a_filter/data/active_picks.json",
        "closed": "ml_battleground/system_a_filter/data/closed_picks.json",
    },
    "ml_bg_b": {
        "name": "Battleground B",
        "active": "ml_battleground/system_b_regime/data/active_picks.json",
        "closed": "ml_battleground/system_b_regime/data/closed_picks.json",
    },
}

# ── Helpers ─────────────────────────────────────────────────────

def _load_json(path: pathlib.Path) -> list | dict | None:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _extract_picks(data) -> list[dict]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("active_picks", "activePicks", "picks", "signals"):
            if isinstance(data.get(key), list):
                return data[key]
    return []


def _norm_sym(s: str) -> str:
    return s.strip().upper().replace("-", "").replace("USD", "USDT").replace("USDTT", "USDT")


def _get_direction(p: dict) -> str:
    d = (p.get("direction") or p.get("signal_type") or p.get("signal") or "").upper()
    if "BUY" in d or "LONG" in d:
        return "LONG"
    if "SELL" in d or "SHORT" in d:
        return "SHORT"
    return d


def _is_closed(p: dict) -> bool:
    s = (p.get("status") or "").upper()
    return any(k in s for k in ("WIN", "LOSS", "CLOSED", "STOPPED")) or p.get("exit_price") is not None


def _is_win(p: dict) -> bool | None:
    s = (p.get("status") or "").upper()
    if "WIN" in s or s == "CLOSED_TP" or p.get("exit_reason") == "TP_HIT":
        return True
    if "LOSS" in s or s == "CLOSED_SL" or p.get("exit_reason") == "SL_HIT":
        return False
    pnl = p.get("realized_pnl_pct")
    if pnl is not None:
        return pnl > 0
    return None


def _fetch_current_prices(symbols: list[str]) -> dict[str, float]:
    """Fetch current prices from Bybit (Binance is geo-blocked in CI)."""
    prices = {}
    # Try Bybit batch
    try:
        url = "https://api.bybit.com/v5/market/tickers?category=spot"
        req = urllib.request.Request(url, headers={"User-Agent": "FC-PRO/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        if data.get("retCode") == 0:
            for item in data["result"]["list"]:
                prices[item["symbol"].upper()] = float(item["lastPrice"])
    except Exception as e:
        print(f"  [WARN] Bybit batch fetch failed: {e}", file=sys.stderr)

    # Fallback: CoinGecko for missing symbols
    missing = [s for s in symbols if s not in prices]
    if missing:
        try:
            # Map common symbols to CoinGecko IDs
            cg_map = {
                "BTCUSDT": "bitcoin", "ETHUSDT": "ethereum", "SOLUSDT": "solana",
                "DOGEUSDT": "dogecoin", "ADAUSDT": "cardano", "XRPUSDT": "ripple",
                "DOTUSDT": "polkadot", "AVAXUSDT": "avalanche-2", "LINKUSDT": "chainlink",
                "BNBUSDT": "binancecoin", "PEPEUSDT": "pepe", "SHIBUSDT": "shiba-inu",
                "MATICUSDT": "matic-network", "NEARUSDT": "near", "APTUSDT": "aptos",
            }
            ids = [cg_map[s] for s in missing if s in cg_map]
            if ids:
                url = f"https://api.coingecko.com/api/v3/simple/price?ids={','.join(ids)}&vs_currencies=usd"
                req = urllib.request.Request(url, headers={"User-Agent": "FC-PRO/1.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    cg = json.loads(resp.read().decode())
                for sym, cg_id in cg_map.items():
                    if cg_id in cg and sym in missing:
                        prices[sym] = cg[cg_id]["usd"]
        except Exception as e:
            print(f"  [WARN] CoinGecko fallback failed: {e}", file=sys.stderr)

    return prices


# ── Core Logic ──────────────────────────────────────────────────

def compute_system_wrs() -> dict[str, dict]:
    """Compute forward win rate for each system from closed picks."""
    results = {}
    for sys_id, sys_info in SYSTEMS.items():
        wins, losses = 0, 0

        # Check closed picks file
        if sys_info.get("closed"):
            closed_data = _load_json(REPO_ROOT / sys_info["closed"])
            if closed_data:
                closed_list = _extract_picks(closed_data)
                for p in closed_list:
                    w = _is_win(p)
                    if w is True:
                        wins += 1
                    elif w is False:
                        losses += 1

        # Also check active picks for closed ones
        active_data = _load_json(REPO_ROOT / sys_info["active"])
        if active_data:
            for p in _extract_picks(active_data):
                if _is_closed(p):
                    w = _is_win(p)
                    if w is True:
                        wins += 1
                    elif w is False:
                        losses += 1

        # Also check per-pick forward_wr if available
        total = wins + losses
        wr = wins / total if total > 0 else 0.0
        results[sys_id] = {
            "name": sys_info["name"],
            "wins": wins,
            "losses": losses,
            "total": total,
            "wr": wr,
            "qualified": total >= MIN_CLOSED_TRADES and wr >= MIN_SYSTEM_WR,
        }
    return results


def collect_actionable_picks(system_wrs: dict, current_prices: dict) -> list[dict]:
    """Collect and score all actionable picks from qualified systems."""
    picks = []

    for sys_id, sys_info in SYSTEMS.items():
        wr_data = system_wrs.get(sys_id, {})

        # Use per-pick forward_wr as override if system-level WR is unknown
        system_qualified = wr_data.get("qualified", False)
        system_wr = wr_data.get("wr", 0)

        active_data = _load_json(REPO_ROOT / sys_info["active"])
        if not active_data:
            continue

        for p in _extract_picks(active_data):
            if _is_closed(p):
                continue

            # Get entry, TP, SL
            entry = p.get("entry_price") or p.get("entryPrice") or 0
            tp = p.get("take_profit") or p.get("tp_price") or p.get("targetPrice") or p.get("tp1_price") or 0
            sl = p.get("stop_loss") or p.get("sl_price") or p.get("stopPrice") or 0
            if not entry or not tp:
                continue

            sym = _norm_sym(p.get("symbol") or p.get("pair") or "")
            direction = _get_direction(p)
            if not sym or not direction:
                continue

            # Per-pick forward WR override (Alpha Engine, KIMI provide this)
            pick_fwd_wr = p.get("forward_wr")
            pick_fwd_trades = p.get("forward_trades", 0)
            effective_wr = system_wr
            if pick_fwd_wr is not None and pick_fwd_trades >= MIN_CLOSED_TRADES:
                effective_wr = pick_fwd_wr
                if effective_wr >= MIN_SYSTEM_WR:
                    system_qualified = True  # Override system qualification

            if not system_qualified and effective_wr < MIN_SYSTEM_WR:
                continue

            # Calculate entry room
            cur_price = current_prices.get(sym) or p.get("current_price") or p.get("currentPrice")
            if not cur_price:
                continue

            if direction == "LONG":
                if tp <= entry:
                    continue
                entry_room_used = (cur_price - entry) / (tp - entry)
            else:
                if entry <= tp:
                    continue
                entry_room_used = (entry - cur_price) / (entry - tp)

            entry_room_used = max(0, min(1, entry_room_used))
            if entry_room_used > MAX_ENTRY_ROOM_USED:
                continue  # Too late to enter

            # Risk/Reward
            rr = abs(tp - entry) / abs(entry - sl) if sl and abs(entry - sl) > 0 else 0

            # Confidence
            conf = p.get("confidence") or p.get("ml_score") or 0.5

            # Score: WR * remaining room
            score = effective_wr * (1 - entry_room_used)

            strategy = p.get("strategy") or p.get("algorithm") or p.get("strategy_name") or "default"

            picks.append({
                "symbol": sym,
                "direction": direction,
                "entry_price": entry,
                "tp_price": tp,
                "sl_price": sl,
                "current_price": cur_price,
                "entry_room_pct": round((1 - entry_room_used) * 100, 1),
                "system": sys_info["name"],
                "system_id": sys_id,
                "system_wr": round(effective_wr * 100, 1),
                "strategy": strategy,
                "confidence": round(conf, 3),
                "risk_reward": round(rr, 2),
                "score": round(score, 4),
                "tp_pct": round(abs(tp - entry) / entry * 100, 2),
                "sl_pct": round(abs(sl - entry) / entry * 100, 2),
            })

    # Sort by score descending
    picks.sort(key=lambda x: x["score"], reverse=True)

    # ── Conflict Detection ──────────────────────────────────────
    # Group picks by symbol. If the same symbol has LONG and SHORT from different
    # systems, flag both. The higher-scored pick stays primary; the lower one gets
    # a conflict warning. Users can then investigate which system to trust.
    by_symbol: dict[str, list[dict]] = {}
    for p in picks:
        by_symbol.setdefault(p["symbol"], []).append(p)

    for sym, sym_picks in by_symbol.items():
        dirs = {p["direction"] for p in sym_picks}
        if len(dirs) > 1:  # Both LONG and SHORT exist
            # Sort by score — highest is primary, rest are conflicted
            sym_picks.sort(key=lambda x: x["score"], reverse=True)
            primary = sym_picks[0]
            primary["conflict"] = False
            primary["conflict_warning"] = None
            # Build conflict info for primary (so it shows the opposing signal)
            opposing = [p for p in sym_picks[1:] if p["direction"] != primary["direction"]]
            if opposing:
                opp = opposing[0]
                primary["conflict_warning"] = (
                    f"⚠️ CONFLICT: {opp['system']} says {opp['direction']} "
                    f"(score {opp['score']:.3f}, {opp['system_wr']}% WR)"
                )
            for p in sym_picks[1:]:
                if p["direction"] != primary["direction"]:
                    p["conflict"] = True
                    p["conflict_warning"] = (
                        f"⚠️ CONFLICTS with {primary['system']} {primary['direction']} "
                        f"(score {primary['score']:.3f}, {primary['system_wr']}% WR)"
                    )
                else:
                    p["conflict"] = False
                    p["conflict_warning"] = None

    return picks


# ── Discord Embed ───────────────────────────────────────────────

def _format_pick_line(p: dict) -> str:
    """Format a single pick as a Discord embed line."""
    emoji = "📈" if p["direction"] == "LONG" else "📉"
    room_bar = "█" * int(p["entry_room_pct"] / 10) + "░" * (10 - int(p["entry_room_pct"] / 10))
    conflict_line = ""
    if p.get("conflict_warning"):
        conflict_line = f"\n  🔴 **{p['conflict_warning']}**"
    if p.get("conflict"):
        emoji = "🔴"  # Red circle for conflicted pick (losing side)
    elif p.get("conflict_warning"):
        emoji = "⚠️"  # Warning for primary pick that has a conflict
    return (
        f"**{emoji} {p['symbol']}** {p['direction']} — {p['system']} ({p['system_wr']}% WR)\n"
        f"  Entry: `${p['entry_price']:,.4g}` → TP: `${p['tp_price']:,.4g}` (+{p['tp_pct']}%)\n"
        f"  Current: `${p['current_price']:,.4g}` | Room to TP: {room_bar} {p['entry_room_pct']}%\n"
        f"  SL: `${p['sl_price']:,.4g}` (-{p['sl_pct']}%) | R:R {p['risk_reward']} | Strategy: `{p['strategy'][:25]}`"
        f"{conflict_line}"
    )


def _build_discord_payloads(picks: list[dict], system_wrs: dict) -> list[dict]:
    """Build multiple Discord payloads to show ALL picks.

    Discord webhook limit: 6000 chars total per message. With 32 picks at ~250 chars
    each, we need multiple messages. Each payload gets one embed under the limit.
    """
    now = datetime.now(timezone.utc).strftime("%b %d, %Y %H:%M UTC")

    if not picks:
        return [{"embeds": [{
            "title": "FC-CRYPTO PRO — No Qualifying Picks Right Now",
            "description": f"Scanned all systems. No picks pass the quality filter (WR>{MIN_SYSTEM_WR*100:.0f}% + Entry Room>{(1-MAX_ENTRY_ROOM_USED)*100:.0f}%).\n\nCheck back after the next scan cycle.",
            "color": 0x888888,
            "footer": {"text": f"FC-PRO v1.0 | {now}"},
        }]}]

    qualified_systems = [f"{v['name']} ({v['wr']*100:.0f}%)" for k, v in system_wrs.items() if v["qualified"]]
    all_lines = [_format_pick_line(p) for p in picks]

    # Pack picks into pages (max ~3800 chars per page)
    MAX_DESC = 3800
    pages = []
    current_lines = []
    current_len = 0

    for line in all_lines:
        line_len = len(line) + 2
        if current_len + line_len > MAX_DESC and current_lines:
            pages.append(current_lines)
            current_lines = []
            current_len = 0
        current_lines.append(line)
        current_len += line_len
    if current_lines:
        pages.append(current_lines)

    # Build one payload per page (each sent as separate webhook request)
    # Red sidebar (0xef4444) for pages containing conflicted picks
    payloads = []
    for idx, page_lines in enumerate(pages):
        desc = "\n\n".join(page_lines)
        has_conflict = "🔴" in desc or "CONFLICT" in desc
        embed_color = 0xef4444 if has_conflict else 0x22c55e
        embed = {"description": desc[:4090], "color": embed_color}
        if idx == 0:
            embed["title"] = f"🏆 FC-CRYPTO PRO — {len(picks)} Top Actionable Picks"
        else:
            embed["title"] = f"📋 FC-PRO — Page {idx + 1}/{len(pages) + 1}"
        payloads.append({"embeds": [embed]})

    # Summary payload (last message)
    conflicts = sum(1 for p in picks if p.get("conflict_warning"))
    summary = f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    summary += f"**Filters:** WR>{MIN_SYSTEM_WR*100:.0f}% | Room to TP >{(1-MAX_ENTRY_ROOM_USED)*100:.0f}% | Min {MIN_CLOSED_TRADES} trades\n"
    summary += f"**Qualified Systems:** {', '.join(qualified_systems) or 'None'}\n"
    summary += f"**{len(picks)}** picks shown — all qualifying active positions"
    if conflicts:
        summary += f"\n🔴 **{conflicts} CONFLICTING SIGNALS** — same symbol, opposite directions from different systems. Picks marked 🔴 have an opposing signal — investigate before trading!"
    payloads.append({"embeds": [{
        "description": summary,
        "color": 0xef4444 if conflicts else 0x3b82f6,
        "footer": {"text": f"FC-PRO v1.0 | Sorted by Score (WR × Room) | {now}"},
    }]})

    return payloads


def send_discord_embed(picks: list[dict], system_wrs: dict):
    try:
        import requests as _req
    except ImportError:
        _req = None

    webhook_keys = ["DISCORD_WEBHOOK_FRESHPICKS", "DISCORD_WEBHOOK_URL"]
    webhooks = [(k, os.environ.get(k)) for k in webhook_keys if os.environ.get(k)]

    if not webhooks:
        print("[ERROR] No Discord webhook URL configured", file=sys.stderr)
        return False

    payloads = _build_discord_payloads(picks, system_wrs)

    # Try each webhook until one works, then send all pages through it
    for wh_name, wh_url in webhooks:
        try:
            # Test with first payload
            if _req:
                resp = _req.post(wh_url, json=payloads[0], timeout=15)
                if resp.status_code not in (200, 204):
                    print(f"  [WARN] {wh_name} returned {resp.status_code}", file=sys.stderr)
                    continue
            else:
                data = json.dumps(payloads[0]).encode("utf-8")
                req = urllib.request.Request(wh_url, data=data, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    if resp.status not in (200, 204):
                        continue

            # First message sent — now send remaining pages with small delay
            sent = 1
            for payload in payloads[1:]:
                time.sleep(0.5)  # Rate limit: Discord allows ~5 req/sec per webhook
                try:
                    if _req:
                        r = _req.post(wh_url, json=payload, timeout=15)
                        if r.status_code in (200, 204):
                            sent += 1
                    else:
                        d = json.dumps(payload).encode("utf-8")
                        rq = urllib.request.Request(wh_url, data=d, headers={"Content-Type": "application/json"})
                        with urllib.request.urlopen(rq, timeout=15):
                            sent += 1
                except Exception as e:
                    print(f"  [WARN] Page send failed: {e}", file=sys.stderr)

            print(f"  [OK] Discord: {sent}/{len(payloads)} messages sent via {wh_name} ({len(picks)} picks)")
            return True

        except Exception as e:
            print(f"  [WARN] {wh_name} failed: {e}", file=sys.stderr)

    print("[ERROR] All Discord webhooks failed", file=sys.stderr)
    return False


def _all_active_count():
    """Generator of all active picks for counting."""
    for sys_id, sys_info in SYSTEMS.items():
        active_data = _load_json(REPO_ROOT / sys_info["active"])
        if active_data:
            for p in _extract_picks(active_data):
                if not _is_closed(p):
                    yield p


# ── Main ────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("FC-CRYPTO PRO — Top Actionable Picks Scanner")
    print("=" * 60)

    # 1. Compute system win rates
    print("\n[1/4] Computing system forward win rates...")
    system_wrs = compute_system_wrs()
    for sys_id, data in system_wrs.items():
        status = "✓ QUALIFIED" if data["qualified"] else "✗ filtered"
        print(f"  {data['name']:25s} | {data['wins']}W/{data['losses']}L ({data['wr']*100:.0f}% WR) | {status}")

    # 2. Collect symbols for price fetch
    print("\n[2/4] Collecting active picks from all systems...")
    all_symbols = set()
    for sys_id, sys_info in SYSTEMS.items():
        active_data = _load_json(REPO_ROOT / sys_info["active"])
        if active_data:
            for p in _extract_picks(active_data):
                if not _is_closed(p):
                    sym = _norm_sym(p.get("symbol") or p.get("pair") or "")
                    if sym:
                        all_symbols.add(sym)
    print(f"  Found {len(all_symbols)} unique symbols across all systems")

    # 3. Fetch current prices
    print("\n[3/4] Fetching current prices (Bybit + CoinGecko fallback)...")
    current_prices = _fetch_current_prices(list(all_symbols))
    print(f"  Got prices for {len(current_prices)} symbols")

    # 4. Score and filter
    print("\n[4/4] Scoring and filtering picks...")
    picks = collect_actionable_picks(system_wrs, current_prices)
    print(f"  {len(picks)} picks qualify (WR>{MIN_SYSTEM_WR*100:.0f}%, Room>{(1-MAX_ENTRY_ROOM_USED)*100:.0f}%)")

    if picks:
        # Show conflicts first
        conflicted = [p for p in picks if p.get("conflict_warning")]
        if conflicted:
            syms = {p["symbol"] for p in conflicted}
            print(f"\n  ⚠️  CONFLICTS DETECTED on {len(syms)} symbol(s): {', '.join(sorted(syms))}")
            for p in conflicted:
                print(f"     {p['symbol']} {p['direction']} ({p['system']}) — {p.get('conflict_warning', '')}")

        print("\n  TOP PICKS:")
        for i, p in enumerate(picks[:10]):
            flag = " ⚠️" if p.get("conflict_warning") else ""
            print(f"  #{i+1} {p['symbol']:12s} {p['direction']:5s} | {p['system']:20s} | WR:{p['system_wr']:5.1f}% | Room to TP:{p['entry_room_pct']:5.1f}% | Score:{p['score']:.3f}{flag}")

    # 5. Save results
    out_path = REPO_ROOT / "data" / "fc_crypto_pro_picks.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "filters": {
                "min_system_wr": MIN_SYSTEM_WR,
                "max_entry_room_used": MAX_ENTRY_ROOM_USED,
                "min_closed_trades": MIN_CLOSED_TRADES,
            },
            "system_wrs": {k: {**v, "wr": round(v["wr"], 4)} for k, v in system_wrs.items()},
            "picks": picks,
            "total_qualifying": len(picks),
        }, f, indent=2)
    print(f"\n  Saved to {out_path}")

    # 6. Send to Discord
    print("\n[5/5] Sending to Discord...")
    send_discord_embed(picks, system_wrs)

    print(f"\n{'=' * 60}")
    print(f"FC-CRYPTO PRO complete: {len(picks)} qualifying picks")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
