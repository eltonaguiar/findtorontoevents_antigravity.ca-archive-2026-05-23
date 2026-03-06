"""
Mega Hoffman & Top Strategy Permutation Engine
================================================
Tests 1500-2500 parameter combinations across 8 strategy variants:

1. hoffman_irb_param       -- IRB with parameterized wick%, volume mult, TP/SL
2. hoffman_strip_param     -- EMA strip with parameterized fast/mid/slow periods, TP/SL
3. hoffman_round_param     -- Round number with proximity%, RSI threshold, TP/SL
4. hoffman_irb_strip_combo -- IRB + strip alignment (both must agree)
5. rsivol_param            -- RSI threshold + vol mult + EMA periods + TP/SL grid
6. consdown_param          -- Consecutive down candles (2-5) + RSI threshold + TP/SL
7. redcandle_vol_param     -- Red candle count (2-4) + volume + ATR expansion + TP/SL
8. stochrsi_param          -- StochRSI threshold + vol mult + TP/SL

Smart sampling: ~200-300 combos per variant, total ~1500-2500.
Multi-objective scoring: 0.35*Sharpe - 0.25*MaxDD + 0.25*PF + 0.15*WR
"""

import json
import sys
import os
import math
import random
import time
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
from itertools import product

if os.name == 'nt':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SCRIPT_DIR = Path(__file__).parent

# ── Parameter Grids ──────────────────────────────────────────────────────

IRB_WICK_THRESHOLDS = [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]
EMA_FAST_PERIODS = [5, 8, 9, 10, 13]
EMA_MID_PERIODS = [18, 20, 21, 25]
EMA_SLOW_PERIODS = [20, 30, 50]
VOLUME_MULTIPLIERS = [1.0, 1.2, 1.5, 2.0]
RSI_THRESHOLDS = [30, 35, 40, 45]
TP_ATR_MULTS = [0.8, 1.0, 1.5, 2.0, 2.5, 3.0]
SL_ATR_MULTS = [0.3, 0.5, 0.75, 1.0, 1.5]
ROUND_PROXIMITY_PCTS = [0.003, 0.005, 0.010, 0.015]

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "ADAUSDT"]
TIMEFRAMES = [("1d", 500), ("4h", 500)]
MIN_TRADES = 3
MAX_HOLD = 30
SAMPLE_PER_VARIANT = 250
RANDOM_SEED = 42


# ── Data Fetching ────────────────────────────────────────────────────────

def fetch_binance_klines(symbol, interval="1d", limit=500):
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}"
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode())
        except (HTTPError, URLError) as e:
            if attempt < 2:
                time.sleep(1)
            else:
                print(f"  [ERROR] {symbol}/{interval}: {e}")
                return None


def parse_klines(raw):
    """Parse Binance klines to list of dicts."""
    return [{"open": float(k[1]), "high": float(k[2]), "low": float(k[3]),
             "close": float(k[4]), "volume": float(k[5])} for k in raw]


# ── Indicator Helpers (numpy-based, no imports beyond numpy/pandas) ──────

def _ema(arr, period):
    import numpy as np
    n = len(arr)
    if n < period:
        return np.full(n, np.nan)
    k = 2.0 / (period + 1)
    out = np.empty(n)
    out[:period - 1] = np.nan
    out[period - 1] = np.mean(arr[:period])
    for i in range(period, n):
        out[i] = arr[i] * k + out[i - 1] * (1 - k)
    return out


def _sma(arr, period):
    import numpy as np
    n = len(arr)
    out = np.full(n, np.nan)
    cs = np.concatenate([[0], np.cumsum(arr)])
    for i in range(period - 1, n):
        out[i] = (cs[i + 1] - cs[i - period + 1]) / period
    return out


def _atr(high, low, close, period=14):
    import numpy as np
    n = len(close)
    tr = np.empty(n)
    tr[0] = high[0] - low[0]
    for i in range(1, n):
        tr[i] = max(high[i] - low[i],
                     abs(high[i] - close[i - 1]),
                     abs(low[i] - close[i - 1]))
    out = np.full(n, np.nan)
    if n >= period:
        out[period - 1] = np.mean(tr[:period])
        for i in range(period, n):
            out[i] = (out[i - 1] * (period - 1) + tr[i]) / period
    return out


def _rsi(close, period=14):
    import numpy as np
    n = len(close)
    out = np.full(n, np.nan)
    if n < period + 1:
        return out
    delta = np.diff(close)
    gain = np.where(delta > 0, delta, 0.0)
    loss = np.where(delta < 0, -delta, 0.0)
    avg_gain = np.mean(gain[:period])
    avg_loss = np.mean(loss[:period])
    if avg_loss == 0:
        out[period] = 100.0
    else:
        out[period] = 100.0 - 100.0 / (1 + avg_gain / avg_loss)
    for i in range(period, n - 1):
        avg_gain = (avg_gain * (period - 1) + gain[i]) / period
        avg_loss = (avg_loss * (period - 1) + loss[i]) / period
        if avg_loss == 0:
            out[i + 1] = 100.0
        else:
            out[i + 1] = 100.0 - 100.0 / (1 + avg_gain / avg_loss)
    return out


