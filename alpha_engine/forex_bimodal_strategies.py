"""
ALPHA_ENGINE -- Forex Bimodal Strategies
==========================================
5 strategies exploiting the proven forex bimodal performance pattern.

Edge Rationale (from 2026-04-11 deep analysis, 546 forex trades):
  - Forex baseline: 43.6% WR, PF 2.00, +211% total PnL.
  - BIMODAL PATTERN: Only 2 durations work:
      - ≤ 1h:  312 trades, 49.4% WR, PF 2.54, +228% PnL  [SCALP zone]
      - > 7d:   56 trades, 50.0% WR, PF 2.64, +207% PnL  [SWING zone]
  - Dead zone 1h-3d: uniformly negative (13-31% WR, all below PF 1.0).
  - Best strategies: forex_rsi2_mean_reversion (48.2% WR, PF 3.69 on 326 trades),
    Bollinger MR (75% WR, PF 5.24), kimi_signal_tracking (+203% PnL).
  - SHORT marginally outperforms LONG (45.7% vs 42.5% WR) — include both directions.

Strategy Catalogue:
  SCALP GROUP (≤ 1h hold time target):
  1. forex_rsi2_scalp_pure       — RSI(2) MR scalp with tight TP/SL (1h exit discipline).
  2. forex_bollinger_scalp       — Bollinger Band touch scalp with mean-reversion target.
  3. forex_london_open_scalp     — London open 07-09 UTC momentum scalp.
  
  SWING GROUP (> 7d hold time target):
  4. forex_carry_swing           — High-yield vs low-yield pair swing trade (weekly hold).
  5. forex_trend_continuation_swing — Weekly momentum swing following major currency trends.

Notes:
  - Exit timing NOT hard-coded in signals (controlled by the broker/position manager).
  - Entry signals are tagged with 'exit_style': 'scalp' vs 'swing' to guide position mgmt.
  - Confidence capped at 0.72 (unvalidated strategies).
  - AVOID mid-range entries: scalp entries need fresh signal touch, not near-midpoint.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

try:
    from config import FOREX_SYMBOLS, CATEGORY_RISK
    from indicators import sma, ema, rsi, atr, adx, bollinger_bands, zscore
except ImportError:
    FOREX_SYMBOLS = {}
    CATEGORY_RISK = {}

    def sma(s, n):      return s.rolling(n).mean()
    def ema(s, n):      return s.ewm(span=n, adjust=False).mean()
    def rsi(s, n=14):
        d = s.diff(); g = d.clip(lower=0).rolling(n).mean(); l = (-d.clip(upper=0)).rolling(n).mean()
        return 100 - 100 / (1 + g / l.replace(0, np.nan))
    def atr(h, l, c, n=14):
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(n).mean()
    def adx(h, l, c, n=14): return pd.Series(np.zeros(len(c)), index=c.index)
    def bollinger_bands(s, n=20, k=2):
        m = s.rolling(n).mean(); sd = s.rolling(n).std()
        return m + k*sd, m, m - k*sd
    def zscore(s, n=20): return (s - s.rolling(n).mean()) / s.rolling(n).std()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


_FOREX_VALIDATED: set[str] = set()

def _forex_conf_cap(conf: float, name: str) -> float:
    return conf if name in _FOREX_VALIDATED else min(conf, 0.72)


# All 11 configurable forex pairs
_FOREX_PAIRS = [
    "EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "USDCAD=X",
    "NZDUSD=X", "USDCHF=X", "EURJPY=X", "GBPJPY=X", "AUDJPY=X", "EURGBP=X",
]

# Carry pairs: positive carry = base currency has higher interest rate
# ECB 2.50%, Fed 4.25%, BoJ 0.50%, BoC 2.75%, RBA 4.10%, BoE 4.50%
_CARRY_PAIRS = {
    "USDJPY=X": {"carry_diff": +3.75, "long_direction": "BUY",   "short_direction": "SELL"},  # +3.75% carry for USD
    "GBPJPY=X": {"carry_diff": +4.00, "long_direction": "BUY",   "short_direction": "SELL"},  # +4.0% carry GBP vs JPY
    "AUDJPY=X": {"carry_diff": +3.60, "long_direction": "BUY",   "short_direction": "SELL"},  # +3.6% AUD vs JPY
    "USDCHF=X": {"carry_diff": +4.00, "long_direction": "BUY",   "short_direction": "SELL"},  # +4.0% USD vs CHF
    "EURJPY=X": {"carry_diff": +2.00, "long_direction": "BUY",   "short_direction": "SELL"},
}


def _forex_scalp_tp_sl(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    direction: str,
    tp_pct: float = 0.0020,
    sl_pct: float = 0.0012,
) -> tuple[float, float, float]:
    """Fixed-percentage micro TP/SL for forex scalp. Default R:R ≈ 1.67.

    Forex scalps are tight — 20-30 pip TP, 12-15 pip SL on majors.
    """
    price = float(close.iloc[-1])
    if direction == "BUY":
        tp = price * (1 + tp_pct)
        sl = price * (1 - sl_pct)
    else:
        tp = price * (1 - tp_pct)
        sl = price * (1 + sl_pct)
    return price, tp, sl


def _forex_swing_tp_sl(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    direction: str,
    tp_pct: float = 0.012,
    sl_pct: float = 0.006,
) -> tuple[float, float, float]:
    """Larger TP/SL for forex swing (>7d). Default R:R = 2.0.

    Swing trades capture 100-200 pip moves. Need wider margins to survive noise.
    """
    price = float(close.iloc[-1])
    if direction == "BUY":
        tp = price * (1 + tp_pct)
        sl = price * (1 - sl_pct)
    else:
        tp = price * (1 - tp_pct)
        sl = price * (1 + sl_pct)
    return price, tp, sl


# =========================================================================
# STRATEGY 1: RSI(2) Pure Scalp
# =========================================================================
# Reference: Connors & Alvarez (2009) — RSI(2) shows 68%+ WR on daily forex.
# forex_rsi2_mean_reversion already at 326 trades, 48.2% WR, PF 3.69.
# This variant adds: (a) trend filter (above/below 50d SMA), (b) exit_style tag.
# Edge: captures micro mean-reversion within established daily trend.
# =========================================================================
def forex_rsi2_scalp_pure(data: dict[str, pd.DataFrame]) -> list[dict]:
    """RSI(2) mean-reversion scalp on forex pairs — trend-filtered."""
    signals: list[dict] = []

    for symbol in _FOREX_PAIRS:
        df = data.get(symbol)
        if df is None or len(df) < 55:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        rsi2    = rsi(close, 2)
        sma50   = sma(close, 50)
        rsi14   = rsi(close, 14)

        rsi2_val  = float(rsi2.iloc[-1])
        sma50_val = float(sma50.iloc[-1])
        rsi14_val = float(rsi14.iloc[-1])
        price     = float(close.iloc[-1])

        # BUY: extreme RSI(2) oversold in uptrend
        if rsi2_val < 10 and price > sma50_val:
            direction = "BUY"
            conf = 0.68 if rsi2_val < 5 else 0.62
        # SELL: extreme RSI(2) overbought in downtrend
        elif rsi2_val > 90 and price < sma50_val:
            direction = "SELL"
            conf = 0.68 if rsi2_val > 95 else 0.62
        else:
            continue

        conf = _forex_conf_cap(conf, "forex_rsi2_scalp_pure")
        entry, tp, sl = _forex_scalp_tp_sl(close, high, low, direction, tp_pct=0.0022, sl_pct=0.0012)

        signals.append({
            "symbol": symbol,
            "strategy": "forex_rsi2_scalp_pure",
            "direction": direction,
            "entry_price": round(entry, 5),
            "take_profit": round(tp, 5),
            "stop_loss":   round(sl, 5),
            "confidence":  round(conf, 3),
            "category":    "forex",
            "source_system": "forex_rsi2_scalp_pure",
            "signal_time":   _now_iso(),
            "exit_style":  "scalp",
            "rr_ratio":    round(abs(tp - entry) / abs(entry - sl), 2),
            "meta": {"rsi2": round(rsi2_val, 1), "rsi14": round(rsi14_val, 1), "sma50_pct": round((price - sma50_val) / sma50_val, 5)},
        })

    return signals


# =========================================================================
# STRATEGY 2: Bollinger Band Scalp
# =========================================================================
# Reference: Kijima & Yoshida (2006) — BB touch with RSI confirmation → 
#   short-term mean reversion in FX markets, especially majors.
# Bollinger MR already at 75.0% WR, PF 5.24 (12 trades) in our live data.
# This strategy systematizes it across all 11 pairs.
# =========================================================================
def forex_bollinger_scalp(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Bollinger Band touch scalp — extends proven live Bollinger MR strategy."""
    signals: list[dict] = []

    for symbol in _FOREX_PAIRS:
        df = data.get(symbol)
        if df is None or len(df) < 25:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        bb_up, bb_mid, bb_lo = bollinger_bands(close, 20, 2.0)
        rsi14 = rsi(close, 14)

        price   = float(close.iloc[-1])
        bb_up_v = float(bb_up.iloc[-1])
        bb_lo_v = float(bb_lo.iloc[-1])
        bb_mid_v= float(bb_mid.iloc[-1])
        rsi_val = float(rsi14.iloc[-1])

        # Touch lower BB — BUY (oversold touch + RSI recovering)
        if price <= bb_lo_v * 1.0005 and rsi_val < 38 and rsi_val > float(rsi14.iloc[-2]):
            direction = "BUY"
            conf = 0.65
        # Touch upper BB — SELL (overbought touch + RSI turning down)
        elif price >= bb_up_v * 0.9995 and rsi_val > 62 and rsi_val < float(rsi14.iloc[-2]):
            direction = "SELL"
            conf = 0.65
        else:
            continue

        conf = _forex_conf_cap(conf, "forex_bollinger_scalp")
        entry, tp, sl = _forex_scalp_tp_sl(close, high, low, direction,
                                            tp_pct=abs(bb_mid_v - price) / price * 0.8,
                                            sl_pct=0.0015)

        signals.append({
            "symbol": symbol,
            "strategy": "forex_bollinger_scalp",
            "direction": direction,
            "entry_price": round(entry, 5),
            "take_profit": round(tp, 5),
            "stop_loss":   round(sl, 5),
            "confidence":  round(conf, 3),
            "category":    "forex",
            "source_system": "forex_bollinger_scalp",
            "signal_time":   _now_iso(),
            "exit_style":  "scalp",
            "rr_ratio":    round(abs(tp - entry) / abs(entry - sl), 2),
            "meta": {"rsi": round(rsi_val, 1), "bb_lo_pct": round((price - bb_lo_v) / bb_lo_v, 5)},
        })

    return signals


