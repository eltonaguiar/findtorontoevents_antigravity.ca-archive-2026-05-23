#!/usr/bin/env python3
"""
Polymarket Wallet Intelligence Scanner
======================================

Uses Polymarket's public data API to discover leaderboard wallets, score them
on crypto-only resolved positions, and convert their current crypto positions
into copy-trader picks.

Primary endpoints:
  - GET https://data-api.polymarket.com/v1/leaderboard
  - GET https://data-api.polymarket.com/closed-positions
  - GET https://data-api.polymarket.com/positions

The goal is not to mirror every profitable Polymarket bettor. It is to find
wallets with repeatable crypto directional edge and copy only their current
crypto positioning.
"""

from __future__ import annotations

import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Fix Windows UTF-8
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

LEADERBOARD_URL = "https://data-api.polymarket.com/v1/leaderboard"
POSITIONS_URL = "https://data-api.polymarket.com/positions"
CLOSED_POSITIONS_URL = "https://data-api.polymarket.com/closed-positions"
BINANCE_PRICE_URL = "https://api.binance.com/api/v3/ticker/price"

REQUEST_TIMEOUT = 20
REQUEST_HEADERS = {
    "User-Agent": "CopyTraderIntel-Polymarket/1.0",
    "Accept": "application/json",
}

LEADERBOARD_LIMIT = 50
MAX_QUALIFIED_TRADERS = 10
CLOSED_POSITIONS_LIMIT = 200
OPEN_POSITIONS_LIMIT = 200

MIN_SYMBOL_DECISIONS = 2   # Lowered from 5: PM whales rarely have 5+ crypto-specific decisions
MIN_SYMBOL_WIN_RATE = 0.50  # Lowered from 0.60: 50% WR with positive PnL is still an edge
MIN_SYMBOL_TOTAL_PNL = 50.0  # Lowered from 500: $50+ total PnL per symbol is meaningful for PM
MIN_DIRECTIONAL_DOMINANCE = 0.65
MIN_SIGNAL_NOTIONAL = 100.0
MAX_SIGNAL_HOURS = 24 * 14

_SPOT_CACHE: dict[str, float | None] = {}

ASSET_RULES: tuple[tuple[str, tuple[re.Pattern[str], ...]], ...] = (
    ("BTCUSDT", (re.compile(r"\bbitcoin\b", re.I), re.compile(r"\bbtc\b", re.I))),
    ("ETHUSDT", (re.compile(r"\bethereum\b", re.I), re.compile(r"\beth\b", re.I))),
    ("SOLUSDT", (re.compile(r"\bsolana\b", re.I),)),
    ("XRPUSDT", (re.compile(r"\bripple\b", re.I), re.compile(r"\bxrp\b", re.I))),
    ("DOGEUSDT", (re.compile(r"\bdogecoin\b", re.I), re.compile(r"\bdoge\b", re.I))),
    ("ADAUSDT", (re.compile(r"\bcardano\b", re.I), re.compile(r"\bada\b", re.I))),
    ("BNBUSDT", (re.compile(r"\bbinance coin\b", re.I), re.compile(r"\bbnb\b", re.I))),
    # Only match the ticker; the word "Avalanche" collides with NHL markets.
    ("AVAXUSDT", (re.compile(r"\bavax\b", re.I),)),
)


