"""
ALPHA_ENGINE -- Bond / Fixed-Income Strategies
================================================
5 strategies targeting the BOND asset class.

Edge Rationale (from 2026-04-11 analysis):
  - BOND: only 8 live picks but PF = 25.90, 50% WR, avg win +1.29% vs avg loss -0.05%.
  - All current BOND picks are SHORT via futures_momentum / multi_asset_copytrader.
  - Massive scarcity — need MORE picks from this profitable area.
  - Risk-reward asymmetry is best in the book: tiny losses, large wins.

Strategy Catalogue:
  1. bond_yield_momentum        — Ride yield trends via TLT / ZN=F momentum.
  2. bond_rate_fear_contrarian  — Buy TLT on extreme equity fear (FGI ≤ 20).
  3. bond_curve_steepener       — SHORT long-end when yield curve steepens fast.
  4. bond_tlt_rsi2_mr           — RSI(2) mean reversion on TLT (academic: 70%+ WR).
  5. bond_duration_breakout     — Breakout above 50d SMA with volume confirmation.

Deployment notes:
  - All strategies output cat="bond" or cat="etf" depending on the instrument.
  - Confidence capped at ≤ 0.78 until strategies accumulate 30+ live trades.
  - TP/SL: bonds move slowly — TP 1.5-2%, SL 0.5-1% to preserve R:R ≥ 2.
  - CL=F EXCLUDED per prior 3.8% WR analysis (TESTING_PROTOCOL §7).

References:
  - Ilmanen (2011) "Expected Returns" — bond momentum, carry, mean-reversion.
  - Baker, Greenwood & Wurgler (2003) — maturity catering / duration mismatch.
  - Koijen, Moskowitz, Pedersen & Vrugt (2018) — carry in bonds.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

try:
    from config import ETF_SYMBOLS, FUTURES_SYMBOLS, CATEGORY_RISK
    from indicators import sma, ema, rsi, atr, adx, bollinger_bands, zscore
except ImportError:
    # Graceful fallback when run as standalone
    ETF_SYMBOLS = {}
    FUTURES_SYMBOLS = {}
    CATEGORY_RISK = {}

    def sma(s, n):       return s.rolling(n).mean()
    def ema(s, n):       return s.ewm(span=n, adjust=False).mean()
    def rsi(s, n=14):
        delta = s.diff()
        gain  = delta.clip(lower=0).rolling(n).mean()
        loss  = (-delta.clip(upper=0)).rolling(n).mean()
        rs    = gain / loss.replace(0, np.nan)
        return 100 - 100 / (1 + rs)
    def atr(h, l, c, n=14):
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        return tr.rolling(n).mean()
    def adx(h, l, c, n=14):
        return pd.Series(np.zeros(len(c)), index=c.index)
    def bollinger_bands(s, n=20, k=2):
        mid = s.rolling(n).mean(); std = s.rolling(n).std()
        return mid + k*std, mid, mid - k*std
    def zscore(s, n=20):
        return (s - s.rolling(n).mean()) / s.rolling(n).std()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# Bond instruments available via yfinance
BOND_SYMBOLS = {
    "TLT":   {"name": "iShares 20+ Year Treasury", "cat": "etf",  "duration": "long"},
    "IEF":   {"name": "iShares 7-10 Year Treasury","cat": "etf",  "duration": "medium"},
    "SHY":   {"name": "iShares 1-3 Year Treasury", "cat": "etf",  "duration": "short"},
    "AGG":   {"name": "iShares Core US Aggregate",  "cat": "etf",  "duration": "blend"},
    "TIP":   {"name": "iShares TIPS Bond ETF",       "cat": "etf",  "duration": "inflation"},
    "ZN=F":  {"name": "10-Year T-Note Futures",     "cat": "futures", "duration": "medium"},
    "ZT=F":  {"name": "2-Year T-Note Futures",      "cat": "futures", "duration": "short"},
}


def _bond_tp_sl(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    direction: str = "BUY",
    tp_pct: float = 0.018,
    sl_pct: float = 0.007,
) -> tuple[float, float, float]:
    """Fixed-percentage TP/SL for bonds.

    Bonds move 0.3-1.5% daily.  Use percentage-based targets, not ATR
    (ATR often too small for bonds, producing micro TP/SL).
    Default: TP=1.8%, SL=0.7% → R:R = 2.57.
    """
    price = float(close.iloc[-1])
    if direction == "BUY":
        tp = price * (1 + tp_pct)
        sl = price * (1 - sl_pct)
    else:
        tp = price * (1 - tp_pct)
        sl = price * (1 + sl_pct)
    return price, tp, sl


# Confidence cap for unvalidated bond strategies (< 30 live trades)
_BOND_VALIDATED: set[str] = set()

def _bond_conf_cap(conf: float, name: str) -> float:
    """Cap confidence at 0.72 until strategy accumulates 30+ live trades."""
    return conf if name in _BOND_VALIDATED else min(conf, 0.72)


# =========================================================================
# STRATEGY 1: Bond Yield Momentum
# =========================================================================
# Reference: Ilmanen (2011) ch.9 — bond momentum 1-12m has positive IC.
# Logic: TLT/IEF above 20d SMA + RSI 45-70 → trend continuation LONG.
#        Below 20d SMA + RSI 30-55 → SHORT (price falls when yields rise).
# Edge: 16 live BOND picks are SHORT via copy-trader → confirm SHORT bias works.
# =========================================================================
def bond_yield_momentum(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Momentum on long-duration bond ETFs (TLT, IEF) — LONG or SHORT."""
    signals: list[dict] = []

    for symbol in ("TLT", "IEF"):
        df = data.get(symbol)
        if df is None or len(df) < 60:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        sma20  = sma(close, 20)
        sma50  = sma(close, 50)
        rsi14  = rsi(close, 14)
        adx14  = adx(high, low, close, 14)

        price     = float(close.iloc[-1])
        sma20_val = float(sma20.iloc[-1])
        sma50_val = float(sma50.iloc[-1])
        rsi_val   = float(rsi14.iloc[-1])
        adx_val   = float(adx14.iloc[-1])

        # Need defined trend (ADX > 18)
        if adx_val < 18:
            continue

        if price > sma20_val and price > sma50_val and 45 < rsi_val < 72:
            direction = "BUY"
            conf = min(0.60 + (adx_val - 18) / 100, 0.72)
        elif price < sma20_val and price < sma50_val and 28 < rsi_val < 55:
            direction = "SELL"
            conf = min(0.60 + (adx_val - 18) / 100, 0.72)
        else:
            continue

        entry, tp, sl = _bond_tp_sl(close, high, low, direction)
        conf = _bond_conf_cap(conf, "bond_yield_momentum")

        signals.append({
            "symbol": symbol,
            "strategy": "bond_yield_momentum",
            "direction": direction,
            "entry_price": round(entry, 4),
            "take_profit": round(tp, 4),
            "stop_loss":   round(sl, 4),
            "confidence":  round(conf, 3),
            "category":    BOND_SYMBOLS[symbol]["cat"],
            "source_system": "bond_yield_momentum",
            "signal_time":   _now_iso(),
            "rr_ratio":   round((tp - entry) / abs(entry - sl), 2) if direction == "BUY" else round((entry - tp) / abs(sl - entry), 2),
            "meta": {"adx": round(adx_val, 1), "rsi": round(rsi_val, 1)},
        })

    return signals


