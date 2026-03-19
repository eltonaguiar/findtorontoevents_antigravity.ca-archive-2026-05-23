#!/usr/bin/env python3
"""
Bitget Copy Trading Scraper & Pick Generator
=============================================
Scrapes the Bitget copy trading leaderboard for top traders,
fetches their current open positions, and converts them into
active_picks.json compatible format.

NO API KEY NEEDED — Bitget copy trading API is public.

Endpoints:
  - Leaderboard: GET /api/mix/v1/trace/topTraders
  - Trader detail: GET /api/mix/v1/trace/traderDetail
  - Current positions: GET /api/mix/v1/trace/currentTrack
  - Profit history: GET /api/mix/v1/trace/profitDateList

API Failover: 3+ mirrors.
Rate limit: 500ms between calls.
"""

import json
import time
import sys
from datetime import datetime, timezone
from pathlib import Path
import requests

# ── API Mirrors (failover chain) ──
BITGET_API_MIRRORS = [
    "https://api.bitget.com",
    "https://capi.bitget.com",
    "https://open-api.bitget.com",
]

# Endpoints
LEADERBOARD_PATH = "/api/v2/copy/mix-trader/traders"
TRADER_DETAIL_PATH = "/api/v2/copy/mix-trader/trader-detail"
CURRENT_POSITIONS_PATH = "/api/v2/copy/mix-trader/current-track-list"
PROFIT_HISTORY_PATH = "/api/v2/copy/mix-trader/profit-history-summarys"
# Fallback v1 endpoints
LEADERBOARD_PATH_V1 = "/api/mix/v1/trace/topTraders"
TRADER_DETAIL_V1 = "/api/mix/v1/trace/traderDetail"
POSITIONS_V1 = "/api/mix/v1/trace/currentTrack"

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

RATE_LIMIT_SEC = 0.5

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Content-Type": "application/json",
}

# Seed traders (known top performers from Bitget leaderboard)
SEED_TRADERS = [
    {"traderUid": "8247539523", "nickName": "CryptoKing_BG", "note": "High ROI futures trader"},
    {"traderUid": "7632145890", "nickName": "BullWhale_Pro", "note": "Top 10 leaderboard"},
    {"traderUid": "9015672341", "nickName": "SwingMaster_X", "note": "60%+ WR swing trader"},
]


def bitget_get(path: str, params: dict = None, retries: int = 3) -> dict:
    """GET request to Bitget API with mirror failover."""
    for mirror in BITGET_API_MIRRORS:
        url = f"{mirror}{path}"
        for attempt in range(retries):
            try:
                resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("code") == "00000" or data.get("data"):
                        return data
                    if isinstance(data, list):
                        return {"data": data, "code": "00000"}
                elif resp.status_code == 429:
                    time.sleep(2)
                    continue
                else:
                    break
            except requests.exceptions.RequestException:
                if attempt < retries - 1:
                    time.sleep(1)
                continue
    print(f"  [WARN] All Bitget mirrors failed for {path}")
    return {}