def _stoch_rsi(close, rsi_period=14, stoch_period=14):
    import numpy as np
    rsi = _rsi(close, rsi_period)
    n = len(close)
    out = np.full(n, np.nan)
    for i in range(stoch_period - 1, n):
        window = rsi[max(0, i - stoch_period + 1):i + 1]
        valid = window[~np.isnan(window)]
        if len(valid) < 2:
            continue
        mn, mx = np.min(valid), np.max(valid)
        rng = mx - mn
        if rng > 0 and not np.isnan(rsi[i]):
            out[i] = (rsi[i] - mn) / rng * 100.0
    return out


def _detect_irb(open_a, high, low, close, wick_pct=0.45):
    import numpy as np
    n = len(close)
    candle_range = high - low
    body = np.abs(close - open_a)
    top_body = np.maximum(close, open_a)
    bot_body = np.minimum(close, open_a)
    upper_wick = high - top_body
    lower_wick = bot_body - low

    wick_ratios = np.zeros(n)
    irb_bull = np.zeros(n, dtype=bool)
    irb_bear = np.zeros(n, dtype=bool)

    for i in range(n):
        if candle_range[i] < 1e-10:
            continue
        upper_r = upper_wick[i] / candle_range[i]
        lower_r = lower_wick[i] / candle_range[i]
        wick_ratios[i] = max(upper_r, lower_r)
        body_ratio = body[i] / candle_range[i]
        if body_ratio >= wick_pct:
            continue
        y_thresh = high[i] - wick_pct * candle_range[i]
        if close[i] < y_thresh and open_a[i] < y_thresh:
            irb_bull[i] = True
        x_thresh = low[i] + wick_pct * candle_range[i]
        if close[i] > x_thresh and open_a[i] > x_thresh:
            irb_bear[i] = True

    return irb_bull, irb_bear, wick_ratios


def _vol_sma(volume, period=20):
    return _sma(volume, period)


# ── Backtest Engine ──────────────────────────────────────────────────────

def backtest_trades(trades, prices, max_hold=MAX_HOLD):
    """
    Backtest a list of trades: [(bar_idx, direction, entry, tp, sl), ...]
    Returns stats dict or None if insufficient trades.
    """
    wins = 0
    losses = 0
    pnls = []
    equity = 100.0
    peak_equity = 100.0
    max_dd = 0.0

    for bar_idx, direction, entry, tp, sl in trades:
        if entry <= 0:
            continue
        outcome = None
        exit_price = entry

        for j in range(bar_idx + 1, min(bar_idx + max_hold, len(prices))):
            bar = prices[j]
            if direction == "BUY":
                if bar["high"] >= tp:
                    outcome = "WIN"; exit_price = tp; break
                if bar["low"] <= sl:
                    outcome = "LOSS"; exit_price = sl; break
            else:
                if bar["low"] <= tp:
                    outcome = "WIN"; exit_price = tp; break
                if bar["high"] >= sl:
                    outcome = "LOSS"; exit_price = sl; break

        if outcome is None:
            exit_idx = min(bar_idx + max_hold - 1, len(prices) - 1)
            exit_price = prices[exit_idx]["close"]
            if direction == "BUY":
                outcome = "WIN" if exit_price > entry else "LOSS"
            else:
                outcome = "WIN" if exit_price < entry else "LOSS"

        pnl_pct = ((exit_price - entry) / entry * 100) if direction == "BUY" else ((entry - exit_price) / entry * 100)
        wins += 1 if outcome == "WIN" else 0
        losses += 1 if outcome == "LOSS" else 0
        pnls.append(pnl_pct)
        equity *= (1 + pnl_pct / 100)
        peak_equity = max(peak_equity, equity)
        max_dd = max(max_dd, (peak_equity - equity) / peak_equity * 100)

    total = wins + losses
    if total < MIN_TRADES:
        return None

    win_rate = wins / total * 100
    mean_p = sum(pnls) / len(pnls)
    var_p = sum((p - mean_p) ** 2 for p in pnls) / max(len(pnls) - 1, 1)
    std_p = math.sqrt(var_p) if var_p > 0 else 0.001
    sharpe = (mean_p / std_p) * math.sqrt(max(len(pnls) * 365 / 500, 1))

    gross_win = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0))
    pf = gross_win / gross_loss if gross_loss > 0 else 99.0

    return {
        "trades": total, "wins": wins, "losses": losses,
        "win_rate": round(win_rate, 1), "pnl": round(sum(pnls), 2),
        "avg_pnl": round(mean_p, 3), "sharpe": round(sharpe, 2),
        "max_dd": round(max_dd, 2), "profit_factor": round(pf, 2),
    }


def composite_score(s):
    sh = min(s["sharpe"] / 5.0, 1.0)
    dd = min(s["max_dd"] / 30.0, 1.0)
    pf = min(s["profit_factor"] / 3.0, 1.0)
    wr = s["win_rate"] / 100.0
    return round(0.35 * sh - 0.25 * dd + 0.25 * pf + 0.15 * wr, 4)


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY VARIANT 1: hoffman_irb_param
# ══════════════════════════════════════════════════════════════════════════

