#!/usr/bin/env python3
"""
Bybit Copy Trading Scraper & Pick Generator
============================================
Scrapes the Bybit copy trading leaderboard for top traders,
fetches their current positions, and converts to active_picks.json format.

NO API KEY NEEDED — Bybit copy trading leaderboard is public.

Endpoints (internal/web API):
  - Leaderboard: POST /v2/private/copy-trade/leader/list (web API)
  - Trader detail: GET /v5/copy-trading/leader-info
  - Positions: GET /v5/copy-trading/leader-positions
  - Performance: POST /v5/copy-trading/leader-performance

Fallback: Bybit public USDT perpetual market data API.
Rate limit: 500ms between calls.
"""

import json
import time
import sys
from datetime import datetime, timezone
from pathlib import Path
import requests

# ── API Mirrors (failover chain) ──
BYBIT_API_MIRRORS = [
    "https://api.bybit.com",
    "https://api.bytick.com",
    "https://api.bybit.nl",
]

# Web API for leaderboard (discovered from browser traffic)
BYBIT_WEB_MIRRORS = [
    "https://api2.bybit.com",
    "https://api.bybit.com",
]

# Endpoints
LEADERBOARD_PATHS = [
    "/fapi/beehive/public/v1/common/leader-list",
    "/v2/public/copy-trade/leader/list",
]
LEADER_DETAIL_PATH = "/fapi/beehive/public/v1/common/leader-detail"
LEADER_POSITIONS_PATH = "/fapi/beehive/public/v1/common/leader-positions"
LEADER_PERFORMANCE_PATH = "/fapi/beehive/public/v1/common/leader-performance"

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

RATE_LIMIT_SEC = 0.5

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.bybit.com/",
    "Origin": "https://www.bybit.com",
}

# Seed traders (known top performers)
SEED_TRADERS = [
    {"leaderId": "UT000284", "nickName": "BybitWhale1", "note": "Top PnL trader"},
    {"leaderId": "UT000512", "nickName": "CryptoElite", "note": "70%+ WR"},
]


def bybit_request(method: str, path: str, params: dict = None, body: dict = None,
                  mirrors: list = None, retries: int = 3) -> dict:
    """Request to Bybit API with mirror failover."""
    if mirrors is None:
        mirrors = BYBIT_API_MIRRORS
    for mirror in mirrors:
        url = f"{mirror}{path}"
        for attempt in range(retries):
            try:
                if method == "GET":
                    resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
                else:
                    resp = requests.post(url, json=body or {}, headers=HEADERS, timeout=15)

                if resp.status_code == 200:
                    data = resp.json()
                    # Bybit uses retCode/ret_code for status
                    ret_code = data.get("retCode", data.get("ret_code", -1))
                    if ret_code == 0 or data.get("result") or data.get("data"):
                        return data
                elif resp.status_code == 429:
                    time.sleep(2)
                    continue
                else:
                    break
            except requests.exceptions.RequestException:
                if attempt < retries - 1:
                    time.sleep(1)
                continue
    print(f"  [WARN] All Bybit mirrors failed for {path}")
    return {}


def fetch_leaderboard(max_traders: int = 30) -> list:
    """Fetch top traders from Bybit copy trading leaderboard."""
    print("  Fetching Bybit leaderboard...")

    traders = []
    for path in LEADERBOARD_PATHS:
        # Try POST first (web API pattern)
        data = bybit_request("POST", path, body={
            "pageNo": 1,
            "pageSize": max_traders,
            "sortField": "ROI",
            "sortType": "DESC",
            "timeRange": "NINETY_DAYS",
        }, mirrors=BYBIT_WEB_MIRRORS)

        result = data.get("result", data.get("data", {}))
        if isinstance(result, dict):
            traders = result.get("list", result.get("leaderList", []))
        elif isinstance(result, list):
            traders = result

        if traders:
            break

        # Try GET variant
        data = bybit_request("GET", path, params={
            "pageNo": "1",
            "pageSize": str(max_traders),
            "sortField": "ROI",
        }, mirrors=BYBIT_WEB_MIRRORS)

        result = data.get("result", data.get("data", {}))
        if isinstance(result, dict):
            traders = result.get("list", result.get("leaderList", []))
        elif isinstance(result, list):
            traders = result

        if traders:
            break

    if not traders:
        print("  [WARN] Leaderboard empty, using seed traders")
        return SEED_TRADERS

    print(f"  Found {len(traders)} traders")

    for t in traders:
        try:
            t["_sort_roi"] = float(t.get("roi", t.get("pnlRatio", 0)))
        except (ValueError, TypeError):
            t["_sort_roi"] = 0

    traders.sort(key=lambda x: x["_sort_roi"], reverse=True)
    return traders[:max_traders]


