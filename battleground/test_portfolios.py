#!/usr/bin/env python3
"""
Test Portfolio Simulator — Hourly Strategy Validation
=====================================================
Runs 5 portfolio configurations against LIVE crypto data every hour.
Tracks real entries, exits, PnL, and determines the optimal approach.

Portfolio Configs:
  A: Keltner-only (BTC+ETH+SOL, proven 65-73% WR)
  B: All 10 strategies equal weight
  C: Top WR only (>60% WR strategies)
  D: Conviction-weighted (more capital to higher WR)
  E: Keltner BTC 4h only (single best strategy)

Usage:
  python battleground/test_portfolios.py              # Run one cycle
  python battleground/test_portfolios.py --status      # Show portfolio status
"""

import json
import os
import sys
import time
import numpy as np
import pandas as pd
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import defaultdict

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DATA_DIR = Path(__file__).parent / "data" / "test_portfolios"
DATA_DIR.mkdir(parents=True, exist_ok=True)

STARTING_CAPITAL = 10000.0  # $10K per portfolio
MAX_PICKS_PER_SYMBOL = 1
MAX_TOTAL_PICKS = 10

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]
SYMBOL_MAP_YF = {
    "BTCUSDT": "BTC-USD",
    "ETHUSDT": "ETH-USD",
    "SOLUSDT": "SOL-USD",
    "XRPUSDT": "XRP-USD",
}

# Strategy parameters (from exact code analysis)
STRATEGY_PARAMS = {
    "keltner_btc": {
        "symbol": "BTCUSDT", "ema": 30, "atr_period": 20, "kc_mult": 1.8,
        "tp_atr": 2.3, "sl_atr": 1.3, "comp_window": 80, "timeframe": "4h",
        "type": "keltner", "min_bars": 120,
    },
    "keltner_eth": {
        "symbol": "ETHUSDT", "ema": 30, "atr_period": 20, "kc_mult": 1.9,
        "tp_atr": 2.4, "sl_atr": 1.3, "comp_window": 80, "timeframe": "1h",
        "type": "keltner", "min_bars": 120,
    },
    "keltner_sol": {
        "symbol": "SOLUSDT", "ema": 30, "atr_period": 20, "kc_mult": 2.0,
        "tp_atr": 2.6, "sl_atr": 1.2, "comp_window": 80, "timeframe": "1h",
        "type": "keltner", "min_bars": 120,
    },
    "keltner_xrp": {
        "symbol": "XRPUSDT", "ema": 30, "atr_period": 20, "kc_mult": 1.9,
        "tp_atr": 2.4, "sl_atr": 1.3, "comp_window": 80, "timeframe": "1h",
        "type": "keltner", "min_bars": 120,
    },
    "drawdown_rsi": {
        "symbol": "BTCUSDT", "dd_thresh": -0.06, "rsi_thresh": 35,
        "tp_atr": 2.0, "sl_atr": 1.5, "type": "drawdown_rsi", "min_bars": 60,
    },
    "drawdown_rsi_eth": {
        "symbol": "ETHUSDT", "dd_thresh": -0.08, "rsi_thresh": 33,
        "tp_atr": 2.2, "sl_atr": 1.3, "type": "drawdown_rsi", "min_bars": 60,
    },
    "rsi_confluence_eth": {
        "symbol": "ETHUSDT", "rsi_short_thresh": 33, "rsi_long_thresh": 38,
        "tp_atr": 2.2, "sl_atr": 1.4, "type": "rsi_confluence", "min_bars": 60,
    },
    "rsi_confluence_xrp": {
        "symbol": "XRPUSDT", "rsi_short_thresh": 33, "rsi_long_thresh": 38,
        "tp_atr": 2.3, "sl_atr": 1.4, "type": "rsi_confluence", "min_bars": 60,
    },
    "convexity_recovery": {
        "symbol": "BTCUSDT", "dd_thresh": -0.12, "conv_lookback": 80,
        "tp_atr": 2.4, "sl_atr": 1.35, "type": "convexity", "min_bars": 100,
    },
    "choppiness_regime": {
        "symbol": "BTCUSDT", "chop_trend": 45, "chop_range": 60,
        "chop_lookback": 28, "tp_atr": 2.1, "sl_atr": 1.3,
        "type": "choppiness", "min_bars": 50,
    },
}