# =========================================================================
# STRATEGY 2: Bond Rate Fear Contrarian
# =========================================================================
# Reference: Baele, Bekaert & Inghelbrecht (2010) — flight-to-quality:
#   when equity fear is extreme (VIX spike / FGI ≤ 20), bonds rally sharply.
# Logic: TLT oversold (RSI < 32) during equity fear → contrarian LONG.
#        Historically captures 1.5-3% moves in a few sessions.
# Note: We use TLT price's own RSI as the fear proxy since FGI is external.
# =========================================================================
def bond_rate_fear_contrarian(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Buy TLT / IEF when oversold — flight-to-quality contrarian trade."""
    signals: list[dict] = []

    for symbol in ("TLT", "AGG", "IEF"):
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        rsi14     = rsi(close, 14)
        rsi_val   = float(rsi14.iloc[-1])
        rsi_prev  = float(rsi14.iloc[-2])
        price     = float(close.iloc[-1])

        bb_upper, bb_mid, bb_lower = bollinger_bands(close, 20, 2.0)
        bb_lo = float(bb_lower.iloc[-1])

        # Oversold AND price near lower Bollinger Band AND RSI turning up
        if rsi_val < 32 and price <= bb_lo * 1.005 and rsi_val > rsi_prev:
            conf = 0.68 if rsi_val < 25 else 0.62
            conf = _bond_conf_cap(conf, "bond_rate_fear_contrarian")

            entry, tp, sl = _bond_tp_sl(close, high, low, "BUY", tp_pct=0.020, sl_pct=0.008)
            signals.append({
                "symbol": symbol,
                "strategy": "bond_rate_fear_contrarian",
                "direction": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss":   round(sl, 4),
                "confidence":  conf,
                "category":    BOND_SYMBOLS[symbol]["cat"],
                "source_system": "bond_rate_fear_contrarian",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((tp - entry) / (entry - sl), 2),
                "meta": {"rsi": round(rsi_val, 1), "bb_lo": round(bb_lo, 4)},
            })

    return signals


# =========================================================================
# STRATEGY 3: Bond Curve Steepener SHORT
# =========================================================================
# Reference: Adrian & Estrella (2008) — yield curve steepening predicts
#   long-end duration risk; TLT tends to fall when 10y-2y spread widens fast.
# Logic: Compare ZN=F (10y) momentum vs ZT=F (2y) momentum.
#        If ZN=F weakens significantly vs ZT=F → SHORT TLT (long-end sell-off).
# Note: All current live BOND picks are SHORT → reinforce what works.
# =========================================================================
def bond_curve_steepener_short(data: dict[str, pd.DataFrame]) -> list[dict]:
    """SHORT long-duration bonds when yield curve steepens (long-end underperforms)."""
    signals: list[dict] = []

    tlt_df = data.get("TLT")
    ief_df = data.get("IEF")

    # Need both long and medium duration for spread comparison
    if tlt_df is None or ief_df is None:
        return signals
    if len(tlt_df) < 30 or len(ief_df) < 30:
        return signals

    tlt_close = tlt_df["Close"]
    ief_close = ief_df["Close"]

    # 20d return for each (momentum comparison)
    tlt_ret20 = float((tlt_close.iloc[-1] / tlt_close.iloc[-21]) - 1) if len(tlt_close) >= 21 else None
    ief_ret20 = float((ief_close.iloc[-1] / ief_close.iloc[-21]) - 1) if len(ief_close) >= 21 else None

    if tlt_ret20 is None or ief_ret20 is None:
        return signals

    spread_diff = tlt_ret20 - ief_ret20  # negative = long-end lagging (steepening)

    # TLT significantly lags IEF (curve is steepening)
    if spread_diff < -0.008:
        tlt_rsi = float(rsi(tlt_close, 14).iloc[-1])
        # Not already oversold
        if tlt_rsi < 60:
            high  = tlt_df["High"]
            low   = tlt_df["Low"]
            conf = 0.63 + min(abs(spread_diff) * 5, 0.09)
            conf = _bond_conf_cap(conf, "bond_curve_steepener_short")

            entry, tp, sl = _bond_tp_sl(tlt_close, high, low, "SELL", tp_pct=0.020, sl_pct=0.008)
            signals.append({
                "symbol": "TLT",
                "strategy": "bond_curve_steepener_short",
                "direction": "SELL",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss":   round(sl, 4),
                "confidence":  round(conf, 3),
                "category":    "etf",
                "source_system": "bond_curve_steepener_short",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((entry - tp) / (sl - entry), 2),
                "meta": {"tlt_ret20": round(tlt_ret20, 4), "ief_ret20": round(ief_ret20, 4), "spread_diff": round(spread_diff, 4)},
            })

    return signals


# =========================================================================
# STRATEGY 4: TLT RSI(2) Mean Reversion
# =========================================================================
# Reference: Connors & Alvarez (2009) "Short Term Trading Strategies That Work".
#   RSI(2) < 10 on ETFs → mean-reversion LONG. Academic backtest: 72% WR on SPY.
#   Bond ETFs have even cleaner mean-reversion due to carry support.
# Logic: TLT / IEF RSI(2) < 8 + price above 200d SMA (uptrend filter) → LONG.
#        RSI(2) > 92 + price below 200d SMA (downtrend) → SHORT.
# =========================================================================
def bond_tlt_rsi2_mr(data: dict[str, pd.DataFrame]) -> list[dict]:
    """RSI(2) mean reversion on bond ETFs — proven academic strategy."""
    signals: list[dict] = []

    for symbol in ("TLT", "IEF", "AGG", "TIP"):
        df = data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        rsi2    = rsi(close, 2)
        sma200  = sma(close, 200)
        rsi_val = float(rsi2.iloc[-1])
        price   = float(close.iloc[-1])
        sma200v = float(sma200.iloc[-1])

        if rsi_val < 8 and price > sma200v:
            direction = "BUY"
            conf = 0.70 if rsi_val < 4 else 0.64
        elif rsi_val > 92 and price < sma200v:
            direction = "SELL"
            conf = 0.70 if rsi_val > 96 else 0.64
        else:
            continue

        conf = _bond_conf_cap(conf, "bond_tlt_rsi2_mr")
        # Tighter TP for RSI(2) — mean reversion typically small
        entry, tp, sl = _bond_tp_sl(close, high, low, direction, tp_pct=0.012, sl_pct=0.006)

        signals.append({
            "symbol": symbol,
            "strategy": "bond_tlt_rsi2_mr",
            "direction": direction,
            "entry_price": round(entry, 4),
            "take_profit": round(tp, 4),
            "stop_loss":   round(sl, 4),
            "confidence":  round(conf, 3),
            "category":    BOND_SYMBOLS.get(symbol, {}).get("cat", "etf"),
            "source_system": "bond_tlt_rsi2_mr",
            "signal_time":   _now_iso(),
            "rr_ratio":   round(abs(tp - entry) / abs(entry - sl), 2),
            "meta": {"rsi2": round(rsi_val, 1), "sma200": round(sma200v, 4)},
        })

    return signals


# =========================================================================
# STRATEGY 5: Bond Duration Breakout
# =========================================================================
# Reference: Moskowitz, Ooi & Pedersen (2012) "Time Series Momentum" —
#   positive autocorrelation in bond returns over 1-12 months.
# Logic: TLT breaks above 50d SMA with above-average volume → momentum LONG.
#        Captures the "trend persistence" documented in TSMOM paper.
# =========================================================================
def bond_duration_breakout(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Breakout above 50d SMA with volume — trend persistence in bond ETFs."""
    signals: list[dict] = []

    for symbol in ("TLT", "IEF"):
        df = data.get(symbol)
        if df is None or len(df) < 60 or "Volume" not in df.columns:
            continue

        close  = df["Close"]
        high   = df["High"]
        low    = df["Low"]
        volume = df["Volume"]

        sma50  = sma(close, 50)
        vol_ma = volume.rolling(20).mean()
        rsi14  = rsi(close, 14)

        price     = float(close.iloc[-1])
        prev_price= float(close.iloc[-2])
        sma50_val = float(sma50.iloc[-1])
        vol_curr  = float(volume.iloc[-1])
        vol_avg   = float(vol_ma.iloc[-1])
        rsi_val   = float(rsi14.iloc[-1])

        # Breakout: crosses above 50d SMA with 1.3x+ volume, RSI not overbought
        breakout_long  = prev_price < sma50_val and price >= sma50_val and vol_curr > vol_avg * 1.3 and rsi_val < 70
        breakdown_short = prev_price > sma50_val and price <= sma50_val and vol_curr > vol_avg * 1.3 and rsi_val > 30

        if breakout_long:
            direction = "BUY"
            conf = 0.65
        elif breakdown_short:
            direction = "SELL"
            conf = 0.65
        else:
            continue

        conf = _bond_conf_cap(conf, "bond_duration_breakout")
        entry, tp, sl = _bond_tp_sl(close, high, low, direction, tp_pct=0.022, sl_pct=0.009)

        signals.append({
            "symbol": symbol,
            "strategy": "bond_duration_breakout",
            "direction": direction,
            "entry_price": round(entry, 4),
            "take_profit": round(tp, 4),
            "stop_loss":   round(sl, 4),
            "confidence":  round(conf, 3),
            "category":    BOND_SYMBOLS.get(symbol, {}).get("cat", "etf"),
            "source_system": "bond_duration_breakout",
            "signal_time":   _now_iso(),
            "rr_ratio":   round(abs(tp - entry) / abs(entry - sl), 2),
            "meta": {"sma50": round(sma50_val, 4), "vol_ratio": round(vol_curr / vol_avg, 2), "rsi": round(rsi_val, 1)},
        })

    return signals


# =========================================================================
# Registry for the scanner to discover these strategies
# =========================================================================
BOND_STRATEGY_REGISTRY: list[dict] = [
    {"fn": bond_yield_momentum,        "name": "bond_yield_momentum",        "category": "bond", "direction_bias": "both"},
    {"fn": bond_rate_fear_contrarian,  "name": "bond_rate_fear_contrarian",  "category": "bond", "direction_bias": "long"},
    {"fn": bond_curve_steepener_short, "name": "bond_curve_steepener_short", "category": "bond", "direction_bias": "short"},
    {"fn": bond_tlt_rsi2_mr,           "name": "bond_tlt_rsi2_mr",           "category": "bond", "direction_bias": "both"},
    {"fn": bond_duration_breakout,     "name": "bond_duration_breakout",     "category": "bond", "direction_bias": "both"},
]

def run_all_bond_strategies(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Run all 5 bond strategies and return combined signals."""
    signals: list[dict] = []
    for entry in BOND_STRATEGY_REGISTRY:
        try:
            signals.extend(entry["fn"](data))
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("bond strategy %s failed: %s", entry["name"], exc)
    return signals