def _fetch_json(url: str, params: dict[str, Any] | None = None) -> Any:
    """Fetch JSON with stdlib only."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=REQUEST_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"  [WARN] HTTP {exc.code} for {url}")
    except urllib.error.URLError as exc:
        print(f"  [WARN] URL error for {url}: {exc.reason}")
    except Exception as exc:
        print(f"  [WARN] Fetch failed for {url}: {exc}")
    return None


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_dt(raw: Any) -> datetime | None:
    if not raw:
        return None
    text = str(raw).strip().replace("Z", "+00:00")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        # Date-only fields from Polymarket should stay valid for the full day.
        text = f"{text}T23:59:59+00:00"
    for fmt in (None, "%Y-%m-%d"):
        try:
            if fmt is None:
                dt = datetime.fromisoformat(text)
            else:
                dt = datetime.strptime(text, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def _wallet_alias(user_name: str, wallet: str) -> str:
    base = (user_name or wallet).lower()
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    if not base:
        base = wallet.lower().replace("0x", "pm_")
    if base.startswith("0x"):
        base = f"pm_{base[2:10]}"
    return base[:32]


def _row_text(row: dict[str, Any]) -> str:
    return " ".join(
        str(row.get(key, "") or "")
        for key in ("title", "slug", "eventSlug", "icon")
    )


def _extract_symbol(row: dict[str, Any]) -> str | None:
    text = _row_text(row)
    for symbol, patterns in ASSET_RULES:
        if any(pattern.search(text) for pattern in patterns):
            return symbol
    return None


def _infer_direction(title: str, outcome: str) -> str | None:
    """Infer spot direction from the market title plus the held outcome."""
    title_l = (title or "").lower()
    outcome_l = (outcome or "").lower().strip()

    if not title_l or not outcome_l:
        return None

    if "up or down" in title_l:
        if outcome_l == "up":
            return "LONG"
        if outcome_l == "down":
            return "SHORT"
        return None

    if "between" in title_l:
        return None

    if re.search(r"\b(reach|hit|above|over|at least|exceed|surpass)\b", title_l):
        if outcome_l == "yes":
            return "LONG"
        if outcome_l == "no":
            return "SHORT"
        return None

    if re.search(r"\b(dip|below|under|drop|fall)\b", title_l):
        if outcome_l == "yes":
            return "SHORT"
        if outcome_l == "no":
            return "LONG"
        return None

    return None


def _historical_exposure(row: dict[str, Any]) -> float:
    initial_value = _safe_float(row.get("initialValue"))
    if initial_value > 0:
        return abs(initial_value)
    total_bought = _safe_float(row.get("totalBought"))
    avg_price = _safe_float(row.get("avgPrice"))
    if total_bought > 0 and avg_price > 0:
        return abs(total_bought * avg_price)
    return abs(_safe_float(row.get("size")) * _safe_float(row.get("curPrice") or row.get("avgPrice")))


def _open_exposure(row: dict[str, Any]) -> float:
    current_value = _safe_float(row.get("currentValue"))
    if current_value > 0:
        return abs(current_value)
    size = _safe_float(row.get("size"))
    cur_price = _safe_float(row.get("curPrice") or row.get("avgPrice"))
    return abs(size * cur_price)


def _group_directional_markets(
    rows: list[dict[str, Any]],
    *,
    use_open_notional: bool,
) -> list[dict[str, Any]]:
    """Collapse per-outcome rows into directional per-market summaries."""
    grouped: dict[str, dict[str, Any]] = {}
    now = datetime.now(timezone.utc)

    for row in rows:
        symbol = _extract_symbol(row)
        direction = _infer_direction(row.get("title", ""), row.get("outcome", ""))
        if not symbol or not direction:
            continue

        end_dt = _parse_dt(row.get("endDate"))
        if use_open_notional:
            if end_dt is None:
                continue
            hours_to_expiry = (end_dt - now).total_seconds() / 3600
            if hours_to_expiry <= 0 or hours_to_expiry > MAX_SIGNAL_HOURS:
                continue
            exposure = _open_exposure(row)
        else:
            exposure = _historical_exposure(row)

        if exposure <= 0:
            continue

        key = str(row.get("conditionId") or row.get("slug") or row.get("eventSlug") or "")
        if not key:
            continue

        group = grouped.setdefault(
            key,
            {
                "condition_id": key,
                "symbol": symbol,
                "title": row.get("title", ""),
                "slug": row.get("slug", ""),
                "event_slug": row.get("eventSlug", ""),
                "end_date": row.get("endDate", ""),
                "notional_by_direction": defaultdict(float),
                "pnl_by_direction": defaultdict(float),
                "row_count": 0,
            },
        )
        group["notional_by_direction"][direction] += exposure
        group["pnl_by_direction"][direction] += _safe_float(row.get("realizedPnl"))
        group["row_count"] += 1

    results: list[dict[str, Any]] = []
    for group in grouped.values():
        long_notional = group["notional_by_direction"].get("LONG", 0.0)
        short_notional = group["notional_by_direction"].get("SHORT", 0.0)
        total_notional = long_notional + short_notional
        if total_notional <= 0:
            continue

        dominant_direction = "LONG" if long_notional >= short_notional else "SHORT"
        dominant_notional = max(long_notional, short_notional)
        dominance = dominant_notional / total_notional
        if dominance < MIN_DIRECTIONAL_DOMINANCE:
            continue

        results.append(
            {
                "condition_id": group["condition_id"],
                "symbol": group["symbol"],
                "title": group["title"],
                "slug": group["slug"],
                "event_slug": group["event_slug"],
                "end_date": group["end_date"],
                "direction": dominant_direction,
                "dominance": dominance,
                "dominant_notional": dominant_notional,
                "net_pnl": group["pnl_by_direction"].get("LONG", 0.0) + group["pnl_by_direction"].get("SHORT", 0.0),
                "row_count": group["row_count"],
            }
        )

    return results


def fetch_leaderboard(limit: int = LEADERBOARD_LIMIT) -> list[dict[str, Any]]:
    data = _fetch_json(LEADERBOARD_URL, {"limit": limit})
    if isinstance(data, list):
        return data
    return []


def fetch_closed_positions(wallet: str, limit: int = CLOSED_POSITIONS_LIMIT) -> list[dict[str, Any]]:
    data = _fetch_json(CLOSED_POSITIONS_URL, {"user": wallet, "limit": limit})
    if isinstance(data, list):
        return data
    return []


def fetch_open_positions(wallet: str, limit: int = OPEN_POSITIONS_LIMIT) -> list[dict[str, Any]]:
    data = _fetch_json(POSITIONS_URL, {"user": wallet, "limit": limit})
    if isinstance(data, list):
        return data
    return []


def _score_wallet(row: dict[str, Any]) -> dict[str, Any] | None:
    wallet = str(row.get("proxyWallet") or "").lower()
    if not wallet:
        return None

    closed_positions = fetch_closed_positions(wallet)
    directional_history = _group_directional_markets(closed_positions, use_open_notional=False)
    if not directional_history:
        return None

    per_symbol: dict[str, dict[str, Any]] = {}
    for market in directional_history:
        symbol = market["symbol"]
        stats = per_symbol.setdefault(
            symbol,
            {"decisions": 0, "wins": 0, "total_pnl": 0.0, "sample_titles": []},
        )
        stats["decisions"] += 1
        stats["wins"] += 1 if market["net_pnl"] > 0 else 0
        stats["total_pnl"] += market["net_pnl"]
        if len(stats["sample_titles"]) < 3:
            stats["sample_titles"].append(market["title"])

    qualified_symbols: dict[str, dict[str, Any]] = {}
    for symbol, stats in per_symbol.items():
        decisions = int(stats["decisions"])
        wins = int(stats["wins"])
        total_pnl = float(stats["total_pnl"])
        win_rate = wins / decisions if decisions else 0.0
        avg_pnl = total_pnl / decisions if decisions else 0.0
        if (
            decisions >= MIN_SYMBOL_DECISIONS
            and win_rate >= MIN_SYMBOL_WIN_RATE
            and total_pnl >= MIN_SYMBOL_TOTAL_PNL
        ):
            qualified_symbols[symbol] = {
                "decisions": decisions,
                "wins": wins,
                "win_rate": round(win_rate, 4),
                "total_pnl": round(total_pnl, 2),
                "avg_pnl": round(avg_pnl, 2),
                "sample_titles": stats["sample_titles"],
            }

    if not qualified_symbols:
        return None

    alias = _wallet_alias(str(row.get("userName") or ""), wallet)
    total_decisions = sum(v["decisions"] for v in qualified_symbols.values())
    total_wins = sum(v["wins"] for v in qualified_symbols.values())
    total_pnl = sum(v["total_pnl"] for v in qualified_symbols.values())

    return {
        "wallet": wallet,
        "user_name": str(row.get("userName") or wallet),
        "alias": alias,
        "leaderboard_rank": int(_safe_float(row.get("rank"), 0)),
        "leaderboard_pnl": round(_safe_float(row.get("pnl")), 2),
        "leaderboard_volume": round(_safe_float(row.get("vol")), 2),
        "verified_badge": bool(row.get("verifiedBadge")),
        "crypto_decisions": total_decisions,
        "crypto_win_rate": round(total_wins / total_decisions, 4) if total_decisions else 0.0,
        "crypto_total_pnl": round(total_pnl, 2),
        "qualified_symbols": qualified_symbols,
    }


def _fetch_spot_price(symbol: str) -> float | None:
    if symbol in _SPOT_CACHE:
        return _SPOT_CACHE[symbol]
    data = _fetch_json(BINANCE_PRICE_URL, {"symbol": symbol})
    if isinstance(data, dict):
        price = _safe_float(data.get("price"), 0.0)
        _SPOT_CACHE[symbol] = price if price > 0 else None
    else:
        _SPOT_CACHE[symbol] = None
    return _SPOT_CACHE[symbol]


def _tp_sl(entry_price: float, hours_to_expiry: float) -> tuple[float, float, str]:
    if hours_to_expiry <= 6:
        tp_pct, sl_pct, timeframe = 0.015, 0.010, "SCALP"
    elif hours_to_expiry <= 24:
        tp_pct, sl_pct, timeframe = 0.025, 0.015, "INTRADAY"
    elif hours_to_expiry <= 72:
        tp_pct, sl_pct, timeframe = 0.040, 0.020, "SWING"
    else:
        tp_pct, sl_pct, timeframe = 0.060, 0.030, "POSITION"
    return entry_price, tp_pct, sl_pct, timeframe


def _build_pick(
    profile: dict[str, Any],
    symbol_signal: dict[str, Any],
    now: datetime,
) -> dict[str, Any] | None:
    symbol = symbol_signal["symbol"]
    direction = symbol_signal["direction"]
    stats = profile["qualified_symbols"][symbol]
    entry_price = _fetch_spot_price(symbol)
    if not entry_price or entry_price <= 0:
        return None

    hours_to_expiry = symbol_signal["hours_to_expiry"]
    _, tp_pct, sl_pct, timeframe = _tp_sl(entry_price, hours_to_expiry)
    if direction == "LONG":
        take_profit = round(entry_price * (1 + tp_pct), 8)
        stop_loss = round(entry_price * (1 - sl_pct), 8)
        signal_type = "BUY"
    else:
        take_profit = round(entry_price * (1 - tp_pct), 8)
        stop_loss = round(entry_price * (1 + sl_pct), 8)
        signal_type = "SELL"

    wr = float(stats["win_rate"])
    wr_bonus = min(max((wr - 0.55) / 0.25, 0.0), 1.0) * 0.15
    sample_bonus = min(stats["decisions"] / 25.0, 1.0) * 0.10
    pnl_bonus = min(math.log10(max(stats["total_pnl"], 1.0) + 1.0) / 5.0, 1.0) * 0.10
    dominance_bonus = min(max((symbol_signal["dominance"] - 0.60) / 0.40, 0.0), 1.0) * 0.10
    notional_bonus = min(symbol_signal["total_notional"] / 5000.0, 1.0) * 0.05
    confidence = round(min(0.95, 0.55 + wr_bonus + sample_bonus + pnl_bonus + dominance_bonus + notional_bonus), 3)

    strategy = f"copy_pm_{profile['alias']}"
    ts = now.strftime("%Y-%m-%d_%H%M")
    reason = (
        f"Polymarket wallet {profile['user_name']} rank #{profile['leaderboard_rank']} "
        f"is net {direction} {symbol} across {symbol_signal['market_count']} open markets; "
        f"{stats['decisions']} closed crypto decisions, WR {wr:.1%}, PnL ${stats['total_pnl']:,.0f}. "
        f"Lead market: {symbol_signal['lead_title']}"
    )

    return {
        "id": f"{strategy}::{symbol}::{ts}",
        "symbol": symbol,
        "direction": direction,
        "signal_type": signal_type,
        "entry_price": round(entry_price, 8),
        "take_profit": take_profit,
        "stop_loss": stop_loss,
        "confidence": confidence,
        "strategy": strategy,
        "source_system": "copy_trader_polymarket",
        "category": "crypto",
        "status": "OPEN",
        "entry_date": now.strftime("%Y-%m-%d"),
        "timestamp": now.isoformat(),
        "trade_timeframe": timeframe,
        "allocation": 100,
        "position_sizing": "copy_trader",
        "risk_per_trade_pct": 0.01,
        "max_safe_leverage": 2,
        "trader_address": profile["wallet"],
        "trader_name": profile["user_name"],
        "trader_pnl": profile["leaderboard_pnl"],
        "leaderboard_rank": profile["leaderboard_rank"],
        "history_trades": stats["decisions"],
        "history_wr": round(wr, 4),
        "history_avg_pnl": stats["avg_pnl"],
        "history_total_pnl": stats["total_pnl"],
        "history_basis": "polymarket_closed_positions",
        "forward_trades": stats["decisions"],
        "forward_wr": round(wr, 4),
        "forward_validated": False,
        "reason": reason,
        "consensus_count": symbol_signal["market_count"],
        "consensus_sources": [profile["wallet"]],
        "copy_source": "polymarket_wallet",
        "copy_signal": {
            "lead_market": symbol_signal["lead_title"],
            "lead_market_end": symbol_signal["lead_end_date"],
            "hours_to_expiry": round(hours_to_expiry, 2),
            "dominance": round(symbol_signal["dominance"], 4),
            "total_notional": round(symbol_signal["total_notional"], 2),
            "market_titles": symbol_signal["market_titles"][:5],
        },
    }


def _extract_symbol_signals(profile: dict[str, Any]) -> list[dict[str, Any]]:
    open_positions = fetch_open_positions(profile["wallet"])
    markets = _group_directional_markets(open_positions, use_open_notional=True)
    if not markets:
        return []

    by_symbol: dict[str, dict[str, Any]] = {}
    now = datetime.now(timezone.utc)
    for market in markets:
        symbol = market["symbol"]
        if symbol not in profile["qualified_symbols"]:
            continue

        end_dt = _parse_dt(market["end_date"])
        if end_dt is None:
            continue
        hours_to_expiry = (end_dt - now).total_seconds() / 3600
        if hours_to_expiry <= 0:
            continue

        bucket = by_symbol.setdefault(
            symbol,
            {
                "symbol": symbol,
                "notional_by_direction": defaultdict(float),
                "market_count": 0,
                "market_titles": [],
                "lead_title": market["title"],
                "lead_end_date": market["end_date"],
                "lead_notional": 0.0,
            },
        )
        bucket["notional_by_direction"][market["direction"]] += market["dominant_notional"]
        bucket["market_count"] += 1
        if len(bucket["market_titles"]) < 8:
            bucket["market_titles"].append(market["title"])
        if market["dominant_notional"] > bucket["lead_notional"]:
            bucket["lead_notional"] = market["dominant_notional"]
            bucket["lead_title"] = market["title"]
            bucket["lead_end_date"] = market["end_date"]

    signals: list[dict[str, Any]] = []
    for bucket in by_symbol.values():
        long_notional = bucket["notional_by_direction"].get("LONG", 0.0)
        short_notional = bucket["notional_by_direction"].get("SHORT", 0.0)
        total_notional = long_notional + short_notional
        if total_notional < MIN_SIGNAL_NOTIONAL:
            continue

        direction = "LONG" if long_notional >= short_notional else "SHORT"
        dominance = max(long_notional, short_notional) / total_notional
        if dominance < 0.60:
            continue

        lead_dt = _parse_dt(bucket["lead_end_date"])
        if lead_dt is None:
            continue

        signals.append(
            {
                "symbol": bucket["symbol"],
                "direction": direction,
                "dominance": dominance,
                "total_notional": total_notional,
                "market_count": bucket["market_count"],
                "market_titles": bucket["market_titles"],
                "lead_title": bucket["lead_title"],
                "lead_end_date": bucket["lead_end_date"],
                "hours_to_expiry": (lead_dt - datetime.now(timezone.utc)).total_seconds() / 3600,
            }
        )

    return signals


def scan_polymarket_traders(max_traders: int = LEADERBOARD_LIMIT) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (qualified_profiles, live_picks)."""
    # Prefer crypto-specific leaderboard (global leaderboard is politics-heavy)
    leaderboard = fetch_crypto_leaderboard(limit=max_traders)
    if leaderboard:
        print(f"  [PM] Using crypto leaderboard: {len(leaderboard)} wallets")
    else:
        print("  [WARN] Crypto leaderboard failed, falling back to generic")
        leaderboard = fetch_leaderboard(limit=max_traders)
    if not leaderboard:
        print("  [WARN] Polymarket leaderboard returned no rows")
        return [], []

    qualified_profiles: list[dict[str, Any]] = []
    for idx, row in enumerate(leaderboard, 1):
        profile = _score_wallet(row)
        if profile:
            qualified_profiles.append(profile)
            print(
                f"  [PM] #{idx:02d} {profile['user_name']} -> "
                f"{profile['crypto_decisions']} crypto decisions, "
                f"WR {profile['crypto_win_rate']:.1%}, "
                f"PnL ${profile['crypto_total_pnl']:,.0f}"
            )
        time.sleep(0.10)

    qualified_profiles.sort(
        key=lambda p: (
            p["crypto_win_rate"],
            p["crypto_total_pnl"],
            p["crypto_decisions"],
        ),
        reverse=True,
    )
    qualified_profiles = qualified_profiles[:MAX_QUALIFIED_TRADERS]

    now = datetime.now(timezone.utc)
    picks: list[dict[str, Any]] = []
    for profile in qualified_profiles:
        for symbol_signal in _extract_symbol_signals(profile):
            pick = _build_pick(profile, symbol_signal, now)
            if pick:
                picks.append(pick)
        time.sleep(0.05)

    return qualified_profiles, picks


def save_polymarket_results(profiles: list[dict[str, Any]], picks: list[dict[str, Any]]) -> None:
    profiles_path = DATA_DIR / "polymarket_trader_profiles.json"
    picks_path = DATA_DIR / "polymarket_picks.json"

    with open(profiles_path, "w", encoding="utf-8") as fh:
        json.dump(
            {
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "source": "polymarket_data_api",
                "leaderboard_url": LEADERBOARD_URL,
                "qualified_traders": profiles,
            },
            fh,
            indent=2,
            default=str,
        )

    with open(picks_path, "w", encoding="utf-8") as fh:
        json.dump(picks, fh, indent=2, default=str)

    print(f"  [PM] Saved {len(profiles)} trader profiles -> {profiles_path}")
    print(f"  [PM] Saved {len(picks)} live picks      -> {picks_path}")


def run() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    print("=" * 68)
    print("  Polymarket Wallet Intelligence")
    print("=" * 68)
    profiles, picks = scan_polymarket_traders()
    save_polymarket_results(profiles, picks)
    print(
        f"  [PM] Complete: {len(profiles)} qualified wallets, "
        f"{len(picks)} live crypto picks"
    )
    return profiles, picks


if __name__ == "__main__":
    run()