def hoffman_irb_param(prices, params):
    """IRB with parameterized wick%, volume mult, TP/SL."""
    import numpy as np
    wick_pct = params["wick_pct"]
    vol_mult = params["vol_mult"]
    tp_mult = params["tp_mult"]
    sl_mult = params["sl_mult"]

    n = len(prices)
    if n < 60:
        return []

    o = np.array([p["open"] for p in prices])
    h = np.array([p["high"] for p in prices])
    lo = np.array([p["low"] for p in prices])
    c = np.array([p["close"] for p in prices])
    v = np.array([p["volume"] for p in prices])

    ema20 = _ema(c, 20)
    atr = _atr(h, lo, c, 14)
    vsma = _vol_sma(v, 20)
    irb_bull, irb_bear, wick_ratios = _detect_irb(o, h, lo, c, wick_pct)

    trades = []
    for i in range(50, n - 1):
        if np.isnan(ema20[i]) or np.isnan(atr[i]) or atr[i] <= 0:
            continue
        if np.isnan(vsma[i]) or vsma[i] <= 0:
            continue
        vol_ratio = v[i] / vsma[i]
        if vol_ratio < vol_mult:
            continue

        if irb_bull[i] and c[i] > ema20[i]:
            entry = c[i]
            tp = entry + tp_mult * atr[i]
            sl = entry - sl_mult * atr[i]
            trades.append((i, "BUY", entry, tp, sl))

        elif irb_bear[i] and c[i] < ema20[i]:
            entry = c[i]
            tp = entry - tp_mult * atr[i]
            sl = entry + sl_mult * atr[i]
            trades.append((i, "SELL", entry, tp, sl))

    return trades


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY VARIANT 2: hoffman_strip_param
# ══════════════════════════════════════════════════════════════════════════

def hoffman_strip_param(prices, params):
    """EMA strip with parameterized fast/mid/slow periods, TP/SL."""
    import numpy as np
    fast = params["ema_fast"]
    mid = params["ema_mid"]
    slow = params["ema_slow"]
    tp_mult = params["tp_mult"]
    sl_mult = params["sl_mult"]

    # mid must be between fast and slow
    if not (fast < mid < slow):
        return []

    n = len(prices)
    if n < slow + 10:
        return []

    c = np.array([p["close"] for p in prices])
    h = np.array([p["high"] for p in prices])
    lo = np.array([p["low"] for p in prices])

    ema_f = _ema(c, fast)
    ema_m = _ema(c, mid)
    ema_s = _ema(c, slow)
    atr = _atr(h, lo, c, 14)

    trades = []
    for i in range(slow + 5, n - 1):
        if any(np.isnan(x) for x in [ema_f[i], ema_m[i], ema_s[i], atr[i]]):
            continue
        if atr[i] <= 0:
            continue

        strip_top = max(ema_m[i], ema_s[i])
        strip_bot = min(ema_m[i], ema_s[i])

        # Bullish strip
        if ema_f[i] > ema_m[i] > ema_s[i]:
            # Pullback to strip zone
            if lo[i] <= strip_top + 0.3 * atr[i] and c[i] > strip_top:
                entry = c[i]
                tp = entry + tp_mult * atr[i]
                sl = entry - sl_mult * atr[i]
                trades.append((i, "BUY", entry, tp, sl))

        # Bearish strip
        elif ema_f[i] < ema_m[i] < ema_s[i]:
            if h[i] >= strip_bot - 0.3 * atr[i] and c[i] < strip_bot:
                entry = c[i]
                tp = entry - tp_mult * atr[i]
                sl = entry + sl_mult * atr[i]
                trades.append((i, "SELL", entry, tp, sl))

    return trades


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY VARIANT 3: hoffman_round_param
# ══════════════════════════════════════════════════════════════════════════

