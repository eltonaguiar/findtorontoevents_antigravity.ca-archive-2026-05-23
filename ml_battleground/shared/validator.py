"""
Forward validation for ML Battleground.
Checks active picks against live Binance prices.
Records TP/SL/trailing/expiry outcomes.
"""
import json
import os
import time
import requests
from datetime import datetime, timezone, timedelta
from typing import Optional

from . import cost_model


EST = timezone(timedelta(hours=-5))
TRAIL_ACTIVATE_PCT = 0.03   # activate trailing after +3%
TRAIL_STOP_PCT = 0.05       # trail 5% from high-water mark
MAX_HOLD_HOURS = {
    "15m": 48,    # 2 days for scalp
    "1h": 168,    # 7 days for swing
}


def validate_picks(
    active: list[dict],
    system_name: str,
    data_dir: str,
) -> tuple[list[dict], list[dict]]:
    """
    Validate active picks against live prices.
    Returns (still_active, newly_closed).
    """
    if not active:
        return [], []

    # Fetch current prices
    symbols = list(set(p["symbol"] for p in active))
    prices = _fetch_live_prices(symbols)

    still_active = []
    newly_closed = []
    now = datetime.now(timezone.utc)

    for pick in active:
        symbol = pick["symbol"]
        if symbol not in prices:
            still_active.append(pick)
            continue

        price_data = prices[symbol]
        current = price_data["price"]
        day_high = price_data["high"]
        day_low = price_data["low"]

        entry = pick["entry_price"]
        tp = pick["take_profit"]
        sl = pick["stop_loss"]
        signal = pick.get("signal_type", "BUY")
        timeframe = pick.get("timeframe", "1h")
        opened_at = datetime.fromisoformat(pick["timestamp"])

        # Track high-water mark
        if signal == "BUY":
            hwm = max(pick.get("hwm", entry), day_high)
        else:
            hwm = min(pick.get("hwm", entry), day_low)
        pick["hwm"] = hwm

        # Check expiry
        max_hold = MAX_HOLD_HOURS.get(timeframe, 168)
        hours_held = (now - opened_at).total_seconds() / 3600
        if hours_held > max_hold:
            pick["exit_price"] = current
            pick["exit_reason"] = "expiry"
            pick["closed_at"] = now.isoformat()
            pick["closed_at_est"] = now.astimezone(EST).strftime("%Y-%m-%d %I:%M %p EST")
            _record_pnl(pick)
            newly_closed.append(pick)
            continue

        # Check SL (priority over TP — conservative)
        sl_hit = (day_low <= sl) if signal == "BUY" else (day_high >= sl)
        if sl_hit:
            pick["exit_price"] = sl
            pick["exit_reason"] = "stop_loss"
            pick["closed_at"] = now.isoformat()
            pick["closed_at_est"] = now.astimezone(EST).strftime("%Y-%m-%d %I:%M %p EST")
            _record_pnl(pick)
            newly_closed.append(pick)
            continue

        # Check TP
        tp_hit = (day_high >= tp) if signal == "BUY" else (day_low <= tp)
        if tp_hit:
            pick["exit_price"] = tp
            pick["exit_reason"] = "take_profit"
            pick["closed_at"] = now.isoformat()
            pick["closed_at_est"] = now.astimezone(EST).strftime("%Y-%m-%d %I:%M %p EST")
            _record_pnl(pick)
            newly_closed.append(pick)
            continue

        # Check trailing stop
        if signal == "BUY":
            unrealized = (hwm - entry) / entry
            if unrealized > TRAIL_ACTIVATE_PCT:
                trail_level = hwm * (1 - TRAIL_STOP_PCT)
                if day_low <= trail_level:
                    pick["exit_price"] = trail_level
                    pick["exit_reason"] = "trailing_stop"
                    pick["closed_at"] = now.isoformat()
                    pick["closed_at_est"] = now.astimezone(EST).strftime("%Y-%m-%d %I:%M %p EST")
                    _record_pnl(pick)
                    newly_closed.append(pick)
                    continue
        else:
            unrealized = (entry - hwm) / entry
            if unrealized > TRAIL_ACTIVATE_PCT:
                trail_level = hwm * (1 + TRAIL_STOP_PCT)
                if day_high >= trail_level:
                    pick["exit_price"] = trail_level
                    pick["exit_reason"] = "trailing_stop"
                    pick["closed_at"] = now.isoformat()
                    pick["closed_at_est"] = now.astimezone(EST).strftime("%Y-%m-%d %I:%M %p EST")
                    _record_pnl(pick)
                    newly_closed.append(pick)
                    continue

        # Update current price for dashboard
        pick["current_price"] = current
        pick["unrealized_pnl_pct"] = ((current - entry) / entry * 100) if signal == "BUY" else ((entry - current) / entry * 100)
        still_active.append(pick)

    return still_active, newly_closed


