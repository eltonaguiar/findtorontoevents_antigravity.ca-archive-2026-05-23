#!/usr/bin/env python3
"""
Hyperliquid Top Trader Scraper & Pick Generator
================================================
Scrapes the Hyperliquid leaderboard for top traders, analyzes their trades,
identifies ones with a proven edge, and generates picks in the standard
active_picks.json format for the /audit dashboard.

NO API KEY NEEDED -- Hyperliquid's API is fully public and free.

Discovery: Leaderboard API is at https://stats-data.hyperliquid.xyz/Mainnet/leaderboard
Trade data API is at POST https://api.hyperliquid.xyz/info
"""

import json
import time
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests

# Fix Windows charmap encoding -- force UTF-8 stdout/stderr
if sys.platform == "win32":
    sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', closefd=False, errors='replace')
    sys.stderr = open(sys.stderr.fileno(), mode='w', encoding='utf-8', closefd=False, errors='replace')

# -- Configuration --
HL_INFO_API = "https://api.hyperliquid.xyz/info"
HL_LEADERBOARD_API = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# Minimum criteria for a trader to be tracked
MIN_TRADES = 20           # At least 20 closed fills to analyze
MIN_WIN_RATE = 0.52       # 52%+ win rate (slightly above random to detect real edge)
MAX_DRAWDOWN_PCT = 60     # Max 60% drawdown tolerance
MIN_TOTAL_PNL = 500       # At least $500 total profit

# Portfolio config
PORTFOLIO_STARTING_CAPITAL = 1000.0
MAX_POSITION_PCT = 0.20
MAX_LEVERAGE_CAP = 10

# Known high-performing wallets from leaderboard scrape (March 2026)
SEED_WALLETS = [
    # Top PnL + High ROI traders from HL leaderboard
    ("0x162cc7c861ebd0c06b3d72319201150482518185", "ABC_41M"),                    # $41M PnL, 61% ROI
    ("0x87f9cd15f5050a9283b8896300f7c8cf69ece2cf", "whale_52M"),                  # $52M PnL, 45% ROI
    ("0x399965e15d4e61ec3529cc98b7f7ebb93b733336", "whale_156roi"),              # $6.5M PnL, 156% ROI
    ("0x7839e2f2c375dd2935193f2736167514efff9916", "whale_183roi"),              # $12M PnL, 183% ROI
    ("0xc926ddba8b7617dbc65712f20cf8e1b58b8598d3", "whale_129roi"),              # $9.3M PnL, 129% ROI
    ("0xdf9ea6ec3b7109935ccb4fb267e15ac1fb077ab1", "whale_87roi"),               # $8.6M PnL, 87% ROI
    ("0xff4cd3826ecee12acd4329aada4a2d3419fc463c", "whale_27M"),                  # $27M PnL, 43% ROI
    ("0xecb63caa47c7c4e77f60f1ce858cf28dc2b82b00", "whale_201M"),                # $201M PnL!!! 199% ROI
    ("0x3bcae23e8c380dab4732e9a159c0456f12d866f3", "whale_2370roi"),             # $12M PnL, 2370% ROI!!
    ("0xe4c6ae25959d7fc66cf2dd5965fb78c5e09c4048", "whale_433roi"),              # $14M PnL, 433% ROI
    ("0x023a3d058020fb76cca98f01b3c48c8938a22355", "Auros_66M"),                  # Auros -- $66M PnL, 389% ROI
    ("0xad8be12a452b5b8f9ad9883f6e8e67536627db4b", "whale_1225roi"),             # $10.5M PnL, 1225% ROI
    ("0xdcac85ecae7148886029c20e661d848a4de99ce2", "whale_22M"),                  # $22M PnL, 70% ROI
    ("0x0ddf9bae2af4b874b96d287a5ad42eb47138a902", "PensionFund_24M"),            # "Pension Fund" $24M PnL
    ("0x31dea2516beee92135b96f464eeec3cf292a13f2", "whale_17M_196roi"),           # $17M PnL, 196% ROI
    ("0xec326a384ae965647d87e1f85db46d2efa15ae82", "whale_168roi_monthly"),       # $3.3M PnL, 168% ROI, 146% monthly!
    ("0xe357fa9fecb084f0303ff341b0bc55c89f2bb5ce", "whale_15M_acct"),             # $15M account, $1.8M PnL
    ("0x61ceef212ff4a86933c69fb6aca2fe35d8f2a62b", "whale_7.7M_acct"),            # $7.7M account, actively trading
    ("0x85ecf584f25db6f146718b86d493e33c5af72052", "whale_13M_new"),              # $13M account, new trader
    ("0xefd3ab65915e35105caa462442c9ecc1346728df", "2freres_19M"),                # "2 freres" $18.8M acct
]


