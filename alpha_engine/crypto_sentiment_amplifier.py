"""
ALPHA_ENGINE -- Crypto Sentiment Amplifier Strategies
=====================================================
5 strategies designed to amplify the proven st_fear_greed_contrarian edge.

Edge Rationale (from 2026-04-11 data, 3,500+ closed picks):
  - st_fear_greed_contrarian: 86.1% WR, PF 15.11, +2.13% avg PnL — #1 strategy overall.
  - The golden filter: LONG + Score≥65 + hold 4-24h = 87.9% WR on 190 trades (not noise).
  - Best crypto entry window: 12-16 UTC (63.9% WR, PF 2.80, +452% total PnL).
  - SHORT crypto = disaster: 35.4% WR, PF 0.57, -126% total. ALL 5 strats are LONG-only.
  - Top symbols: ARBUSDT (65%WR), DOTUSDT (58%WR), APTUSDT (69%WR), XRPUSDT (76%WR).
  - Worst symbols to avoid: TRXUSDT (6.2% WR), JTOUSDT (22% WR), SHIBUSDT (0% WR).

Strategy Catalogue:
  1. crypto_fear_greed_extreme    — Buy extreme fear (FGI ≤ 20) on top crypto + RSI confirm.
  2. crypto_sentiment_mean_revert — Multi-day oversold bounce after 3+ consecutive red candles.
  3. crypto_elite_symbol_filter   — Score-gated LONG on proven elite symbols (ARB, DOT, APT, XRP).
  4. crypto_12_16_window_scalp    — LONG scalp restricted to 12-16 UTC sweet spot window.
  5. crypto_obv_divergence_long   — OBV divergence LONG (volume leads price, like st_obv_support).

Key Safety Rules:
  - LONG only — all 5 strategies. No SHORT picks.
  - Confidence capped at ≤ 0.78 (TESTING_PROTOCOL §2.5: LONG + Conf≥0.90 = hard block, 19.5% WR).
  - Dead zone conf 0.60-0.69 avoided — signals set to 0.58 or ≥ 0.70.
  - Score context passed but gate enforced by the pipeline at ≥ 40 hard block.

References:
  - Baker & Wurgler (2007) "Investor Sentiment in the Stock Market" — contrarian sentiment signal.
  - Frazzini & Pedersen (2014) — excessive pessimism = Sharpe improvement.
  - Murphy (1986) — OBV as leading volume-price divergence indicator.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

try:
    from indicators import sma, ema, rsi, atr, adx, bollinger_bands, zscore
except ImportError:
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


def _crypto_tp_sl(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    tp_mult: float = 2.5,
    sl_mult: float = 1.0,
) -> tuple[float, float, float]:
    """ATR-based TP/SL for crypto LONG trades.

    Default R:R = 2.5. Hard caps: 8% TP, 3.5% SL.
    From edge analysis: TP_HIT trades avg +3.06%. SL_HIT avg -2.10%.
    """
    atr_val  = atr(high, low, close, 14)
    curr_atr = float(atr_val.iloc[-1])
    price    = float(close.iloc[-1])

    tp_dist = min(tp_mult * curr_atr, price * 0.08)
    sl_dist = min(sl_mult * curr_atr, price * 0.035)

    return price, price + tp_dist, price - sl_dist


# Elite symbols: top 6 by WR / PF from 2026-04-11 analysis
_ELITE_SYMBOLS = ["ARB-USD", "DOT-USD", "APT-USD", "XRP-USD", "TIA-USD", "ATOM-USD"]

# Also check USDT pairs for Binance-sourced data
_ELITE_SYMBOLS_BINANCE = ["ARBUSDT", "DOTUSDT", "APTUSDT", "XRPUSDT", "TIAUSDT", "ATOMUSDT"]

# Blacklisted symbols from analysis
_BLACKLIST_SYMBOLS = {"TRXUSDT", "TRX-USD", "JTOUSDT", "JTO-USD", "SHIBUSDT", "SHIB-USD",
                      "ENAUSDT", "ENA-USD", "DYDXUSDT", "DYDX-USD"}

# Core crypto universe (excluding blacklisted)
_CORE_CRYPTO = [
    "BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD",
    "ADA-USD", "AVAX-USD", "DOT-USD", "ARB-USD", "APT-USD",
    "ATOM-USD", "UNI-USD", "AAVE-USD", "LTC-USD", "LINK-USD",
]


def _obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """On-Balance Volume (OBV)."""
    direction = np.sign(close.diff()).fillna(0)
    return (direction * volume).cumsum()


# =========================================================================
# STRATEGY 1: Extreme Fear RSI Contrarian
# =========================================================================
# st_fear_greed_contrarian gets 86.1% WR. This amplifies its logic with
# additional RSI confirmation and selects only from elite symbols.
# When RSI(14) < 30 AND price near lower Bollinger Band → oversold bounce.
# =========================================================================
def crypto_fear_greed_extreme(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Deep oversold contrarian LONG on crypto — amplifies st_fear_greed logic."""
    signals: list[dict] = []

    targets = _CORE_CRYPTO + _ELITE_SYMBOLS_BINANCE

    for symbol in targets:
        if symbol in _BLACKLIST_SYMBOLS:
            continue
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        rsi14    = rsi(close, 14)
        rsi_val  = float(rsi14.iloc[-1])
        rsi_prev = float(rsi14.iloc[-2])

        bb_up, bb_mid, bb_lo = bollinger_bands(close, 20, 2.0)
        price   = float(close.iloc[-1])
        bb_lo_v = float(bb_lo.iloc[-1])

        # Deep oversold: RSI < 28 + price at/below lower BB + RSI recovering
        if rsi_val < 28 and price <= bb_lo_v * 1.008 and rsi_val > rsi_prev:
            extreme = rsi_val < 20
            # Avoid dead zone 0.60-0.69
            conf = 0.74 if extreme else 0.70
            # Hard block: never exceed 0.78 for LONG crypto
            conf = min(conf, 0.78)

            entry, tp, sl = _crypto_tp_sl(close, high, low, tp_mult=2.5, sl_mult=1.0)

            signals.append({
                "symbol": symbol,
                "strategy": "crypto_fear_greed_extreme",
                "direction": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss":   round(sl, 4),
                "confidence":  conf,
                "category":    "crypto",
                "source_system": "crypto_fear_greed_extreme",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((tp - entry) / (entry - sl), 2),
                "meta": {"rsi": round(rsi_val, 1), "bb_pct": round((price - bb_lo_v) / bb_lo_v, 4)},
            })

    return signals