# Portfolio configurations
PORTFOLIOS = {
    "A_keltner_only": {
        "desc": "Keltner Compression only (BTC+ETH+SOL+XRP)",
        "strategies": ["keltner_btc", "keltner_eth", "keltner_sol", "keltner_xrp"],
        "weights": {"keltner_btc": 0.35, "keltner_eth": 0.25, "keltner_sol": 0.25, "keltner_xrp": 0.15},
    },
    "B_all_equal": {
        "desc": "All 10 strategies, equal weight",
        "strategies": list(STRATEGY_PARAMS.keys()),
        "weights": {k: 0.10 for k in STRATEGY_PARAMS},
    },
    "C_top_wr": {
        "desc": "Only >60% WR strategies",
        "strategies": ["keltner_btc", "keltner_sol", "rsi_confluence_xrp",
                        "drawdown_rsi_eth", "rsi_confluence_eth", "convexity_recovery"],
        "weights": {
            "keltner_btc": 0.25, "keltner_sol": 0.20, "rsi_confluence_xrp": 0.15,
            "drawdown_rsi_eth": 0.15, "rsi_confluence_eth": 0.15, "convexity_recovery": 0.10,
        },
    },
    "D_conviction": {
        "desc": "Conviction-weighted (higher WR = more capital)",
        "strategies": list(STRATEGY_PARAMS.keys()),
        "weights": {
            "keltner_btc": 0.20, "convexity_recovery": 0.15,
            "keltner_sol": 0.12, "rsi_confluence_xrp": 0.12,
            "drawdown_rsi_eth": 0.10, "rsi_confluence_eth": 0.08,
            "drawdown_rsi": 0.06, "keltner_xrp": 0.06,
            "keltner_eth": 0.06, "choppiness_regime": 0.05,
        },
    },
    "E_single_best": {
        "desc": "Keltner BTC 4h ONLY (single best strategy, 72.9% WR)",
        "strategies": ["keltner_btc"],
        "weights": {"keltner_btc": 1.0},
    },
}


# ---------------------------------------------------------------------------
# Technical Indicators
# ---------------------------------------------------------------------------

def calc_ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def calc_sma(series, period):
    return series.rolling(period).mean()

def calc_atr(high, low, close, period):
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(period, min_periods=1).mean()