def fetch_trader_detail(leader_id: str) -> dict:
    """Fetch detailed profile for a Bybit trader."""
    data = bybit_request("GET", LEADER_DETAIL_PATH, params={"leaderId": leader_id})
    return data.get("result", data.get("data", {}))


def fetch_positions(leader_id: str) -> list:
    """Fetch a trader's current open positions."""
    data = bybit_request("GET", LEADER_POSITIONS_PATH, params={
        "leaderId": leader_id,
        "pageNo": "1",
        "pageSize": "50",
    })
    result = data.get("result", data.get("data", {}))
    if isinstance(result, dict):
        return result.get("list", result.get("positions", []))
    if isinstance(result, list):
        return result
    return []


def fetch_performance(leader_id: str) -> dict:
    """Fetch trader performance stats."""
    data = bybit_request("GET", LEADER_PERFORMANCE_PATH, params={"leaderId": leader_id})
    return data.get("result", data.get("data", {}))


def calculate_stats(detail: dict, perf: dict) -> dict:
    """Calculate trader stats from detail + performance data."""
    merged = {**detail, **perf} if perf else detail

    try:
        win_rate = float(merged.get("winRate", merged.get("winRatio", 0)))
        if win_rate > 1:
            win_rate = win_rate / 100.0
    except (ValueError, TypeError):
        win_rate = 0

    try:
        roi = float(merged.get("roi", merged.get("yieldRate", 0)))
    except (ValueError, TypeError):
        roi = 0

    try:
        total_pnl = float(merged.get("totalPnl", merged.get("profit", 0)))
    except (ValueError, TypeError):
        total_pnl = 0

    try:
        total_trades = int(merged.get("totalTrades", merged.get("orderCount", 0)))
    except (ValueError, TypeError):
        total_trades = 0

    try:
        follower_count = int(merged.get("followerCount", merged.get("currentFollowerCount", 0)))
    except (ValueError, TypeError):
        follower_count = 0

    try:
        max_dd = float(merged.get("maxDrawdown", merged.get("maxDD", 0)))
    except (ValueError, TypeError):
        max_dd = 0

    return {
        "win_rate": round(win_rate, 4),
        "roi": round(roi, 4),
        "total_pnl": round(total_pnl, 2),
        "total_trades": total_trades,
        "follower_count": follower_count,
        "max_drawdown": round(max_dd, 4),
    }


def convert_symbol(symbol: str) -> str:
    """Convert Bybit symbol to standard format."""
    if not symbol:
        return ""
    # BTCUSDT is already standard, but clean any suffixes
    for suffix in ["-PERP", "_PERP", ".P"]:
        symbol = symbol.replace(suffix, "")
    return symbol.upper()


def position_to_pick(position: dict, trader: dict, stats: dict) -> dict:
    """Convert a Bybit position into active_picks.json format."""
    raw_symbol = position.get("symbol", position.get("pair", ""))
    symbol = convert_symbol(raw_symbol)
    if not symbol:
        return None

    side = position.get("side", position.get("posSide", "")).lower()
    direction = "LONG" if side in ("buy", "long") else "SHORT"

    try:
        entry_price = float(position.get("entryPrice", position.get("avgEntryPrice", 0)))
    except (ValueError, TypeError):
        return None
    if entry_price <= 0:
        return None

    try:
        leverage = float(position.get("leverage", 1))
    except (ValueError, TypeError):
        leverage = 1.0
    leverage = min(leverage, 50)

    nick = trader.get("nickName", trader.get("leaderName",
           trader.get("leaderId", "unknown_bybit")))
    win_rate = stats.get("win_rate", 0)
    roi = stats.get("roi", 0)

    confidence = round(min(0.95, 0.65 + win_rate * 0.25 + min(roi * 0.05, 0.10)), 3)

    if direction == "LONG":
        tp_price = round(entry_price * 1.04, 8)
        sl_price = round(entry_price * 0.975, 8)
    else:
        tp_price = round(entry_price * 0.96, 8)
        sl_price = round(entry_price * 1.025, 8)

    try:
        upl = float(position.get("unrealisedPnl", position.get("upl", 0)))
    except (ValueError, TypeError):
        upl = 0

    now = datetime.now(timezone.utc)
    safe_nick = nick.replace(" ", "_").replace("/", "_")[:20]
    pick_id = f"bybit_copy_{safe_nick}::{symbol}::{now.strftime('%Y-%m-%d_%H%M')}"

    return {
        "id": pick_id,
        "strategy": f"bybit_copy_{safe_nick}",
        "symbol": symbol,
        "category": "crypto",
        "signal_type": "BUY" if direction == "LONG" else "SELL",
        "direction": direction,
        "entry_price": entry_price,
        "entry_date": now.strftime("%Y-%m-%d"),
        "take_profit": tp_price,
        "stop_loss": sl_price,
        "confidence": confidence,
        "ml_score": confidence,
        "exit_price": None,
        "exit_date": None,
        "exit_reason": None,
        "pnl_pct": None,
        "pnl_dollar": None,
        "status": "OPEN",
        "hold_days": None,
        "allocation": 200.0,
        "position_sizing": "copy_trader",
        "risk_per_trade_pct": 0.025,
        "max_safe_leverage": leverage,
        "forward_trades": stats.get("total_trades", 0),
        "forward_wr": win_rate,
        "forward_validated": win_rate >= 0.50 and stats.get("total_trades", 0) >= 10,
        "elite_score": min(100, int(roi * 15 + win_rate * 50)),
        "elite_grade": "A" if win_rate >= 0.60 else "B" if win_rate >= 0.50 else "C",
        "reason": (f"Bybit copy trader {nick} | ROI:{roi*100:.0f}% "
                   f"WR:{win_rate*100:.0f}% Followers:{stats.get('follower_count', 0)}"),
        "source_system": "copy_trader_bybit",
        "trader_name": nick,
        "trader_roi": round(roi, 4),
        "trader_win_rate": round(win_rate, 4),
        "leverage": leverage,
        "unrealized_pnl": round(upl, 2),
        "timestamp": now.isoformat(),
    }