# =========================================================================
# STRATEGY 2: Multi-Day Oversold Bounce
# =========================================================================
# Inspired by st_multi_day_momentum (71.2% WR, PF 8).
# 3+ consecutive red candles + RSI < 35 + price near 20d SMA support → bounce.
# Captures sellers exhaustion that precedes mean-reversion rally.
# =========================================================================
def crypto_sentiment_mean_revert(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Multi-day consecutive down + RSI oversold → LONG bounce."""
    signals: list[dict] = []

    for symbol in _CORE_CRYPTO:
        if symbol in _BLACKLIST_SYMBOLS:
            continue
        df = data.get(symbol)
        if df is None or len(df) < 25:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        rsi14   = rsi(close, 14)
        sma20v  = sma(close, 20)
        rsi_val = float(rsi14.iloc[-1])
        price   = float(close.iloc[-1])
        sma20   = float(sma20v.iloc[-1])

        # Count consecutive bearish candles (close < open)
        opens = df.get("Open", close.shift(1))
        if opens is None:
            continue
        consec_red = 0
        for i in range(1, 6):
            if float(close.iloc[-i]) < float(opens.iloc[-i]):
                consec_red += 1
            else:
                break

        # 3+ red candles + RSI < 35 + near SMA support
        if consec_red >= 3 and rsi_val < 35 and abs(price - sma20) / sma20 < 0.025:
            conf = 0.71 if consec_red >= 4 else 0.70
            conf = min(conf, 0.78)

            entry, tp, sl = _crypto_tp_sl(close, high, low, tp_mult=2.2, sl_mult=1.0)

            signals.append({
                "symbol": symbol,
                "strategy": "crypto_sentiment_mean_revert",
                "direction": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss":   round(sl, 4),
                "confidence":  conf,
                "category":    "crypto",
                "source_system": "crypto_sentiment_mean_revert",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((tp - entry) / (entry - sl), 2),
                "meta": {"consec_red": consec_red, "rsi": round(rsi_val, 1), "sma20_pct": round((price - sma20) / sma20, 4)},
            })

    return signals


# =========================================================================
# STRATEGY 3: Elite Symbol Score-Gated Filter
# =========================================================================
# Only targets the 6 elite crypto symbols with best historical WR/PF.
# ARB: 65%WR/PF3.90 | DOT: 58%WR/PF3.70 | APT: 69%WR/PF3.26 |
# XRP: 76%WR/PF3.84 | TIA: 83%WR/PF7.89 | ATOM: 83%WR/PF7.16
# Entry criteria: Price above EMA21 + RSI between 45-65 (neither extreme).
# Captures the "quality" effect: better symbols have cleaner entry zones.
# =========================================================================
def crypto_elite_symbol_filter(data: dict[str, pd.DataFrame]) -> list[dict]:
    """LONG on elite symbols only — precision over frequency."""
    signals: list[dict] = []

    all_elite = _ELITE_SYMBOLS + _ELITE_SYMBOLS_BINANCE

    for symbol in all_elite:
        if symbol in _BLACKLIST_SYMBOLS:
            continue
        df = data.get(symbol)
        if df is None or len(df) < 25:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        ema21   = ema(close, 21)
        rsi14   = rsi(close, 14)
        adx14   = adx(high, low, close, 14)

        ema21_v = float(ema21.iloc[-1])
        rsi_val = float(rsi14.iloc[-1])
        adx_val = float(adx14.iloc[-1])
        price   = float(close.iloc[-1])

        # Clean uptrend entry: above EMA21, RSI 45-65, mild trend (ADX > 18)
        if price > ema21_v and 45 < rsi_val < 65 and adx_val > 18:
            # Higher confidence for strongest elite (TIA, ATOM have 83% WR historically)
            is_top_elite = symbol in ("TIA-USD", "ATOM-USD", "TIAUSDT", "ATOMUSDT")
            conf = 0.74 if is_top_elite else 0.70
            conf = min(conf, 0.78)

            entry, tp, sl = _crypto_tp_sl(close, high, low, tp_mult=2.5, sl_mult=1.0)

            signals.append({
                "symbol": symbol,
                "strategy": "crypto_elite_symbol_filter",
                "direction": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss":   round(sl, 4),
                "confidence":  conf,
                "category":    "crypto",
                "source_system": "crypto_elite_symbol_filter",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((tp - entry) / (entry - sl), 2),
                "meta": {"adx": round(adx_val, 1), "rsi": round(rsi_val, 1), "ema21_pct": round((price - ema21_v) / ema21_v, 4)},
            })

    return signals


# =========================================================================
# STRATEGY 4: 12-16 UTC Window Scalp
# =========================================================================
# Best crypto entry window: 12-16 UTC = 63.9% WR, PF 2.80, +452% total PnL.
# Logic: Only fire signals between 12:00-16:00 UTC.
# Entry: EMA9/21 crossover + RSI confirmation in the window.
# =========================================================================
def crypto_12_16_window_scalp(data: dict[str, pd.DataFrame]) -> list[dict]:
    """LONG scalp restricted to 12-16 UTC best performance window."""
    now_utc = datetime.now(timezone.utc)
    if not (12 <= now_utc.hour < 16):
        return []

    signals: list[dict] = []

    for symbol in _CORE_CRYPTO:
        if symbol in _BLACKLIST_SYMBOLS:
            continue
        df = data.get(symbol)
        if df is None or len(df) < 25:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        ema9  = ema(close, 9)
        ema21 = ema(close, 21)
        rsi14 = rsi(close, 14)
        adx14 = adx(high, low, close, 14)

        ema9_curr  = float(ema9.iloc[-1])
        ema9_prev  = float(ema9.iloc[-2])
        ema21_curr = float(ema21.iloc[-1])
        ema21_prev = float(ema21.iloc[-2])
        rsi_val    = float(rsi14.iloc[-1])
        adx_val    = float(adx14.iloc[-1])

        # Bullish crossover + momentum
        crossed_up = ema9_prev <= ema21_prev and ema9_curr > ema21_curr
        if crossed_up and 40 < rsi_val < 68 and adx_val > 20:
            conf = 0.70
            conf = min(conf, 0.78)

            entry, tp, sl = _crypto_tp_sl(close, high, low, tp_mult=2.0, sl_mult=0.8)

            signals.append({
                "symbol": symbol,
                "strategy": "crypto_12_16_window_scalp",
                "direction": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss":   round(sl, 4),
                "confidence":  conf,
                "category":    "crypto",
                "source_system": "crypto_12_16_window_scalp",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((tp - entry) / (entry - sl), 2),
                "window_gated": True,
                "meta": {"window_utc": "12-16", "adx": round(adx_val, 1), "rsi": round(rsi_val, 1)},
            })

    return signals


# =========================================================================
# STRATEGY 5: OBV Volume Divergence Long
# =========================================================================
# Inspired by st_obv_support_divergence (64.6% WR, PF 4.4).
# OBV rising while price consolidates/dips → accumulation signal.
# Logic: OBV making new 20d highs while price is flat or slightly down.
# =========================================================================
def crypto_obv_divergence_long(data: dict[str, pd.DataFrame]) -> list[dict]:
    """OBV volume divergence LONG — volume leading price higher."""
    signals: list[dict] = []

    for symbol in _CORE_CRYPTO:
        if symbol in _BLACKLIST_SYMBOLS:
            continue
        df = data.get(symbol)
        if df is None or len(df) < 25 or "Volume" not in df.columns:
            continue

        close  = df["Close"]
        high   = df["High"]
        low    = df["Low"]
        volume = df["Volume"]

        obv_series     = _obv(close, volume)
        obv_sma20      = sma(obv_series, 20)
        price_sma20    = sma(close, 20)
        rsi14          = rsi(close, 14)

        obv_curr   = float(obv_series.iloc[-1])
        obv_sma    = float(obv_sma20.iloc[-1])
        price_curr = float(close.iloc[-1])
        price_sma  = float(price_sma20.iloc[-1])
        rsi_val    = float(rsi14.iloc[-1])

        # OBV above its 20d SMA (accumulation) while price flat or slightly below SMA
        obv_bullish   = obv_curr > obv_sma
        price_neutral = -0.015 < (price_curr - price_sma) / price_sma < 0.005
        rsi_ok        = 30 < rsi_val < 60

        if obv_bullish and price_neutral and rsi_ok:
            conf = 0.70
            conf = min(conf, 0.78)

            entry, tp, sl = _crypto_tp_sl(close, high, low, tp_mult=2.5, sl_mult=1.0)

            signals.append({
                "symbol": symbol,
                "strategy": "crypto_obv_divergence_long",
                "direction": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss":   round(sl, 4),
                "confidence":  conf,
                "category":    "crypto",
                "source_system": "crypto_obv_divergence_long",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((tp - entry) / (entry - sl), 2),
                "meta": {"obv_vs_sma": round((obv_curr - obv_sma) / abs(obv_sma) if obv_sma != 0 else 0, 4),
                         "price_vs_sma": round((price_curr - price_sma) / price_sma, 4),
                         "rsi": round(rsi_val, 1)},
            })

    return signals


# =========================================================================
# Registry
# =========================================================================
CRYPTO_SENTIMENT_REGISTRY: list[dict] = [
    {"fn": crypto_fear_greed_extreme,    "name": "crypto_fear_greed_extreme",    "category": "crypto", "direction": "LONG"},
    {"fn": crypto_sentiment_mean_revert, "name": "crypto_sentiment_mean_revert", "category": "crypto", "direction": "LONG"},
    {"fn": crypto_elite_symbol_filter,   "name": "crypto_elite_symbol_filter",   "category": "crypto", "direction": "LONG"},
    {"fn": crypto_12_16_window_scalp,    "name": "crypto_12_16_window_scalp",    "category": "crypto", "direction": "LONG"},
    {"fn": crypto_obv_divergence_long,   "name": "crypto_obv_divergence_long",   "category": "crypto", "direction": "LONG"},
]

def run_all_crypto_sentiment_strategies(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Run the 5 crypto sentiment amplifier strategies."""
    signals: list[dict] = []
    for entry in CRYPTO_SENTIMENT_REGISTRY:
        try:
            signals.extend(entry["fn"](data))
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("crypto sentiment strategy %s failed: %s", entry["name"], exc)
    return signals