def hoffman_round_param(prices, params):
    """Round number with parameterized proximity%, RSI threshold, TP/SL."""
    import numpy as np
    proximity_pct = params["proximity_pct"]
    rsi_thresh = params["rsi_thresh"]
    tp_mult = params["tp_mult"]
    sl_mult = params["sl_mult"]

    n = len(prices)
    if n < 30:
        return []

    c = np.array([p["close"] for p in prices])
    h = np.array([p["high"] for p in prices])
    lo = np.array([p["low"] for p in prices])

    rsi = _rsi(c, 14)
    atr = _atr(h, lo, c, 14)

    def find_round_levels(price):
        if price <= 0:
            return []
        if price > 10000:
            interval = 1000
        elif price > 1000:
            interval = 100
        elif price > 100:
            interval = 10
        elif price > 10:
            interval = 1
        elif price > 1:
            interval = 0.1
        else:
            interval = 0.01
        base = (price // interval) * interval
        return [base + i * interval for i in range(-3, 4) if base + i * interval > 0]

    trades = []
    for i in range(20, n - 1):
        if np.isnan(rsi[i]) or np.isnan(atr[i]) or atr[i] <= 0:
            continue

        price = c[i]
        levels = find_round_levels(price)

        # BUY near round support + RSI oversold
        support_levels = [l for l in levels if l < price]
        if support_levels and rsi[i] < rsi_thresh:
            nearest = max(support_levels)
            dist = (price - nearest) / price
            if dist < proximity_pct:
                if i >= 2 and c[i] > lo[i - 1]:
                    entry = price
                    tp = entry + tp_mult * atr[i]
                    sl = entry - sl_mult * atr[i]
                    trades.append((i, "BUY", entry, tp, sl))

        # SELL near round resistance + RSI overbought
        resist_levels = [l for l in levels if l > price]
        if resist_levels and rsi[i] > (100 - rsi_thresh):
            nearest = min(resist_levels)
            dist = (nearest - price) / price
            if dist < proximity_pct:
                if i >= 2 and c[i] < h[i - 1]:
                    entry = price
                    tp = entry - tp_mult * atr[i]
                    sl = entry + sl_mult * atr[i]
                    trades.append((i, "SELL", entry, tp, sl))

    return trades


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY VARIANT 4: hoffman_irb_strip_combo
# ══════════════════════════════════════════════════════════════════════════

def hoffman_irb_strip_combo(prices, params):
    """IRB + EMA strip alignment -- both must agree."""
    import numpy as np
    wick_pct = params["wick_pct"]
    ema_fast = params["ema_fast"]
    ema_mid = params["ema_mid"]
    vol_mult = params["vol_mult"]
    tp_mult = params["tp_mult"]
    sl_mult = params["sl_mult"]

    n = len(prices)
    if n < 60:
        return []

    o = np.array([p["open"] for p in prices])
    h = np.array([p["high"] for p in prices])
    lo = np.array([p["low"] for p in prices])
    c = np.array([p["close"] for p in prices])
    v = np.array([p["volume"] for p in prices])

    ema_f = _ema(c, ema_fast)
    ema_m = _ema(c, ema_mid)
    ema20 = _ema(c, 20)
    atr = _atr(h, lo, c, 14)
    vsma = _vol_sma(v, 20)
    irb_bull, irb_bear, wick_ratios = _detect_irb(o, h, lo, c, wick_pct)

    trades = []
    for i in range(50, n - 1):
        if any(np.isnan(x) for x in [ema_f[i], ema_m[i], ema20[i], atr[i]]):
            continue
        if atr[i] <= 0 or np.isnan(vsma[i]) or vsma[i] <= 0:
            continue
        vol_ratio = v[i] / vsma[i]
        if vol_ratio < vol_mult:
            continue

        bull_strip = ema_f[i] > ema_m[i] > ema20[i]
        bear_strip = ema_f[i] < ema_m[i] < ema20[i]

        if irb_bull[i] and bull_strip:
            entry = c[i]
            tp = entry + tp_mult * atr[i]
            sl = entry - sl_mult * atr[i]
            trades.append((i, "BUY", entry, tp, sl))

        elif irb_bear[i] and bear_strip:
            entry = c[i]
            tp = entry - tp_mult * atr[i]
            sl = entry + sl_mult * atr[i]
            trades.append((i, "SELL", entry, tp, sl))

    return trades


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY VARIANT 5: rsivol_param
# ══════════════════════════════════════════════════════════════════════════

def rsivol_param(prices, params):
    """RSI threshold + vol mult + EMA periods + TP/SL grid."""
    import numpy as np
    rsi_thresh = params["rsi_thresh"]
    vol_mult = params["vol_mult"]
    ema_fast = params["ema_fast"]
    ema_slow = params["ema_slow"]
    tp_mult = params["tp_mult"]
    sl_mult = params["sl_mult"]

    if ema_fast >= ema_slow:
        return []

    n = len(prices)
    if n < ema_slow + 10:
        return []

    c = np.array([p["close"] for p in prices])
    h = np.array([p["high"] for p in prices])
    lo = np.array([p["low"] for p in prices])
    v = np.array([p["volume"] for p in prices])

    rsi = _rsi(c, 14)
    atr = _atr(h, lo, c, 14)
    vsma = _vol_sma(v, 20)
    ema_f = _ema(c, ema_fast)
    ema_s = _ema(c, ema_slow)

    trades = []
    for i in range(ema_slow + 5, n - 1):
        if any(np.isnan(x) for x in [rsi[i], atr[i], vsma[i], ema_f[i], ema_s[i]]):
            continue
        if atr[i] <= 0 or vsma[i] <= 0:
            continue

        vol_ratio = v[i] / vsma[i]
        if vol_ratio < vol_mult:
            continue

        # BUY: RSI oversold + volume + uptrend
        if rsi[i] < rsi_thresh and ema_f[i] > ema_s[i]:
            entry = c[i]
            tp = entry + tp_mult * atr[i]
            sl = entry - sl_mult * atr[i]
            trades.append((i, "BUY", entry, tp, sl))

        # SELL: RSI overbought + volume + downtrend
        elif rsi[i] > (100 - rsi_thresh) and ema_f[i] < ema_s[i]:
            entry = c[i]
            tp = entry - tp_mult * atr[i]
            sl = entry + sl_mult * atr[i]
            trades.append((i, "SELL", entry, tp, sl))

    return trades


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY VARIANT 6: consdown_param
# ══════════════════════════════════════════════════════════════════════════

def consdown_param(prices, params):
    """Consecutive down candles (2-5) + RSI threshold + TP/SL."""
    import numpy as np
    cons_count = params["cons_count"]
    rsi_thresh = params["rsi_thresh"]
    tp_mult = params["tp_mult"]
    sl_mult = params["sl_mult"]

    n = len(prices)
    if n < 30:
        return []

    c = np.array([p["close"] for p in prices])
    h = np.array([p["high"] for p in prices])
    lo = np.array([p["low"] for p in prices])
    o = np.array([p["open"] for p in prices])

    rsi = _rsi(c, 14)
    atr = _atr(h, lo, c, 14)
    ema20 = _ema(c, 20)

    trades = []
    for i in range(cons_count + 15, n - 1):
        if np.isnan(rsi[i]) or np.isnan(atr[i]) or atr[i] <= 0:
            continue
        if np.isnan(ema20[i]):
            continue

        # Check consecutive down (red) candles
        all_down = all(c[i - j] < o[i - j] for j in range(cons_count))

        if all_down and rsi[i] < rsi_thresh:
            # BUY: mean reversion after consecutive down + oversold
            entry = c[i]
            tp = entry + tp_mult * atr[i]
            sl = entry - sl_mult * atr[i]
            trades.append((i, "BUY", entry, tp, sl))

        # Mirror: consecutive up + overbought -> SELL
        all_up = all(c[i - j] > o[i - j] for j in range(cons_count))
        if all_up and rsi[i] > (100 - rsi_thresh):
            entry = c[i]
            tp = entry - tp_mult * atr[i]
            sl = entry + sl_mult * atr[i]
            trades.append((i, "SELL", entry, tp, sl))

    return trades


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY VARIANT 7: redcandle_vol_param
# ══════════════════════════════════════════════════════════════════════════

def redcandle_vol_param(prices, params):
    """Red candle count (2-4) + volume spike + ATR expansion + TP/SL."""
    import numpy as np
    red_count = params["red_count"]
    vol_mult = params["vol_mult"]
    tp_mult = params["tp_mult"]
    sl_mult = params["sl_mult"]

    n = len(prices)
    if n < 40:
        return []

    o = np.array([p["open"] for p in prices])
    h = np.array([p["high"] for p in prices])
    lo = np.array([p["low"] for p in prices])
    c = np.array([p["close"] for p in prices])
    v = np.array([p["volume"] for p in prices])

    atr = _atr(h, lo, c, 14)
    atr_slow = _sma(atr, 50)
    vsma = _vol_sma(v, 20)

    trades = []
    for i in range(max(red_count, 55), n - 1):
        if any(np.isnan(x) for x in [atr[i], atr_slow[i], vsma[i]]):
            continue
        if atr[i] <= 0 or vsma[i] <= 0:
            continue

        # Check N consecutive red candles
        all_red = all(c[i - j] < o[i - j] for j in range(red_count))
        if not all_red:
            continue

        # Volume spike
        vol_ratio = v[i] / vsma[i]
        if vol_ratio < vol_mult:
            continue

        # ATR expansion: current ATR > slow ATR (volatility is elevated)
        atr_expanding = atr[i] > atr_slow[i] * 1.1

        if atr_expanding:
            # BUY: capitulation bounce
            entry = c[i]
            tp = entry + tp_mult * atr[i]
            sl = entry - sl_mult * atr[i]
            trades.append((i, "BUY", entry, tp, sl))

    return trades


# ══════════════════════════════════════════════════════════════════════════
# STRATEGY VARIANT 8: stochrsi_param
# ══════════════════════════════════════════════════════════════════════════

def stochrsi_param(prices, params):
    """StochRSI threshold + vol mult + TP/SL."""
    import numpy as np
    stoch_thresh = params["stoch_thresh"]
    vol_mult = params["vol_mult"]
    tp_mult = params["tp_mult"]
    sl_mult = params["sl_mult"]

    n = len(prices)
    if n < 40:
        return []

    c = np.array([p["close"] for p in prices])
    h = np.array([p["high"] for p in prices])
    lo = np.array([p["low"] for p in prices])
    v = np.array([p["volume"] for p in prices])

    srsi = _stoch_rsi(c, 14, 14)
    atr = _atr(h, lo, c, 14)
    vsma = _vol_sma(v, 20)
    ema20 = _ema(c, 20)
    ema50 = _ema(c, 50)

    trades = []
    for i in range(55, n - 1):
        if any(np.isnan(x) for x in [srsi[i], atr[i], vsma[i], ema20[i], ema50[i]]):
            continue
        if atr[i] <= 0 or vsma[i] <= 0:
            continue

        vol_ratio = v[i] / vsma[i]
        if vol_ratio < vol_mult:
            continue

        # BUY: StochRSI oversold + uptrend
        if srsi[i] < stoch_thresh and ema20[i] > ema50[i]:
            entry = c[i]
            tp = entry + tp_mult * atr[i]
            sl = entry - sl_mult * atr[i]
            trades.append((i, "BUY", entry, tp, sl))

        # SELL: StochRSI overbought + downtrend
        elif srsi[i] > (100 - stoch_thresh) and ema20[i] < ema50[i]:
            entry = c[i]
            tp = entry - tp_mult * atr[i]
            sl = entry + sl_mult * atr[i]
            trades.append((i, "SELL", entry, tp, sl))

    return trades


# ══════════════════════════════════════════════════════════════════════════
# Parameter Grid Generation + Smart Sampling
# ══════════════════════════════════════════════════════════════════════════

def generate_variant_grids():
    """Generate parameter grids for each variant, then smart-sample."""
    rng = random.Random(RANDOM_SEED)
    variants = {}

    # 1. hoffman_irb_param
    grid = []
    for wick, vol, tp, sl in product(IRB_WICK_THRESHOLDS, VOLUME_MULTIPLIERS, TP_ATR_MULTS, SL_ATR_MULTS):
        if sl >= tp:
            continue
        grid.append({"wick_pct": wick, "vol_mult": vol, "tp_mult": tp, "sl_mult": sl})
    variants["hoffman_irb_param"] = (hoffman_irb_param, rng.sample(grid, min(SAMPLE_PER_VARIANT, len(grid))))

    # 2. hoffman_strip_param
    grid = []
    for fast, mid, slow, tp, sl in product(EMA_FAST_PERIODS, EMA_MID_PERIODS, EMA_SLOW_PERIODS, TP_ATR_MULTS, SL_ATR_MULTS):
        if not (fast < mid < slow) or sl >= tp:
            continue
        grid.append({"ema_fast": fast, "ema_mid": mid, "ema_slow": slow, "tp_mult": tp, "sl_mult": sl})
    variants["hoffman_strip_param"] = (hoffman_strip_param, rng.sample(grid, min(SAMPLE_PER_VARIANT, len(grid))))

    # 3. hoffman_round_param
    grid = []
    for prox, rsi_t, tp, sl in product(ROUND_PROXIMITY_PCTS, RSI_THRESHOLDS, TP_ATR_MULTS, SL_ATR_MULTS):
        if sl >= tp:
            continue
        grid.append({"proximity_pct": prox, "rsi_thresh": rsi_t, "tp_mult": tp, "sl_mult": sl})
    variants["hoffman_round_param"] = (hoffman_round_param, rng.sample(grid, min(SAMPLE_PER_VARIANT, len(grid))))

    # 4. hoffman_irb_strip_combo
    grid = []
    for wick, fast, mid, vol, tp, sl in product(
        [0.35, 0.40, 0.45, 0.50],  # fewer wick vals for combo
        [5, 8, 10],
        [18, 20, 25],
        [1.0, 1.2, 1.5],
        TP_ATR_MULTS, SL_ATR_MULTS
    ):
        if not (fast < mid < 20 or fast < mid) or sl >= tp:
            continue
        grid.append({"wick_pct": wick, "ema_fast": fast, "ema_mid": mid,
                      "vol_mult": vol, "tp_mult": tp, "sl_mult": sl})
    variants["hoffman_irb_strip_combo"] = (hoffman_irb_strip_combo, rng.sample(grid, min(SAMPLE_PER_VARIANT, len(grid))))

    # 5. rsivol_param
    grid = []
    for rsi_t, vol, fast, slow, tp, sl in product(
        RSI_THRESHOLDS, VOLUME_MULTIPLIERS,
        [9, 10, 20],  # fast EMA
        [21, 50],      # slow EMA
        TP_ATR_MULTS, SL_ATR_MULTS
    ):
        if fast >= slow or sl >= tp:
            continue
        grid.append({"rsi_thresh": rsi_t, "vol_mult": vol, "ema_fast": fast,
                      "ema_slow": slow, "tp_mult": tp, "sl_mult": sl})
    variants["rsivol_param"] = (rsivol_param, rng.sample(grid, min(SAMPLE_PER_VARIANT, len(grid))))

    # 6. consdown_param
    grid = []
    for cons, rsi_t, tp, sl in product([2, 3, 4, 5], RSI_THRESHOLDS, TP_ATR_MULTS, SL_ATR_MULTS):
        if sl >= tp:
            continue
        grid.append({"cons_count": cons, "rsi_thresh": rsi_t, "tp_mult": tp, "sl_mult": sl})
    variants["consdown_param"] = (consdown_param, rng.sample(grid, min(SAMPLE_PER_VARIANT, len(grid))))

    # 7. redcandle_vol_param
    grid = []
    for red, vol, tp, sl in product([2, 3, 4], VOLUME_MULTIPLIERS, TP_ATR_MULTS, SL_ATR_MULTS):
        if sl >= tp:
            continue
        grid.append({"red_count": red, "vol_mult": vol, "tp_mult": tp, "sl_mult": sl})
    variants["redcandle_vol_param"] = (redcandle_vol_param, rng.sample(grid, min(SAMPLE_PER_VARIANT, len(grid))))

    # 8. stochrsi_param
    grid = []
    for stoch_t, vol, tp, sl in product([10, 15, 20, 25, 30], VOLUME_MULTIPLIERS, TP_ATR_MULTS, SL_ATR_MULTS):
        if sl >= tp:
            continue
        grid.append({"stoch_thresh": stoch_t, "vol_mult": vol, "tp_mult": tp, "sl_mult": sl})
    variants["stochrsi_param"] = (stochrsi_param, rng.sample(grid, min(SAMPLE_PER_VARIANT, len(grid))))

    return variants


# ══════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════

def main():
    import numpy as np

    print(f"\n{'='*80}")
    print(f"MEGA HOFFMAN & TOP STRATEGY PERMUTATION ENGINE")
    print(f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'='*80}")

    # Generate grids
    variants = generate_variant_grids()
    total_combos = sum(len(samples) for _, samples in variants.values())
    print(f"\nStrategy Variants: {len(variants)}")
    for name, (fn, samples) in variants.items():
        print(f"  {name}: {len(samples)} sampled combos")
    print(f"TOTAL COMBINATIONS TO TEST: {total_combos}")
    print(f"Symbols: {', '.join(SYMBOLS)}")
    print(f"Timeframes: {', '.join(tf for tf, _ in TIMEFRAMES)}")
    print(f"Min trades: {MIN_TRADES} | Max hold: {MAX_HOLD} bars")

    # Fetch data
    print(f"\n{'='*80}")
    print("FETCHING MARKET DATA...")
    print(f"{'='*80}")
    market_data = {}
    for sym in SYMBOLS:
        for tf, limit in TIMEFRAMES:
            key = f"{sym}_{tf}"
            print(f"  Fetching {key}...", end=" ", flush=True)
            raw = fetch_binance_klines(sym, tf, limit)
            if raw:
                market_data[key] = parse_klines(raw)
                print(f"{len(market_data[key])} bars")
            else:
                print("FAILED")
            time.sleep(0.2)  # Rate limiting

    if not market_data:
        print("No data fetched. Exiting.")
        return

    print(f"\nLoaded {len(market_data)} symbol/timeframe combinations")

    # Run permutations
    print(f"\n{'='*80}")
    print("RUNNING PERMUTATIONS...")
    print(f"{'='*80}")

    all_results = []
    combo_count = 0

    for variant_name, (strategy_fn, param_samples) in variants.items():
        print(f"\n[{variant_name}] Testing {len(param_samples)} combos...", flush=True)
        variant_scored = 0

        for pi, params in enumerate(param_samples):
            if (pi + 1) % 50 == 0:
                print(f"  ...{pi+1}/{len(param_samples)} ({variant_scored} scored)", flush=True)

            # Run across all symbol/timeframe combos
            sym_results = {}
            for data_key, prices in market_data.items():
                try:
                    trades = strategy_fn(prices, params)
                except Exception:
                    continue
                if not trades:
                    continue
                stats = backtest_trades(trades, prices)
                if stats:
                    sym_results[data_key] = stats

            if not sym_results:
                continue

            # Aggregate across symbols/timeframes
            all_sharpes = [s["sharpe"] for s in sym_results.values()]
            all_dds = [s["max_dd"] for s in sym_results.values()]
            all_pfs = [s["profit_factor"] for s in sym_results.values()]
            all_wrs = [s["win_rate"] for s in sym_results.values()]
            all_pnls = [s["pnl"] for s in sym_results.values()]
            all_trades = [s["trades"] for s in sym_results.values()]

            combined = {
                "sharpe": round(sum(all_sharpes) / len(all_sharpes), 2),
                "max_dd": round(max(all_dds), 2),
                "profit_factor": round(sum(all_pfs) / len(all_pfs), 2),
                "win_rate": round(sum(all_wrs) / len(all_wrs), 1),
            }
            score = composite_score(combined)

            # Build param string for display
            param_str = ", ".join(f"{k}={v}" for k, v in params.items())

            all_results.append({
                "variant": variant_name,
                "params": params,
                "param_str": param_str,
                "score": score,
                "combined_sharpe": combined["sharpe"],
                "combined_dd": combined["max_dd"],
                "combined_pf": combined["profit_factor"],
                "combined_wr": combined["win_rate"],
                "combined_pnl": round(sum(all_pnls), 2),
                "combined_trades": sum(all_trades),
                "n_symbols": len(sym_results),
                "per_symbol": sym_results,
            })
            variant_scored += 1
            combo_count += 1

        print(f"  {variant_name}: {variant_scored} scored combos")

    # Sort by score
    all_results.sort(key=lambda x: x["score"], reverse=True)

    # Print results
    print(f"\n{'='*80}")
    print(f"RESULTS: {combo_count} combos scored out of {total_combos} tested")
    print(f"{'='*80}")

    print(f"\nTOP 50 STRATEGY COMBINATIONS:")
    print(f"{'Rk':<4} {'Variant':<26} {'Score':>6} {'Sharpe':>7} {'DD%':>6} {'PF':>5} {'WR%':>6} {'PnL%':>8} {'Trd':>5} {'Sym':>4} | Key Params")
    print("-" * 130)
    for i, r in enumerate(all_results[:50], 1):
        # Shorten param string
        key_params = r["param_str"]
        if len(key_params) > 50:
            key_params = key_params[:50] + "..."
        print(f"{i:<4} {r['variant'][:26]:<26} "
              f"{r['score']:>5.3f} {r['combined_sharpe']:>6.1f} {r['combined_dd']:>5.1f} "
              f"{r['combined_pf']:>4.1f} {r['combined_wr']:>5.1f} {r['combined_pnl']:>+7.1f} "
              f"{r['combined_trades']:>5} {r['n_symbols']:>3} | {key_params}")

    # Summary by variant
    print(f"\n{'='*80}")
    print(f"SUMMARY BY VARIANT:")
    print(f"{'='*80}")
    variant_stats = {}
    for r in all_results:
        v = r["variant"]
        if v not in variant_stats:
            variant_stats[v] = {"count": 0, "best_score": -999, "best_params": "",
                                 "scores": [], "sharpes": [], "wrs": []}
        variant_stats[v]["count"] += 1
        variant_stats[v]["scores"].append(r["score"])
        variant_stats[v]["sharpes"].append(r["combined_sharpe"])
        variant_stats[v]["wrs"].append(r["combined_wr"])
        if r["score"] > variant_stats[v]["best_score"]:
            variant_stats[v]["best_score"] = r["score"]
            variant_stats[v]["best_params"] = r["param_str"]

    print(f"{'Variant':<28} {'Count':>6} {'Best':>6} {'AvgScr':>7} {'AvgSh':>7} {'AvgWR':>6} | Best Params")
    print("-" * 130)
    for v, s in sorted(variant_stats.items(), key=lambda x: x[1]["best_score"], reverse=True):
        avg_score = sum(s["scores"]) / len(s["scores"]) if s["scores"] else 0
        avg_sharpe = sum(s["sharpes"]) / len(s["sharpes"]) if s["sharpes"] else 0
        avg_wr = sum(s["wrs"]) / len(s["wrs"]) if s["wrs"] else 0
        bp = s["best_params"][:60] + "..." if len(s["best_params"]) > 60 else s["best_params"]
        print(f"{v:<28} {s['count']:>6} {s['best_score']:>5.3f} {avg_score:>6.4f} {avg_sharpe:>6.1f} {avg_wr:>5.1f} | {bp}")

    # TP/SL sensitivity analysis
    print(f"\n{'='*80}")
    print(f"TP/SL SENSITIVITY (top 100 combos):")
    print(f"{'='*80}")
    tp_sl_stats = {}
    for r in all_results[:100]:
        tp = r["params"].get("tp_mult", "?")
        sl = r["params"].get("sl_mult", "?")
        key = f"TP={tp}/SL={sl}"
        if key not in tp_sl_stats:
            tp_sl_stats[key] = {"count": 0, "scores": []}
        tp_sl_stats[key]["count"] += 1
        tp_sl_stats[key]["scores"].append(r["score"])

    for key, s in sorted(tp_sl_stats.items(), key=lambda x: sum(x[1]["scores"])/len(x[1]["scores"]) if x[1]["scores"] else 0, reverse=True)[:15]:
        avg = sum(s["scores"]) / len(s["scores"])
        print(f"  {key:<20} appearances: {s['count']:>3} | avg score: {avg:.4f}")

    # Save all results
    output_file = SCRIPT_DIR / "mega_hoffman_perm_results.json"
    save_results = []
    for r in all_results:
        save_r = {k: v for k, v in r.items() if k != "per_symbol"}
        save_r["per_symbol_summary"] = {
            k: {"trades": v["trades"], "win_rate": v["win_rate"], "sharpe": v["sharpe"],
                "pnl": v["pnl"], "max_dd": v["max_dd"]}
            for k, v in r["per_symbol"].items()
        }
        save_results.append(save_r)
    with open(output_file, "w") as f:
        json.dump(save_results, f, indent=2)

    # Save top 30 candidates
    candidates_file = SCRIPT_DIR / "mega_hoffman_top_candidates.json"
    top30 = []
    for r in all_results[:30]:
        top30.append({
            "rank": all_results.index(r) + 1,
            "variant": r["variant"],
            "params": r["params"],
            "score": r["score"],
            "sharpe": r["combined_sharpe"],
            "max_dd": r["combined_dd"],
            "profit_factor": r["combined_pf"],
            "win_rate": r["combined_wr"],
            "total_pnl": r["combined_pnl"],
            "total_trades": r["combined_trades"],
            "n_symbols": r["n_symbols"],
            "per_symbol": {
                k: {"trades": v["trades"], "win_rate": v["win_rate"],
                     "sharpe": v["sharpe"], "pnl": v["pnl"]}
                for k, v in r["per_symbol"].items()
            }
        })
    with open(candidates_file, "w") as f:
        json.dump(top30, f, indent=2)

    print(f"\nAll results ({len(all_results)} combos): {output_file}")
    print(f"Top 30 candidates: {candidates_file}")
    print(f"\nDone. {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")

    return all_results


if __name__ == "__main__":
    main()