def save_picks(active: list[dict], closed: list[dict], data_dir: str):
    """Save active and closed picks to JSON files."""
    os.makedirs(data_dir, exist_ok=True)

    with open(os.path.join(data_dir, "active_picks.json"), "w") as f:
        json.dump(active, f, indent=2, default=str)

    closed_path = os.path.join(data_dir, "closed_picks.json")
    existing_closed = []
    if os.path.exists(closed_path):
        with open(closed_path) as f:
            existing_closed = json.load(f)

    existing_closed.extend(closed)
    with open(closed_path, "w") as f:
        json.dump(existing_closed, f, indent=2, default=str)


def load_active(data_dir: str) -> list[dict]:
    """Load active picks from JSON."""
    path = os.path.join(data_dir, "active_picks.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return []


def load_closed(data_dir: str) -> list[dict]:
    """Load closed picks from JSON."""
    path = os.path.join(data_dir, "closed_picks.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return []


def _record_pnl(pick: dict):
    """Calculate and record PnL on a closed pick."""
    entry = pick["entry_price"]
    exit_price = pick["exit_price"]
    signal = pick.get("signal_type", "BUY")
    pair = pick["symbol"]

    if signal == "BUY":
        gross_pnl = (exit_price - entry) / entry * 100
    else:
        gross_pnl = (entry - exit_price) / entry * 100

    cost = cost_model.round_trip_cost(pair) * 100
    pick["gross_pnl_pct"] = round(gross_pnl, 4)
    pick["net_pnl_pct"] = round(gross_pnl - cost, 4)
    pick["cost_pct"] = round(cost, 4)


def _fetch_live_prices(symbols: list[str]) -> dict:
    """Fetch live prices with OKX fallback (Binance blocked on GitHub Actions)."""
    result = {}

    # Try Binance first (works locally, blocked on CI)
    try:
        resp = requests.get(
            "https://api.binance.com/api/v3/ticker/24hr",
            timeout=10,
        )
        resp.raise_for_status()
        for item in resp.json():
            sym = item["symbol"]
            if sym in symbols:
                result[sym] = {
                    "price": float(item["lastPrice"]),
                    "high": float(item["highPrice"]),
                    "low": float(item["lowPrice"]),
                }
    except Exception as e:
        print(f"  [validator] Binance price fetch failed: {e}")

    # Fallback to OKX for any missing symbols
    missing = [s for s in symbols if s not in result]
    if missing:
        print(f"  [validator] Fetching {len(missing)} symbols from OKX fallback")
        for sym in missing:
            try:
                # OKX uses BTC-USDT format, not BTCUSDT
                okx_sym = sym.replace("USDT", "-USDT")
                resp = requests.get(
                    f"https://www.okx.com/api/v5/market/ticker?instId={okx_sym}",
                    timeout=10,
                )
                resp.raise_for_status()
                data = resp.json().get("data", [])
                if data:
                    t = data[0]
                    result[sym] = {
                        "price": float(t["last"]),
                        "high": float(t["high24h"]),
                        "low": float(t["low24h"]),
                    }
                time.sleep(0.1)  # Rate limit
            except Exception as e:
                print(f"  [validator] OKX fetch failed for {sym}: {e}")

    found = len(result)
    total = len(symbols)
    if found < total:
        print(f"  [validator] WARNING: only got prices for {found}/{total} symbols")
    else:
        print(f"  [validator] Got live prices for {found}/{total} symbols")

    return result


def passes_validation_gate(stats: dict) -> tuple[bool, str]:
    """Check if a system has earned 'proven' status."""
    trades = stats.get("trades", 0)
    wr = stats.get("win_rate", 0)
    sr = stats.get("sharpe", 0)
    dd = stats.get("max_dd", 1)

    if trades < 50:
        return False, f"need 50+ trades (have {trades})"
    if wr < 0.55:
        return False, f"need WR > 55% (have {wr:.1%})"
    if sr < 1.0:
        return False, f"need Sharpe > 1.0 (have {sr:.2f})"
    if dd > 0.15:
        return False, f"need DD < 15% (have {dd:.1%})"

    return True, "PROVEN"