# =========================================================================
# STRATEGY 3: London Open Momentum Scalp
# =========================================================================
# Reference: Osler (2003) — London open (07:00-09:00 UTC) creates largest
#   intraday FX moves as European institutional orders hit the book.
# Momentum scalp: direction biased by overnight Asian range (07:00 UTC breakout).
# Hard-gated to London open window only.
# =========================================================================
def forex_london_open_scalp(data: dict[str, pd.DataFrame]) -> list[dict]:
    """London open breakout scalp — 07:00-09:00 UTC only."""
    now_utc = datetime.now(timezone.utc)
    if not (7 <= now_utc.hour < 9):
        return []

    signals: list[dict] = []
    london_pairs = ["EURUSD=X", "GBPUSD=X", "EURGBP=X", "USDCHF=X", "GBPJPY=X"]

    for symbol in london_pairs:
        df = data.get(symbol)
        if df is None or len(df) < 20:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        atr14     = atr(high, low, close, 14)
        atr_val   = float(atr14.iloc[-1])
        price     = float(close.iloc[-1])
        rsi14_val = float(rsi(close, 14).iloc[-1])

        # Asian range (prior 8h proxy): 10d low-high
        range_high = float(high.rolling(5).max().iloc[-1])
        range_low  = float(low.rolling(5).min().iloc[-1])
        range_size = range_high - range_low

        # Breakout above Asian range → BUY momentum
        if price > range_high and 45 < rsi14_val < 72:
            direction = "BUY"
            conf = 0.62
        # Breakdown below Asian range → SELL
        elif price < range_low and 28 < rsi14_val < 55:
            direction = "SELL"
            conf = 0.62
        else:
            continue

        conf = _forex_conf_cap(conf, "forex_london_open_scalp")
        # TP = 1.5x range size, SL = 0.5x range size
        tp_dist = min(range_size * 1.5, price * 0.010)
        sl_dist = min(range_size * 0.5, price * 0.005)
        if direction == "BUY":
            tp = price + tp_dist
            sl = price - sl_dist
        else:
            tp = price - tp_dist
            sl = price + sl_dist

        signals.append({
            "symbol": symbol,
            "strategy": "forex_london_open_scalp",
            "direction": direction,
            "entry_price": round(price, 5),
            "take_profit": round(tp, 5),
            "stop_loss":   round(sl, 5),
            "confidence":  round(conf, 3),
            "category":    "forex",
            "source_system": "forex_london_open_scalp",
            "signal_time":   _now_iso(),
            "exit_style":  "scalp",
            "window_gated": True,
            "rr_ratio":    round(tp_dist / sl_dist, 2),
            "meta": {"london_hour": now_utc.hour, "range_pips": round(range_size * 10000, 1)},
        })

    return signals