def hl_post(payload: dict, retries=3) -> dict:
    """POST to Hyperliquid info API with retry logic and rate limit handling."""
    for attempt in range(retries):
        try:
            resp = requests.post(HL_INFO_API, json=payload, timeout=15)
            if resp.status_code == 429:
                wait = 2 ** attempt + 1
                print(f"  [RATE] 429 - waiting {wait}s...", end="", flush=True)
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(1.5)
            else:
                print(f"  [WARN] HL API failed: {e}")
                return {}


def get_user_state(address: str) -> dict:
    return hl_post({"type": "clearinghouseState", "user": address})


def get_user_fills(address: str, start_time: int = None) -> list:
    payload = {"type": "userFills", "user": address}
    if start_time:
        payload["startTime"] = start_time
    result = hl_post(payload)
    return result if isinstance(result, list) else []


def get_leaderboard() -> list:
    """Fetch the leaderboard from the stats API."""
    try:
        resp = requests.get(HL_LEADERBOARD_API, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict) and "leaderboardRows" in data:
            return data["leaderboardRows"]
        if isinstance(data, list):
            return data
    except Exception as e:
        print(f"  [WARN] Leaderboard API failed: {e}")
    return []


def analyze_trader(address: str, label: str = "") -> dict:
    """Full analysis of a trader's performance from their fill history."""
    print(f"  Analyzing {label or address[:10]}...", end=" ", flush=True)

    state = get_user_state(address)
    if not state:
        print("no state")
        return {"address": address, "label": label, "error": "no_state"}

    margin = state.get("marginSummary", {})
    account_value = float(margin.get("accountValue", 0))

    # Get current positions
    positions = state.get("assetPositions", [])
    open_positions = []
    for pos in positions:
        p = pos.get("position", pos)
        size = float(p.get("szi", 0))
        if size != 0:
            lev = p.get("leverage", {})
            if isinstance(lev, dict):
                lev_val = float(lev.get("value", 1))
            else:
                lev_val = float(lev) if lev else 1.0
            open_positions.append({
                "coin": p.get("coin", ""),
                "size": size,
                "entry_price": float(p.get("entryPx", 0)),
                "unrealized_pnl": float(p.get("unrealizedPnl", 0)),
                "leverage": lev_val,
                "direction": "LONG" if size > 0 else "SHORT",
                "position_value": abs(size) * float(p.get("entryPx", 0)),
            })

    # Get fills (last 90 days)
    ninety_days_ms = int((datetime.now(timezone.utc) - timedelta(days=90)).timestamp() * 1000)
    fills = get_user_fills(address, start_time=ninety_days_ms)

    # Analyze fills
    wins = 0
    losses = 0
    pnl_values = []
    total_pnl = 0
    coins_traded = set()
    trades_by_coin = {}

    for fill in fills:
        coin = fill.get("coin", "")
        coins_traded.add(coin)
        cpnl = float(fill.get("closedPnl", 0))
        if cpnl != 0:
            total_pnl += cpnl
            pnl_values.append(cpnl)
            if cpnl > 0:
                wins += 1
            else:
                losses += 1
            if coin not in trades_by_coin:
                trades_by_coin[coin] = {"fills": 0, "pnl": 0, "wins": 0, "losses": 0}
            trades_by_coin[coin]["fills"] += 1
            trades_by_coin[coin]["pnl"] += cpnl
            trades_by_coin[coin]["wins"] += 1 if cpnl > 0 else 0
            trades_by_coin[coin]["losses"] += 1 if cpnl < 0 else 0

    total_closed = wins + losses
    win_rate = wins / total_closed if total_closed > 0 else 0

    # Profit factor
    gross_profit = sum(p for p in pnl_values if p > 0)
    gross_loss = abs(sum(p for p in pnl_values if p < 0))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 99.99

    # Max drawdown
    cum = 0
    peak = 0
    max_dd = 0
    for pnl in pnl_values:
        cum += pnl
        if cum > peak:
            peak = cum
        dd = peak - cum
        if dd > max_dd:
            max_dd = dd
    max_dd_pct = (max_dd / max(account_value, 1) * 100) if account_value > 0 else 0

    avg_win = sum(p for p in pnl_values if p > 0) / wins if wins > 0 else 0
    avg_loss = abs(sum(p for p in pnl_values if p < 0) / losses) if losses > 0 else 0

    # Hold time estimation
    coin_times = {}
    for fill in fills:
        coin = fill.get("coin", "")
        t = fill.get("time", 0)
        if t:
            coin_times.setdefault(coin, []).append(t)
    hold_times = []
    for coin, times in coin_times.items():
        times.sort()
        for i in range(1, len(times)):
            gap_h = (times[i] - times[i-1]) / (1000 * 3600)
            if 0.01 < gap_h < 720:
                hold_times.append(gap_h)
    median_hold = sorted(hold_times)[len(hold_times)//2] if hold_times else 0

    top_coins = sorted(trades_by_coin.items(), key=lambda x: x[1]["fills"], reverse=True)[:5]

    # Edge score
    edge = 0
    if win_rate >= 0.70: edge += 25
    elif win_rate >= 0.60: edge += 18
    elif win_rate >= 0.55: edge += 12
    elif win_rate >= 0.52: edge += 5
    if profit_factor >= 3.0: edge += 25
    elif profit_factor >= 2.0: edge += 18
    elif profit_factor >= 1.5: edge += 12
    elif profit_factor >= 1.2: edge += 5
    if total_closed >= 200: edge += 15
    elif total_closed >= 100: edge += 10
    elif total_closed >= 50: edge += 7
    elif total_closed >= 20: edge += 3
    if max_dd_pct < 10: edge += 15
    elif max_dd_pct < 25: edge += 10
    elif max_dd_pct < 40: edge += 5
    if total_pnl > 50000: edge += 20
    elif total_pnl > 10000: edge += 14
    elif total_pnl > 1000: edge += 8
    elif total_pnl > 500: edge += 3

    # Qualify based on edge metrics — don't require open positions
    # (traders may be temporarily flat but still have a proven edge worth tracking)
    qualified = (
        total_closed >= MIN_TRADES and
        win_rate >= MIN_WIN_RATE and
        max_dd_pct < MAX_DRAWDOWN_PCT and
        total_pnl >= MIN_TOTAL_PNL
    )
    has_positions = len(open_positions) > 0

    status_icon = "[OK+POS]" if qualified and has_positions else "[OK]" if qualified else "[SKIP]"
    pos_note = f"Pos:{len(open_positions)}" if has_positions else "FLAT"
    print(f"{status_icon} WR:{win_rate*100:.0f}% PnL:${total_pnl:,.0f} PF:{profit_factor:.1f} "
          f"Trades:{total_closed} {pos_note} Edge:{edge}")

    return {
        "address": address,
        "label": label,
        "account_value": round(account_value, 2),
        "total_realized_pnl": round(total_pnl, 2),
        "win_rate": round(win_rate, 4),
        "total_trades": total_closed,
        "wins": wins,
        "losses": losses,
        "profit_factor": round(min(profit_factor, 99.99), 2),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "max_drawdown_pct": round(max_dd_pct, 2),
        "median_hold_hours": round(median_hold, 2),
        "edge_score": min(edge, 100),
        "coins_traded": list(coins_traded)[:20],
        "top_coins": [(c, d["fills"], round(d["pnl"], 2)) for c, d in top_coins],
        "open_positions": open_positions,
        "fill_count": len(fills),
        "analysis_time": datetime.now(timezone.utc).isoformat(),
        "qualified": qualified,
    }


def generate_picks(profile: dict) -> list:
    """Convert a trader's open positions into audit-compatible picks."""
    picks = []
    addr = profile["address"]
    label = profile.get("label", addr[:8])
    edge = profile.get("edge_score", 50)
    wr = profile.get("win_rate", 0.5)
    pf = profile.get("profit_factor", 1.0)
    now = datetime.now(timezone.utc)

    for pos in profile.get("open_positions", []):
        coin = pos["coin"]
        direction = pos["direction"]
        entry = pos["entry_price"]
        lev = min(pos.get("leverage", 1), MAX_LEVERAGE_CAP)
        upl = pos.get("unrealized_pnl", 0)

        if entry <= 0:
            continue

        # Check if position has already moved significantly from entry
        # If so, use current market price as "our entry" since we're detecting it now
        current_pnl_pct = abs(upl) / (abs(pos.get("size", 1)) * entry) if entry > 0 else 0
        position_is_stale = current_pnl_pct > 0.10  # >10% unrealized = old position

        # For stale positions, fetch current price as our effective entry
        effective_entry = entry
        if position_is_stale:
            try:
                import requests as _req
                _resp = _req.get(f"https://api.binance.com/api/v3/ticker/price?symbol={coin}USDT", timeout=3)
                if _resp.status_code == 200:
                    effective_entry = float(_resp.json().get("price", entry))
            except Exception:
                pass

        # TP/SL: use 3% TP, 2% SL (1.5:1 R:R) from effective entry
        tp_pct = 0.03 if edge >= 60 else 0.025
        sl_pct = 0.02 if edge >= 60 else 0.018

        if direction == "LONG":
            tp = round(effective_entry * (1 + tp_pct), 8)
            sl = round(effective_entry * (1 - sl_pct), 8)
        else:
            tp = round(effective_entry * (1 - tp_pct), 8)
            sl = round(effective_entry * (1 + sl_pct), 8)

        confidence = round(min(0.95, 0.35 + edge / 200 + wr * 0.25), 3)
        pick_id = f"copy_hl_{label}::{coin}USDT::{now.strftime('%Y-%m-%d_%H%M')}"

        picks.append({
            "id": pick_id,
            "strategy": f"copy_hl_{label}",
            "symbol": f"{coin}USDT",
            "category": "crypto",
            "signal_type": "BUY" if direction == "LONG" else "SELL",
            "direction": direction,
            "entry_price": effective_entry,
            "original_trader_entry": entry,
            "entry_date": now.strftime("%Y-%m-%d"),
            "detected_at": now.isoformat(),
            "position_is_stale": position_is_stale,
            "take_profit": tp,
            "stop_loss": sl,
            "confidence": confidence,
            "ml_score": confidence,
            "exit_price": None,
            "exit_date": None,
            "exit_reason": None,
            "pnl_pct": None,
            "pnl_dollar": None,
            "status": "OPEN",
            "hold_days": None,
            "allocation": PORTFOLIO_STARTING_CAPITAL * MAX_POSITION_PCT,
            "position_sizing": "copy_trader",
            "risk_per_trade_pct": 0.02,
            "max_safe_leverage": lev,
            "forward_trades": profile.get("total_trades", 0),
            "forward_wr": wr,
            "forward_validated": wr >= MIN_WIN_RATE and profile.get("total_trades", 0) >= MIN_TRADES,
            "elite_score": edge,
            "elite_grade": "A" if edge >= 70 else "B" if edge >= 50 else "C",
            "reason": (f"Copy HL trader {label} | WR:{wr*100:.0f}% PF:{pf:.1f} "
                       f"PnL:${profile.get('total_realized_pnl',0):,.0f} Edge:{edge}"),
            "source_system": "copy_trader_intel",
            "trader_address": addr,
            "trader_pnl": profile.get("total_realized_pnl", 0),
            "trader_account_value": profile.get("account_value", 0),
            "unrealized_pnl": pos.get("unrealized_pnl", 0),
            "timestamp": now.isoformat(),
        })

    return picks


def run_full_scan():
    """Main scan: discover traders from leaderboard + seeds, analyze, generate picks."""
    print("=" * 70)
    print("  HYPERLIQUID COPY TRADER INTELLIGENCE SCANNER")
    print(f"  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 70)

    # Step 1: Build address list from leaderboard + seeds
    addresses = {}  # addr -> label

    # Add seed wallets first (highest priority)
    for addr, label in SEED_WALLETS:
        addresses[addr.lower()] = label

    # Try leaderboard API for more
    print("\n  Fetching leaderboard...")
    lb = get_leaderboard()
    if lb:
        print(f"  Found {len(lb)} leaderboard entries")
        for entry in lb[:50]:
            addr = entry.get("ethAddress", entry.get("address", ""))
            if addr and addr.lower() not in addresses:
                display = entry.get("displayName", addr[:8])
                addresses[addr.lower()] = f"lb_{display}"
    else:
        print("  Leaderboard API unavailable -- using seed wallets only")

    addr_list = list(addresses.items())
    print(f"  Total addresses to analyze: {len(addr_list)}")

    # Step 2: Analyze each
    all_profiles = []
    qualified = []

    for addr, label in addr_list:
        try:
            profile = analyze_trader(addr, label)
            all_profiles.append(profile)
            if profile.get("qualified"):
                qualified.append(profile)
            time.sleep(0.8)  # Rate limit: ~1.2 req/sec to avoid 429s
        except Exception as e:
            print(f"  [ERROR] {label}: {str(e).encode('ascii', 'replace').decode()}")

    qualified.sort(key=lambda x: x.get("edge_score", 0), reverse=True)

    # Step 3: Generate picks
    all_picks = []
    for p in qualified[:15]:
        picks = generate_picks(p)
        all_picks.extend(picks)
        if picks:
            for pk in picks:
                print(f"  [PICK] {pk['direction']} {pk['symbol']} @ {pk['entry_price']:.4f} | "
                      f"Edge:{pk['elite_score']} | {pk['reason'][:60]}")

    # Step 4: Save everything
    now_iso = datetime.now(timezone.utc).isoformat()

    with open(DATA_DIR / "trader_profiles.json", "w") as f:
        json.dump({"generated_at": now_iso, "profiles": all_profiles}, f, indent=2, default=str)

    with open(DATA_DIR / "qualified_traders.json", "w") as f:
        json.dump({"generated_at": now_iso, "traders": [
            {k: v for k, v in p.items() if k != "open_positions"}
            for p in qualified
        ]}, f, indent=2, default=str)

    with open(DATA_DIR / "active_picks.json", "w") as f:
        json.dump(all_picks, f, indent=2, default=str)

    # Portfolio tracker
    portfolios = {}
    for p in qualified[:15]:
        lbl = p.get("label", p["address"][:8])
        portfolios[f"copy_hl_{lbl}"] = {
            "starting_capital": PORTFOLIO_STARTING_CAPITAL,
            "current_value": PORTFOLIO_STARTING_CAPITAL,
            "total_return_pct": 0,
            "open_trades": len(p.get("open_positions", [])),
            "edge_score": p["edge_score"],
            "win_rate": p["win_rate"],
            "trader_pnl": p["total_realized_pnl"],
            "created_at": now_iso,
        }
    with open(DATA_DIR / "portfolio_tracker.json", "w") as f:
        json.dump({"generated_at": now_iso, "portfolios": portfolios}, f, indent=2, default=str)

    print(f"\n{'='*70}")
    print(f"  RESULTS")
    print(f"  Scanned: {len(all_profiles)} | Qualified: {len(qualified)} | Picks: {len(all_picks)}")
    print(f"  Files saved to: {DATA_DIR}")
    print(f"{'='*70}\n")

    return qualified, all_picks


if __name__ == "__main__":
    run_full_scan()