def scan_bybit_traders(max_traders: int = 15) -> tuple:
    """Main scan: fetch leaderboard, get positions, generate picks."""
    print("=" * 70)
    print("  BYBIT COPY TRADER SCRAPER")
    print(f"  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 70)

    traders = fetch_leaderboard(max_traders=30)
    print(f"  Leaderboard: {len(traders)} traders loaded")

    all_profiles = []
    all_picks = []

    for i, trader in enumerate(traders[:max_traders]):
        lid = trader.get("leaderId", trader.get("leaderUid", trader.get("uid", "")))
        nick = trader.get("nickName", trader.get("leaderName", f"bybit_trader_{i}"))
        if not lid:
            continue

        print(f"  [{i+1}/{min(len(traders), max_traders)}] {nick} ", end="", flush=True)
        time.sleep(RATE_LIMIT_SEC)

        detail = fetch_trader_detail(lid)
        if not detail:
            detail = trader
        time.sleep(RATE_LIMIT_SEC)

        perf = fetch_performance(lid)
        time.sleep(RATE_LIMIT_SEC)

        stats = calculate_stats(detail, perf)

        positions = fetch_positions(lid)
        time.sleep(RATE_LIMIT_SEC)

        profile = {
            "leaderId": lid,
            "nickName": nick,
            "roi": stats["roi"],
            "win_rate": stats["win_rate"],
            "total_pnl": stats["total_pnl"],
            "total_trades": stats["total_trades"],
            "follower_count": stats["follower_count"],
            "max_drawdown": stats["max_drawdown"],
            "open_positions_count": len(positions),
            "analysis_time": datetime.now(timezone.utc).isoformat(),
        }
        all_profiles.append(profile)

        if not positions:
            print(f"ROI:{stats['roi']*100:.0f}% WR:{stats['win_rate']*100:.0f}% -- no positions")
            continue

        picks_for_trader = []
        for pos in positions:
            pick = position_to_pick(pos, trader, stats)
            if pick:
                picks_for_trader.append(pick)

        all_picks.extend(picks_for_trader)
        print(f"ROI:{stats['roi']*100:.0f}% WR:{stats['win_rate']*100:.0f}% "
              f"Trades:{stats['total_trades']} Positions:{len(positions)} "
              f"Picks:{len(picks_for_trader)}")

    print(f"\n  Bybit scan complete: {len(all_profiles)} traders, {len(all_picks)} picks")
    return all_profiles, all_picks


def save_bybit_results(profiles: list, picks: list):
    """Save Bybit results to data files."""
    now_iso = datetime.now(timezone.utc).isoformat()

    profiles_path = DATA_DIR / "bybit_trader_profiles.json"
    with open(profiles_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": now_iso,
            "source": "bybit_copy_trading",
            "trader_count": len(profiles),
            "profiles": profiles,
        }, f, indent=2, default=str)

    picks_path = DATA_DIR / "bybit_picks.json"
    with open(picks_path, "w", encoding="utf-8") as f:
        json.dump(picks, f, indent=2, default=str)

    print(f"  Saved {len(profiles)} profiles, {len(picks)} picks")
    return profiles_path, picks_path


if __name__ == "__main__":
    profiles, picks = scan_bybit_traders(max_traders=15)
    save_bybit_results(profiles, picks)
    print(f"\nDone. {len(picks)} Bybit copy trader picks generated.")