# =========================================================================
# STRATEGY 4: Carry Trade Swing
# =========================================================================
# Reference: Lustig & Verdelhan (2007) — carry trade factor has Sharpe 0.6-1.0.
#   USDJPY, GBPJPY, AUDJPY have 3.75-4.0% annual carry advantage.
# Logic: Enter carry LONG (high-yield vs low-yield) when momentum confirms
#   (price above weekly SMA50) → tail-wind from both carry and momentum.
# > 7d holds to capture carry accrual.
# =========================================================================
def forex_carry_swing(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Carry trade swing — LONG high-carry pairs confirmed by trend (>7d hold)."""
    signals: list[dict] = []

    for symbol, info in _CARRY_PAIRS.items():
        df = data.get(symbol)
        if df is None or len(df) < 55:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        sma50_v  = sma(close, 50)
        rsi14    = rsi(close, 14)
        price    = float(close.iloc[-1])
        sma50    = float(sma50_v.iloc[-1])
        rsi_val  = float(rsi14.iloc[-1])

        # Trend-following entry: only enter carry in trend direction
        if price > sma50 and 40 < rsi_val < 70:
            direction = info["long_direction"]
            conf = 0.65 + min(info["carry_diff"] / 40, 0.07)
        elif price < sma50 and 30 < rsi_val < 60:
            # Counter-carry SHORT: when trend opposes carry, fade the pair
            direction = info["short_direction"]
            conf = 0.58
        else:
            continue

        conf = _forex_conf_cap(conf, "forex_carry_swing")
        entry, tp, sl = _forex_swing_tp_sl(close, high, low, direction, tp_pct=0.014, sl_pct=0.006)

        signals.append({
            "symbol": symbol,
            "strategy": "forex_carry_swing",
            "direction": direction,
            "entry_price": round(entry, 5),
            "take_profit": round(tp, 5),
            "stop_loss":   round(sl, 5),
            "confidence":  round(conf, 3),
            "category":    "forex",
            "source_system": "forex_carry_swing",
            "signal_time":   _now_iso(),
            "exit_style":  "swing",
            "rr_ratio":    round(abs(tp - entry) / abs(entry - sl), 2),
            "meta": {"carry_diff": info["carry_diff"], "sma50_pct": round((price - sma50) / sma50, 5), "rsi": round(rsi_val, 1)},
        })

    return signals


# =========================================================================
# STRATEGY 5: Trend Continuation Swing
# =========================================================================
# Reference: Menkhoff et al. (2012) — currency momentum premium persists
#   over 1-12 month holding periods.
# Logic: Pairs above 50d and 200d SMA with rising 20d/50d SMA gap → LONG swing.
#         Pairs below both + falling gap → SHORT swing.
# > 7d hold to capture the multi-week momentum premium.
# =========================================================================
def forex_trend_continuation_swing(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Multi-week trend continuation swing — currency momentum premium."""
    signals: list[dict] = []

    for symbol in _FOREX_PAIRS:
        df = data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        sma20   = sma(close, 20)
        sma50   = sma(close, 50)
        sma200  = sma(close, 200)
        rsi14   = rsi(close, 14)
        adx14   = adx(high, low, close, 14)

        price    = float(close.iloc[-1])
        sma20_v  = float(sma20.iloc[-1])
        sma50_v  = float(sma50.iloc[-1])
        sma200_v = float(sma200.iloc[-1])
        rsi_val  = float(rsi14.iloc[-1])
        adx_val  = float(adx14.iloc[-1])

        # Strong uptrend: price > SMA20 > SMA50 > SMA200, ADX trending
        strong_uptrend   = price > sma20_v > sma50_v > sma200_v and adx_val > 22 and 45 < rsi_val < 70
        # Strong downtrend: price < SMA20 < SMA50 < SMA200
        strong_downtrend = price < sma20_v < sma50_v < sma200_v and adx_val > 22 and 30 < rsi_val < 55

        if strong_uptrend:
            direction = "BUY"
            conf = 0.65 + min((adx_val - 22) / 50, 0.07)
        elif strong_downtrend:
            direction = "SELL"
            conf = 0.65 + min((adx_val - 22) / 50, 0.07)
        else:
            continue

        conf = _forex_conf_cap(conf, "forex_trend_continuation_swing")
        entry, tp, sl = _forex_swing_tp_sl(close, high, low, direction, tp_pct=0.016, sl_pct=0.007)

        signals.append({
            "symbol": symbol,
            "strategy": "forex_trend_continuation_swing",
            "direction": direction,
            "entry_price": round(entry, 5),
            "take_profit": round(tp, 5),
            "stop_loss":   round(sl, 5),
            "confidence":  round(conf, 3),
            "category":    "forex",
            "source_system": "forex_trend_continuation_swing",
            "signal_time":   _now_iso(),
            "exit_style":  "swing",
            "rr_ratio":    round(abs(tp - entry) / abs(entry - sl), 2),
            "meta": {"adx": round(adx_val, 1), "rsi": round(rsi_val, 1),
                     "aligned": price > sma20_v > sma50_v > sma200_v if direction == "BUY" else price < sma20_v < sma50_v < sma200_v},
        })

    return signals


# =========================================================================
# Registry
# =========================================================================
FOREX_BIMODAL_REGISTRY: list[dict] = [
    {"fn": forex_rsi2_scalp_pure,           "name": "forex_rsi2_scalp_pure",           "category": "forex", "exit_style": "scalp"},
    {"fn": forex_bollinger_scalp,            "name": "forex_bollinger_scalp",            "category": "forex", "exit_style": "scalp"},
    {"fn": forex_london_open_scalp,          "name": "forex_london_open_scalp",          "category": "forex", "exit_style": "scalp"},
    {"fn": forex_carry_swing,                "name": "forex_carry_swing",                "category": "forex", "exit_style": "swing"},
    {"fn": forex_trend_continuation_swing,   "name": "forex_trend_continuation_swing",   "category": "forex", "exit_style": "swing"},
]

def run_all_forex_bimodal_strategies(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Run the 5 forex bimodal strategies (scalp or swing — never mid-term)."""
    signals: list[dict] = []
    for entry in FOREX_BIMODAL_REGISTRY:
        try:
            signals.extend(entry["fn"](data))
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("forex bimodal strategy %s failed: %s", entry["name"], exc)
    return signals