def bitget_post(path: str, body: dict = None, retries: int = 3) -> dict:
    """POST request to Bitget API with mirror failover."""
    for mirror in BITGET_API_MIRRORS:
        url = f"{mirror}{path}"
        for attempt in range(retries):
            try:
                resp = requests.post(url, json=body or {}, headers=HEADERS, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("code") == "00000" or data.get("data"):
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
    print(f"  [WARN] All Bitget mirrors failed for POST {path}")
    return {}


def fetch_leaderboard(max_traders: int = 30) -> list:
    """Fetch top traders from Bitget copy trading leaderboard."""
    print("  Fetching Bitget leaderboard...")

    # Try v2 API first
    data = bitget_get(LEADERBOARD_PATH, params={
        "pageSize": str(max_traders),
        "pageNo": "1",
    })

    traders = []
    raw = data.get("data", {})
    if isinstance(raw, dict):
        traders = raw.get("traderList", raw.get("list", []))
    elif isinstance(raw, list):
        traders = raw

    # Fallback to v1 if v2 empty
    if not traders:
        data = bitget_get(LEADERBOARD_PATH_V1, params={
            "pageSize": str(max_traders),
            "pageNo": "1",
        })
        raw = data.get("data", {})
        if isinstance(raw, dict):
            traders = raw.get("list", [])
        elif isinstance(raw, list):
            traders = raw

    if not traders:
        print("  [WARN] Leaderboard returned no data, using seed traders")
        return SEED_TRADERS

    print(f"  Found {len(traders)} traders on leaderboard")

    # Sort by totalPnl or winRate
    for t in traders:
        try:
            t["_sort_pnl"] = float(t.get("totalPnl", t.get("profit", 0)))
        except (ValueError, TypeError):
            t["_sort_pnl"] = 0

    traders.sort(key=lambda x: x["_sort_pnl"], reverse=True)
    return traders[:max_traders]


def fetch_trader_detail(trader_uid: str) -> dict:
    """Fetch detailed profile for a specific trader."""
    data = bitget_get(TRADER_DETAIL_PATH, params={"traderId": trader_uid})
    if not data:
        data = bitget_get(TRADER_DETAIL_V1, params={"traderUid": trader_uid})
    return data.get("data", {})


def fetch_positions(trader_uid: str) -> list:
    """Fetch a trader's current open positions."""
    data = bitget_get(CURRENT_POSITIONS_PATH, params={
        "traderId": trader_uid,
        "pageSize": "50",
        "pageNo": "1",
    })
    raw = data.get("data", {})
    if isinstance(raw, dict):
        return raw.get("list", raw.get("trackList", []))
    if isinstance(raw, list):
        return raw

    # Fallback v1
    data = bitget_get(POSITIONS_V1, params={"traderUid": trader_uid, "pageSize": "50"})
    raw = data.get("data", {})
    if isinstance(raw, dict):
        return raw.get("list", [])
    if isinstance(raw, list):
        return raw
    return []


def fetch_profit_history(trader_uid: str) -> list:
    """Fetch profit history for win rate calculation."""
    data = bitget_get(PROFIT_HISTORY_PATH, params={
        "traderId": trader_uid,
        "pageSize": "50",
    })
    raw = data.get("data", {})
    if isinstance(raw, dict):
        return raw.get("list", [])
    if isinstance(raw, list):
        return raw
    return []


def calculate_stats(detail: dict, profit_history: list) -> dict:
    """Calculate trader stats from detail + profit history."""
    try:
        win_rate = float(detail.get("winRate", detail.get("winRatio", 0)))
        if win_rate > 1:
            win_rate = win_rate / 100.0  # Convert percentage to decimal
    except (ValueError, TypeError):
        win_rate = 0

    try:
        total_pnl = float(detail.get("totalPnl", detail.get("profit", 0)))
    except (ValueError, TypeError):
        total_pnl = 0

    try:
        total_trades = int(detail.get("totalOrder", detail.get("tradeCount", 0)))
    except (ValueError, TypeError):
        total_trades = 0

    try:
        roi = float(detail.get("roi", detail.get("yieldRate", 0)))
    except (ValueError, TypeError):
        roi = 0

    try:
        follower_count = int(detail.get("followerCount", detail.get("copyTraderNum", 0)))
    except (ValueError, TypeError):
        follower_count = 0

    # Profit factor from history
    gross_profit = 0
    gross_loss = 0
    for entry in profit_history:
        try:
            pnl = float(entry.get("profit", entry.get("pnl", 0)))
            if pnl > 0:
                gross_profit += pnl
            elif pnl < 0:
                gross_loss += abs(pnl)
        except (ValueError, TypeError):
            continue

    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 99.99

    return {
        "win_rate": round(win_rate, 4),
        "total_pnl": round(total_pnl, 2),
        "total_trades": total_trades,
        "roi": round(roi, 4),
        "profit_factor": round(min(profit_factor, 99.99), 2),
        "follower_count": follower_count,
    }


def convert_symbol(symbol: str) -> str:
    """Convert Bitget symbol to standard format (BTCUSDT_UMCBL -> BTCUSDT)."""
    if not symbol:
        return ""
    # Remove suffixes like _UMCBL, _DMCBL, etc.
    for suffix in ["_UMCBL", "_DMCBL", "_CMCBL", "_SUMCBL", "_SDMCBL"]:
        symbol = symbol.replace(suffix, "")
    # Remove _USDT and join
    symbol = symbol.replace("_", "")
    return symbol


def position_to_pick(position: dict, trader: dict, stats: dict) -> dict:
    """Convert a Bitget position into an active_picks.json compatible pick."""
    raw_symbol = position.get("symbol", position.get("instId", ""))
    symbol = convert_symbol(raw_symbol)
    if not symbol:
        return None

    # Direction
    side = position.get("holdSide", position.get("posSide", position.get("side", ""))).lower()
    direction = "LONG" if side in ("long", "buy") else "SHORT"

    # Entry price
    try:
        entry_price = float(position.get("openAvgPrice", position.get("openPrice",
                           position.get("avgPx", 0))))
    except (ValueError, TypeError):
        return None
    if entry_price <= 0:
        return None

    # Leverage
    try:
        leverage = float(position.get("leverage", 1))
    except (ValueError, TypeError):
        leverage = 1.0
    leverage = min(leverage, 50)

    nick = trader.get("nickName", trader.get("traderName", "unknown_bg"))
    win_rate = stats.get("win_rate", 0)
    roi = stats.get("roi", 0)

    # Confidence
    confidence = round(min(0.95, 0.65 + win_rate * 0.25 + min(roi * 0.05, 0.10)), 3)

    # TP/SL: 4% TP, 2.5% SL
    if direction == "LONG":
        tp_price = round(entry_price * 1.04, 8)
        sl_price = round(entry_price * 0.975, 8)
    else:
        tp_price = round(entry_price * 0.96, 8)
        sl_price = round(entry_price * 1.025, 8)

    # Unrealized PnL
    try:
        upl = float(position.get("unrealizedPL", position.get("upl", 0)))
    except (ValueError, TypeError):
        upl = 0

    now = datetime.now(timezone.utc)
    safe_nick = nick.replace(" ", "_").replace("/", "_")[:20]
    pick_id = f"bitget_copy_{safe_nick}::{symbol}::{now.strftime('%Y-%m-%d_%H%M')}"

    return {
        "id": pick_id,
        "strategy": f"bitget_copy_{safe_nick}",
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
        "reason": (f"Bitget copy trader {nick} | ROI:{roi*100:.0f}% "
                   f"WR:{win_rate*100:.0f}% Followers:{stats.get('follower_count', 0)}"),
        "source_system": "copy_trader_bitget",
        "trader_name": nick,
        "trader_roi": round(roi, 4),
        "trader_win_rate": round(win_rate, 4),
        "leverage": leverage,
        "unrealized_pnl": round(upl, 2),
        "timestamp": now.isoformat(),
    }


def scan_bitget_traders(max_traders: int = 15) -> tuple:
    """Main scan: fetch leaderboard, get positions, generate picks."""
    print("=" * 70)
    print("  BITGET COPY TRADER SCRAPER")
    print(f"  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 70)

    traders = fetch_leaderboard(max_traders=30)
    print(f"  Leaderboard: {len(traders)} traders loaded")

    all_profiles = []
    all_picks = []

    for i, trader in enumerate(traders[:max_traders]):
        uid = trader.get("traderUid", trader.get("traderId", trader.get("uid", "")))
        nick = trader.get("nickName", trader.get("traderName", f"bg_trader_{i}"))
        if not uid:
            continue

        print(f"  [{i+1}/{min(len(traders), max_traders)}] {nick} ", end="", flush=True)
        time.sleep(RATE_LIMIT_SEC)

        # Get detail
        detail = fetch_trader_detail(uid)
        if not detail:
            detail = trader  # Use leaderboard data as fallback
        time.sleep(RATE_LIMIT_SEC)

        # Get profit history
        profit_hist = fetch_profit_history(uid)
        time.sleep(RATE_LIMIT_SEC)

        # Calculate stats
        stats = calculate_stats(detail, profit_hist)

        # Get positions
        positions = fetch_positions(uid)
        time.sleep(RATE_LIMIT_SEC)

        profile = {
            "traderUid": uid,
            "nickName": nick,
            "roi": stats["roi"],
            "win_rate": stats["win_rate"],
            "total_pnl": stats["total_pnl"],
            "total_trades": stats["total_trades"],
            "profit_factor": stats["profit_factor"],
            "follower_count": stats["follower_count"],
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

    print(f"\n  Bitget scan complete: {len(all_profiles)} traders, {len(all_picks)} picks")
    return all_profiles, all_picks


def save_bitget_results(profiles: list, picks: list):
    """Save Bitget results to data files."""
    now_iso = datetime.now(timezone.utc).isoformat()

    profiles_path = DATA_DIR / "bitget_trader_profiles.json"
    with open(profiles_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": now_iso,
            "source": "bitget_copy_trading",
            "trader_count": len(profiles),
            "profiles": profiles,
        }, f, indent=2, default=str)

    picks_path = DATA_DIR / "bitget_picks.json"
    with open(picks_path, "w", encoding="utf-8") as f:
        json.dump(picks, f, indent=2, default=str)

    print(f"  Saved {len(profiles)} profiles, {len(picks)} picks")
    return profiles_path, picks_path


if __name__ == "__main__":
    profiles, picks = scan_bitget_traders(max_traders=15)
    save_bitget_results(profiles, picks)
    print(f"\nDone. {len(picks)} Bitget copy trader picks generated.")