def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def calc_hma(series, period=21):
    half = max(1, period // 2)
    sqrt_n = max(1, int(period ** 0.5))
    wma_half = series.ewm(span=half, adjust=False).mean()
    wma_full = series.ewm(span=period, adjust=False).mean()
    raw = 2 * wma_half - wma_full
    return raw.ewm(span=sqrt_n, adjust=False).mean()

def calc_bollinger(series, period=20, std_mult=2.0):
    mid = calc_sma(series, period)
    std = series.rolling(period).std()
    return mid, mid + std_mult * std, mid - std_mult * std


# ---------------------------------------------------------------------------
# Strategy Signal Generators
# ---------------------------------------------------------------------------

def signal_keltner(df, params):
    """Keltner Compression Expansion — exact production logic."""
    if len(df) < params["min_bars"]:
        return None

    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    vol = df["Volume"] if "Volume" in df.columns else None

    ema_val = calc_ema(close, params["ema"])
    atr_val = calc_atr(high, low, close, params["atr_period"])
    kc_upper = ema_val + params["kc_mult"] * atr_val
    kc_lower = ema_val - params["kc_mult"] * atr_val
    bb_mid, bb_upper, bb_lower = calc_bollinger(close, 20, 2.0)

    # Squeeze on previous bar
    bb_up_prev = float(bb_upper.iloc[-2])
    bb_lo_prev = float(bb_lower.iloc[-2])
    kc_up_prev = float(kc_upper.iloc[-2])
    kc_lo_prev = float(kc_lower.iloc[-2])
    squeeze = bb_up_prev < kc_up_prev and bb_lo_prev > kc_lo_prev

    if not squeeze:
        return None

    price = float(close.iloc[-1])
    kc_up = float(kc_upper.iloc[-1])
    kc_lo = float(kc_lower.iloc[-1])
    atr_now = float(atr_val.iloc[-1])

    if not all(np.isfinite([price, kc_up, kc_lo, atr_now])) or atr_now <= 0:
        return None

    # Volume filter
    if vol is not None and len(vol) >= 20:
        v_now = float(vol.iloc[-1])
        v_med = float(vol.rolling(20).median().iloc[-1])
        if np.isfinite(v_now) and np.isfinite(v_med) and v_med > 0:
            if v_now < 1.3 * v_med:
                return None

    # HMA trend
    hma = calc_hma(close, 21)
    hma_rising = float(hma.iloc[-1]) > float(hma.iloc[-2])

    if price > kc_up and hma_rising:
        return {
            "direction": "LONG",
            "entry_price": price,
            "take_profit": price + params["tp_atr"] * atr_now,
            "stop_loss": price - params["sl_atr"] * atr_now,
            "atr": atr_now,
            "confidence": min(0.95, 0.65 + (price - kc_up) / (atr_now + 1e-12) * 0.15),
        }
    elif price < kc_lo and not hma_rising:
        return {
            "direction": "SHORT",
            "entry_price": price,
            "take_profit": price - params["tp_atr"] * atr_now,
            "stop_loss": price + params["sl_atr"] * atr_now,
            "atr": atr_now,
            "confidence": min(0.95, 0.65 + (kc_lo - price) / (atr_now + 1e-12) * 0.15),
        }
    return None


def signal_drawdown_rsi(df, params):
    """Drawdown Recovery RSI — exact production logic."""
    if len(df) < params["min_bars"]:
        return None

    close = df["Close"]
    high_50 = close.rolling(50).max()
    dd = (close / high_50) - 1.0
    rsi_val = calc_rsi(close, 14)
    atr_val = calc_atr(df["High"], df["Low"], close, 14)

    dd_now = float(dd.iloc[-1])
    rsi_now = float(rsi_val.iloc[-1])
    price = float(close.iloc[-1])
    atr_now = float(atr_val.iloc[-1])

    if not all(np.isfinite([dd_now, rsi_now, price, atr_now])):
        return None

    if dd_now < params["dd_thresh"] and rsi_now < params["rsi_thresh"]:
        conf = min(0.92, (params["rsi_thresh"] - rsi_now) / params["rsi_thresh"] * 0.7 + 0.3)
        return {
            "direction": "LONG",
            "entry_price": price,
            "take_profit": price + params["tp_atr"] * atr_now,
            "stop_loss": price - params["sl_atr"] * atr_now,
            "atr": atr_now,
            "confidence": conf,
        }
    return None


def signal_rsi_confluence(df, params):
    """Multi-Period RSI Confluence — exact production logic."""
    if len(df) < params["min_bars"]:
        return None

    close = df["Close"]
    rsi_14 = calc_rsi(close, 14)
    rsi_50 = calc_rsi(close, 50)
    atr_val = calc_atr(df["High"], df["Low"], close, 14)

    rsi14_now = float(rsi_14.iloc[-1])
    rsi50_now = float(rsi_50.iloc[-1])
    price = float(close.iloc[-1])
    atr_now = float(atr_val.iloc[-1])

    if not all(np.isfinite([rsi14_now, rsi50_now, price, atr_now])):
        return None

    if rsi14_now < params["rsi_short_thresh"] and rsi50_now < params["rsi_long_thresh"]:
        conf = min(0.9, 0.6 + (params["rsi_long_thresh"] - rsi50_now) / params["rsi_long_thresh"] * 0.3)
        return {
            "direction": "LONG",
            "entry_price": price,
            "take_profit": price + params["tp_atr"] * atr_now,
            "stop_loss": price - params["sl_atr"] * atr_now,
            "atr": atr_now,
            "confidence": conf,
        }
    return None


def signal_convexity(df, params):
    """Drawdown Convexity Recovery — exact production logic."""
    if len(df) < params["min_bars"]:
        return None

    close = df["Close"]
    peak = close.rolling(params["conv_lookback"]).max()
    dd = (close / peak) - 1.0
    momentum = close.pct_change(6)
    convexity = momentum.diff()
    vol = df["Volume"] if "Volume" in df.columns else None

    dd_now = float(dd.iloc[-1])
    dd_prev = float(dd.iloc[-2])
    conv_now = float(convexity.iloc[-1])
    price = float(close.iloc[-1])
    atr_now = float(calc_atr(df["High"], df["Low"], close, 14).iloc[-1])

    if not all(np.isfinite([dd_now, dd_prev, conv_now, price, atr_now])):
        return None

    vol_ok = True
    if vol is not None and len(vol) >= 20:
        v_now = float(vol.iloc[-1])
        v_avg = float(vol.rolling(20).mean().iloc[-1])
        if np.isfinite(v_now) and np.isfinite(v_avg) and v_avg > 0:
            vol_ok = v_now > 1.05 * v_avg

    if dd_now < params["dd_thresh"] and dd_now > dd_prev and conv_now > 0 and vol_ok:
        edge = min(1.0, (abs(dd_now) - 0.12) / 0.2 + conv_now * 50)
        return {
            "direction": "LONG",
            "entry_price": price,
            "take_profit": price + params["tp_atr"] * atr_now,
            "stop_loss": price - params["sl_atr"] * atr_now,
            "atr": atr_now,
            "confidence": min(0.95, max(0.1, 0.45 + 0.3 * edge)),
        }
    return None


def signal_choppiness(df, params):
    """Choppiness Regime Switch — exact production logic."""
    if len(df) < params["min_bars"]:
        return None

    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    n = params["chop_lookback"]

    tr = pd.concat([high - low, (high - close.shift(1)).abs(), (low - close.shift(1)).abs()], axis=1).max(axis=1)
    tr_sum = tr.rolling(n).sum()
    hh = high.rolling(n).max()
    ll = low.rolling(n).min()

    denom = hh - ll
    denom = denom.replace(0, np.nan)
    chop = 100 * np.log10(tr_sum / denom) / np.log10(n)

    chop_now = float(chop.iloc[-1])
    price = float(close.iloc[-1])
    atr_now = float(calc_atr(high, low, close, 14).iloc[-1])
    hh_now = float(hh.iloc[-1])
    ll_now = float(ll.iloc[-1])

    if not all(np.isfinite([chop_now, price, atr_now, hh_now, ll_now])):
        return None

    # Trending regime
    if chop_now < params["chop_trend"]:
        if price > hh_now:
            return {
                "direction": "LONG",
                "entry_price": price,
                "take_profit": price + params["tp_atr"] * atr_now,
                "stop_loss": price - params["sl_atr"] * atr_now,
                "atr": atr_now,
                "confidence": min(0.95, 0.45 + (45 - chop_now) / 20 * 0.2),
            }
        elif price < ll_now:
            return {
                "direction": "SHORT",
                "entry_price": price,
                "take_profit": price - params["tp_atr"] * atr_now,
                "stop_loss": price + params["sl_atr"] * atr_now,
                "atr": atr_now,
                "confidence": min(0.95, 0.45 + (45 - chop_now) / 20 * 0.2),
            }
    return None


SIGNAL_DISPATCH = {
    "keltner": signal_keltner,
    "drawdown_rsi": signal_drawdown_rsi,
    "rsi_confluence": signal_rsi_confluence,
    "convexity": signal_convexity,
    "choppiness": signal_choppiness,
}


# ---------------------------------------------------------------------------
# Data Fetching
# ---------------------------------------------------------------------------

def fetch_data():
    """Fetch OHLCV data for all symbols using yfinance."""
    import yfinance as yf
    data = {}
    yf_symbols = list(SYMBOL_MAP_YF.values())

    # 1h data for most strategies
    df_1h = yf.download(yf_symbols, period="30d", interval="1h", progress=False, threads=True)
    for sym, yf_sym in SYMBOL_MAP_YF.items():
        try:
            if len(yf_symbols) > 1:
                sub = df_1h.xs(yf_sym, level=1, axis=1) if isinstance(df_1h.columns, pd.MultiIndex) else df_1h
            else:
                sub = df_1h
            if not sub.empty:
                data[f"{sym}_1h"] = sub.dropna()
        except Exception:
            pass

    # 4h data for Keltner BTC (resample from 1h)
    btc_key = "BTCUSDT_1h"
    if btc_key in data and len(data[btc_key]) > 0:
        df_1h_btc = data[btc_key].copy()
        df_4h = df_1h_btc.resample("4h").agg({
            "Open": "first", "High": "max", "Low": "min",
            "Close": "last", "Volume": "sum"
        }).dropna()
        data["BTCUSDT_4h"] = df_4h

    return data


# ---------------------------------------------------------------------------
# Portfolio State Management
# ---------------------------------------------------------------------------

def load_state():
    state_path = DATA_DIR / "portfolio_state.json"
    if state_path.exists():
        with open(state_path) as f:
            return json.load(f)
    return {
        name: {
            "capital": STARTING_CAPITAL,
            "active_picks": [],
            "closed_picks": [],
            "equity_curve": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        for name in PORTFOLIOS
    }


def save_state(state):
    with open(DATA_DIR / "portfolio_state.json", "w") as f:
        json.dump(state, f, indent=2, default=str)


# ---------------------------------------------------------------------------
# Core Loop: Check Exits, Generate Signals, Enter Positions
# ---------------------------------------------------------------------------

def check_exits(portfolio_state, current_prices):
    """Check TP/SL/trailing on all active picks."""
    still_open = []
    newly_closed = []

    for pick in portfolio_state["active_picks"]:
        sym = pick["symbol"]
        price = current_prices.get(sym)
        if price is None:
            still_open.append(pick)
            continue

        direction = pick["direction"]
        tp = pick["take_profit"]
        sl = pick["stop_loss"]
        entry = pick["entry_price"]

        # Update unrealized PnL
        if direction == "LONG":
            pick["unrealized_pnl_pct"] = (price - entry) / entry * 100
        else:
            pick["unrealized_pnl_pct"] = (entry - price) / entry * 100

        # Trailing stop
        if direction == "LONG":
            hwm = max(price, pick.get("hwm", price))
            pick["hwm"] = hwm
            if (hwm - entry) / entry > 0.03:  # +3% profit
                trail_sl = hwm * 0.97
                if trail_sl > sl:
                    pick["stop_loss"] = trail_sl
                    pick["trailing_active"] = True
                    sl = trail_sl
        else:
            lwm = min(price, pick.get("hwm", price))
            pick["hwm"] = lwm
            if (entry - lwm) / entry > 0.03:
                trail_sl = lwm * 1.03
                if trail_sl < sl:
                    pick["stop_loss"] = trail_sl
                    pick["trailing_active"] = True
                    sl = trail_sl

        # Check TP/SL
        hit_tp = (price >= tp) if direction == "LONG" else (price <= tp)
        hit_sl = (price <= sl) if direction == "LONG" else (price >= sl)

        # Time expiry (12 bars = 12h for 1h, 48h for 4h)
        age_hours = (datetime.now(timezone.utc) - datetime.fromisoformat(pick["timestamp"])).total_seconds() / 3600
        max_hours = 48 if pick.get("timeframe") == "4h" else 12
        expired = age_hours >= max_hours

        if hit_tp:
            pick["exit_price"] = tp
            pick["exit_reason"] = "TAKE_PROFIT"
            pick["status"] = "WON"
            pick["pnl_pct"] = pick["unrealized_pnl_pct"]
            pick["closed_at"] = datetime.now(timezone.utc).isoformat()
            newly_closed.append(pick)
        elif hit_sl:
            pick["exit_price"] = sl
            pick["exit_reason"] = "TRAILING_STOP" if pick.get("trailing_active") else "STOP_LOSS"
            pick["status"] = "WON" if pick["unrealized_pnl_pct"] > 0 else "LOST"
            pick["pnl_pct"] = pick["unrealized_pnl_pct"]
            pick["closed_at"] = datetime.now(timezone.utc).isoformat()
            newly_closed.append(pick)
        elif expired:
            pick["exit_price"] = price
            pick["exit_reason"] = "TIME_EXPIRY"
            pick["status"] = "WON" if pick["unrealized_pnl_pct"] > 0 else "LOST"
            pick["pnl_pct"] = pick["unrealized_pnl_pct"]
            pick["closed_at"] = datetime.now(timezone.utc).isoformat()
            newly_closed.append(pick)
        else:
            pick["current_price"] = price
            pick["age_hours"] = round(age_hours, 1)
            still_open.append(pick)

    return still_open, newly_closed


def generate_signals(data, portfolio_config):
    """Generate signals for a portfolio's strategy set."""
    signals = []
    now_utc = datetime.now(timezone.utc)
    in_optimal_window = 5 <= now_utc.hour <= 13

    for strat_name in portfolio_config["strategies"]:
        params = STRATEGY_PARAMS[strat_name]
        sym = params["symbol"]
        tf = params.get("timeframe", "1h")
        data_key = f"{sym}_{tf}"

        df = data.get(data_key)
        if df is None or df.empty:
            continue

        sig_fn = SIGNAL_DISPATCH.get(params["type"])
        if sig_fn is None:
            continue

        signal = sig_fn(df, params)
        if signal is None:
            continue

        # Time-of-day confidence adjustment
        if in_optimal_window:
            signal["confidence"] = min(0.95, signal["confidence"] + 0.05)

        signal["strategy"] = strat_name
        signal["symbol"] = sym
        signal["timeframe"] = tf
        signal["weight"] = portfolio_config["weights"].get(strat_name, 0.10)
        signal["timestamp"] = now_utc.isoformat()
        signal["optimal_window"] = in_optimal_window
        signals.append(signal)

    return signals


def run_cycle():
    """Run one full cycle: fetch data, check exits, generate signals, enter."""
    now = datetime.now(timezone.utc)
    print(f"\n{'='*60}")
    print(f"TEST PORTFOLIO SIMULATOR — {now.strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'='*60}")

    # Fetch data
    print("\n[1/4] Fetching market data...")
    data = fetch_data()
    print(f"  Got data for: {list(data.keys())}")

    # Get current prices
    current_prices = {}
    for sym in SYMBOLS:
        key = f"{sym}_1h"
        if key in data and not data[key].empty:
            current_prices[sym] = float(data[key]["Close"].iloc[-1])
    print(f"  Prices: { {k: f'${v:,.2f}' for k, v in current_prices.items()} }")

    # Load state
    state = load_state()

    # Process each portfolio
    results = {}
    for port_name, port_config in PORTFOLIOS.items():
        port_state = state[port_name]
        print(f"\n[{port_name}] {port_config['desc']}")

        # Check exits
        still_open, newly_closed = check_exits(port_state, current_prices)

        # Update capital from closed trades
        for closed_pick in newly_closed:
            pnl_pct = closed_pick.get("pnl_pct", 0)
            position_size = closed_pick.get("position_size", port_state["capital"] * 0.10)
            pnl_dollars = position_size * pnl_pct / 100
            port_state["capital"] += pnl_dollars
            print(f"  CLOSED: {closed_pick['symbol']} {closed_pick['direction']} "
                  f"PnL={pnl_pct:+.2f}% (${pnl_dollars:+.2f}) "
                  f"via {closed_pick['exit_reason']}")

        port_state["closed_picks"].extend(newly_closed)

        # Generate new signals
        signals = generate_signals(data, port_config)

        # Filter: no duplicate symbols in active picks
        active_symbols = {p["symbol"] for p in still_open}
        new_entries = []
        for sig in signals:
            if sig["symbol"] in active_symbols:
                continue
            if len(still_open) + len(new_entries) >= MAX_TOTAL_PICKS:
                break

            # Calculate position size based on weight and capital
            position_size = port_state["capital"] * sig["weight"]
            sig["position_size"] = position_size
            sig["id"] = f"{sig['strategy']}::{sig['symbol']}::{now.strftime('%Y%m%d_%H%M')}"
            new_entries.append(sig)
            active_symbols.add(sig["symbol"])
            print(f"  ENTER: {sig['symbol']} {sig['direction']} @ ${sig['entry_price']:,.2f} "
                  f"TP=${sig['take_profit']:,.2f} SL=${sig['stop_loss']:,.2f} "
                  f"(${position_size:,.0f}, {sig['strategy']})")

        port_state["active_picks"] = still_open + new_entries

        # Equity curve
        unrealized_pnl = sum(
            p.get("position_size", 0) * p.get("unrealized_pnl_pct", 0) / 100
            for p in port_state["active_picks"]
        )
        equity = port_state["capital"] + unrealized_pnl
        port_state["equity_curve"].append({
            "timestamp": now.isoformat(),
            "equity": round(equity, 2),
            "capital": round(port_state["capital"], 2),
            "active_picks": len(port_state["active_picks"]),
            "total_closed": len(port_state["closed_picks"]),
        })

        # Summary
        total_closed = len(port_state["closed_picks"])
        wins = sum(1 for p in port_state["closed_picks"] if p.get("status") == "WON")
        wr = wins / total_closed * 100 if total_closed > 0 else 0
        total_pnl = sum(p.get("pnl_pct", 0) for p in port_state["closed_picks"])

        results[port_name] = {
            "equity": round(equity, 2),
            "capital": round(port_state["capital"], 2),
            "active": len(port_state["active_picks"]),
            "closed": total_closed,
            "wins": wins,
            "wr": round(wr, 1),
            "total_pnl": round(total_pnl, 2),
            "return_pct": round((equity / STARTING_CAPITAL - 1) * 100, 2),
        }

        print(f"  Status: ${equity:,.2f} equity ({results[port_name]['return_pct']:+.2f}%), "
              f"{len(port_state['active_picks'])} active, "
              f"{total_closed} closed ({wr:.0f}% WR)")

    # Save state
    save_state(state)

    # Leaderboard
    print(f"\n{'='*60}")
    print("PORTFOLIO LEADERBOARD")
    print(f"{'='*60}")
    print(f"{'Portfolio':25s} {'Equity':>10s} {'Return':>8s} {'Active':>7s} {'Closed':>7s} {'WR':>6s}")
    for name, r in sorted(results.items(), key=lambda x: -x[1]["return_pct"]):
        print(f"{name:25s} ${r['equity']:>9,.2f} {r['return_pct']:>+7.2f}% {r['active']:>6d} {r['closed']:>6d} {r['wr']:>5.1f}%")

    # Save leaderboard JSON
    with open(DATA_DIR / "leaderboard.json", "w") as f:
        json.dump({
            "timestamp": now.isoformat(),
            "prices": {k: round(v, 2) for k, v in current_prices.items()},
            "portfolios": results,
        }, f, indent=2)

    print(f"\nState saved to {DATA_DIR}/")
    return results


def show_status():
    """Display current portfolio status without running a cycle."""
    state = load_state()
    print(f"\n{'='*60}")
    print("TEST PORTFOLIO STATUS")
    print(f"{'='*60}")

    for port_name, port_config in PORTFOLIOS.items():
        ps = state[port_name]
        total_closed = len(ps["closed_picks"])
        wins = sum(1 for p in ps["closed_picks"] if p.get("status") == "WON")
        wr = wins / total_closed * 100 if total_closed > 0 else 0
        eq = ps["equity_curve"][-1]["equity"] if ps["equity_curve"] else ps["capital"]

        print(f"\n[{port_name}] {port_config['desc']}")
        print(f"  Capital: ${ps['capital']:,.2f} | Equity: ${eq:,.2f} | Return: {(eq/STARTING_CAPITAL - 1)*100:+.2f}%")
        print(f"  Active: {len(ps['active_picks'])} | Closed: {total_closed} | WR: {wr:.1f}%")

        if ps["active_picks"]:
            print("  Active Picks:")
            for p in ps["active_picks"]:
                print(f"    {p['symbol']:10s} {p['direction']:5s} entry=${p['entry_price']:>10,.2f} "
                      f"PnL={p.get('unrealized_pnl_pct', 0):+.2f}% "
                      f"age={p.get('age_hours', 0):.1f}h "
                      f"strat={p['strategy']}")

        if ps["closed_picks"]:
            recent = ps["closed_picks"][-3:]
            print("  Last 3 Closed:")
            for p in recent:
                print(f"    {p['symbol']:10s} {p['direction']:5s} PnL={p.get('pnl_pct', 0):+.2f}% "
                      f"via {p.get('exit_reason', '?')} "
                      f"strat={p['strategy']}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if "--status" in sys.argv:
        show_status()
    else:
        run_cycle()
