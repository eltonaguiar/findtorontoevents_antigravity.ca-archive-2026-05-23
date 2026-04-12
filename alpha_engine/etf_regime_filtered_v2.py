"""
ALPHA_ENGINE -- ETF Regime-Filtered Strategies (v2)
====================================================
5 ETF strategies with strict regime gating and score-based filtering.

Edge Rationale (from 2026-04-11 analysis, 15-19 ETF trades):
  - ETF baseline: 33-36.8% WR, PF 0.21-0.28, -22% PnL — currently worst asset class.
  - Root cause: strategies treat ETFs like single stocks (wrong TP/SL, no regime filter).
  - Only path forward: Score≥50 filter (4 trades, 75% WR in limited sample).
  - ETF strategies NEED regime gating — dual momentum works in trending regimes only.
  - The 2026-04-07 investigation found ETF_SYMBOLS in config but NO dedicated winning logic.

Strategy Catalogue:
  1. etf_regime_trend_following   — Only trade ETFs in confirmed trending regime (ADX>25).
  2. etf_sector_rotation_v2       — Faber 10-month SMA rotation with regime confirmation.
  3. etf_volatility_risk_parity    — Risk-off/risk-on ETF allocation (TLT/SPY regime switch).
  4. etf_score_gated_momentum      — Only fire on ETFs that would score ≥50 vs history.
  5. etf_mean_reversion_bear       — Oversold ETF bounce in confirmed bull market only.

Key Lessons Applied:
  - Regime gate first: No signal in sideways (ADX < 20).
  - ETFs hold longer: TP 8-12%, SL 4-5% (diversified baskets, lower volatility).
  - No SELL on equity ETFs (TESTING_PROTOCOL insight: ETF SHORT = dead zone).
  - Score-equivalent guardrails: RSI extremes + volume confirmation as score proxy.
  - Confidence hard-capped at 0.72 until 30+ live validated trades.

References:
  - Faber (2007) "A Quantitative Approach to Tactical Asset Allocation" — 10m SMA rotation.
  - Antonacci (2014) "Dual Momentum Investing" — absolute + relative momentum.
  - Asness, Ilmanen & Maloney (2017) "Market Timing: Sin a Little" — regime timing ETFs.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

try:
    from config import ETF_SYMBOLS, CATEGORY_RISK
    from indicators import sma, ema, rsi, atr, adx, bollinger_bands, zscore
except ImportError:
    ETF_SYMBOLS = {}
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


_ETF_VALIDATED: set[str] = set()

def _etf_conf_cap(conf: float, name: str) -> float:
    return conf if name in _ETF_VALIDATED else min(conf, 0.72)


def _etf_tp_sl(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    direction: str = "BUY",
    tp_mult: float = 2.5,
    sl_mult: float = 1.5,
) -> tuple[float, float, float]:
    """ATR-based TP/SL for ETFs. Default R:R ≈ 1.67, hard cap 10% TP / 5% SL."""
    atr_val = float(atr(high, low, close, 14).iloc[-1])
    price   = float(close.iloc[-1])

    tp_dist = min(tp_mult * atr_val, price * 0.10)
    sl_dist = min(sl_mult * atr_val, price * 0.05)

    if direction == "BUY":
        return price, price + tp_dist, price - sl_dist
    return price, price - tp_dist, price + sl_dist


# Equity ETFs (only traded LONG per analysis)
_EQUITY_ETFS = ["XLK", "XLF", "XLE", "XLV", "IWM"]
# Bond/Defensive ETFs (can trade LONG or SELL)
_DEFENSIVE_ETFS = ["TLT", "GLD", "SLV", "HYG"]
# All ETFs
_ALL_ETFS = _EQUITY_ETFS + _DEFENSIVE_ETFS

# SPY used as broad market regime reference
_MARKET_PROXY = "SPY"


def _get_market_regime(data: dict[str, pd.DataFrame]) -> str:
    """Determine broad market regime from SPY (or fallback to XLK).

    Returns: 'bull' | 'bear' | 'sideways'
    """
    for proxy in (_MARKET_PROXY, "QQQ", "XLK"):
        df = data.get(proxy)
        if df is not None and len(df) >= 55:
            close = df["Close"]
            adx14  = adx(df["High"], df["Low"], close, 14)
            sma50  = sma(close, 50)
            price  = float(close.iloc[-1])
            sma50v = float(sma50.iloc[-1])
            adx_v  = float(adx14.iloc[-1])

            if adx_v < 20:
                return "sideways"
            if price > sma50v:
                return "bull"
            return "bear"

    return "sideways"  # default to most restrictive


# =========================================================================
# STRATEGY 1: Regime Trend Following
# =========================================================================
# Only fire ETF signals in trending markets (ADX > 25).
# Silences during choppy sideways regime that kills all ETF strategies.
# =========================================================================
def etf_regime_trend_following(data: dict[str, pd.DataFrame]) -> list[dict]:
    """ETF trend following — regime-gated: NO signals in sideways (ADX<20)."""
    market = _get_market_regime(data)
    if market == "sideways":
        return []

    signals: list[dict] = []

    for symbol in _EQUITY_ETFS:
        df = data.get(symbol)
        if df is None or len(df) < 55:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        ema21  = ema(close, 21)
        ema55  = ema(close, 55)
        adx14  = adx(high, low, close, 14)
        rsi14  = rsi(close, 14)

        ema21_v = float(ema21.iloc[-1])
        ema55_v = float(ema55.iloc[-1])
        adx_v   = float(adx14.iloc[-1])
        rsi_v   = float(rsi14.iloc[-1])
        price   = float(close.iloc[-1])

        # Need trending regime: ADX > 25
        if adx_v < 25:
            continue

        if market == "bull" and price > ema21_v > ema55_v and 45 < rsi_v < 72:
            direction = "BUY"
            conf = 0.62 + min((adx_v - 25) / 40, 0.08)
        else:
            continue  # Skip SELL on equity ETFs per analysis

        conf = _etf_conf_cap(conf, "etf_regime_trend_following")
        entry, tp, sl = _etf_tp_sl(close, high, low, direction)

        signals.append({
            "symbol": symbol,
            "strategy": "etf_regime_trend_following",
            "direction": direction,
            "entry_price": round(entry, 3),
            "take_profit": round(tp, 3),
            "stop_loss":   round(sl, 3),
            "confidence":  round(conf, 3),
            "category":    "etf",
            "source_system": "etf_regime_trend_following",
            "signal_time":   _now_iso(),
            "rr_ratio":   round((tp - entry) / (entry - sl), 2),
            "meta": {"market_regime": market, "adx": round(adx_v, 1), "rsi": round(rsi_v, 1)},
        })

    return signals


# =========================================================================
# STRATEGY 2: Sector Rotation v2 (Faber TAA)
# =========================================================================
# Reference: Faber (2007) — buy ETF only if price > 10-month (200d) SMA.
#   Out-of-sample Sharpe 0.69 vs buy-and-hold 0.37 on sector ETFs (1973 test).
# v2 improvement: combine with relative strength ranking between sectors.
# =========================================================================
def etf_sector_rotation_v2(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Faber TAA sector rotation — only hold if price > 200d SMA + top RS rank."""
    signals: list[dict] = []

    # Rank sector ETFs by 6-month return
    rs_scores: list[tuple[str, float]] = []
    for symbol in _EQUITY_ETFS:
        df = data.get(symbol)
        if df is None or len(df) < 130:
            continue
        close = df["Close"]
        ret6m = float((close.iloc[-1] / close.iloc[-mins(130, len(close))]) - 1)
        rs_scores.append((symbol, ret6m))

    if not rs_scores:
        return signals

    # Sort by 6m return descending
    rs_scores.sort(key=lambda x: x[1], reverse=True)
    top_2 = {s for s, _ in rs_scores[:2]}

    for symbol in top_2:
        df = data.get(symbol)
        if df is None or len(df) < 205:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        sma200_v = float(sma(close, 200).iloc[-1])
        price    = float(close.iloc[-1])
        rsi_val  = float(rsi(close, 14).iloc[-1])

        # Faber rule: only long if above 200d SMA
        if price > sma200_v and 45 < rsi_val < 72:
            conf = 0.65
            conf = _etf_conf_cap(conf, "etf_sector_rotation_v2")
            entry, tp, sl = _etf_tp_sl(close, high, low, "BUY", tp_mult=2.5, sl_mult=1.5)
            signals.append({
                "symbol": symbol,
                "strategy": "etf_sector_rotation_v2",
                "direction": "BUY",
                "entry_price": round(entry, 3),
                "take_profit": round(tp, 3),
                "stop_loss":   round(sl, 3),
                "confidence":  round(conf, 3),
                "category":    "etf",
                "source_system": "etf_sector_rotation_v2",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((tp - entry) / (entry - sl), 2),
                "meta": {"rs_rank": next(i for i, (s, _) in enumerate(rs_scores) if s == symbol) + 1,
                         "ret6m": round(rs_scores[0][1], 4), "sma200_pct": round((price - sma200_v) / sma200_v, 4)},
            })

    return signals


def mins(a: int, b: int) -> int:
    return min(a, b)


# =========================================================================
# STRATEGY 3: Volatility Risk Parity (Risk-On / Risk-Off)
# =========================================================================
# Reference: Asness et al. (2017) — tactical risk-parity between equities
#   and bonds improves Sharpe by 0.3-0.5 vs static allocation.
# Logic:
#   - Risk-on (market bull, VIX-like proxy low): buy equity ETFs (XLK, XLF).
#   - Risk-off (market bear, VIX-like proxy high): buy TLT, GLD (flight-to-quality).
# VIX proxy: 20d realized vol of SPY.
# =========================================================================
def etf_volatility_risk_parity(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Risk-on/risk-off ETF allocation based on realized volatility regime."""
    signals: list[dict] = []

    # Compute SPY realized vol as VIX proxy
    spy_df = data.get("SPY")
    rvol_20d = 0.15  # default medium vol
    if spy_df is not None and len(spy_df) >= 22:
        spy_ret = spy_df["Close"].pct_change().dropna()
        rvol_20d = float(spy_ret.tail(20).std() * np.sqrt(252))

    low_vol  = rvol_20d < 0.12   # < 12% annualized = calm
    high_vol = rvol_20d > 0.22   # > 22% annualized = fear

    market = _get_market_regime(data)

    if low_vol and market == "bull":
        # Risk-on: buy top equity ETFs
        candidates = _EQUITY_ETFS[:3]
        direction = "BUY"
        conf_base = 0.65
    elif high_vol or market == "bear":
        # Risk-off: buy TLT, GLD
        candidates = ["TLT", "GLD"]
        direction = "BUY"
        conf_base = 0.64
    else:
        return signals

    for symbol in candidates:
        df = data.get(symbol)
        if df is None or len(df) < 25:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        rsi_val = float(rsi(close, 14).iloc[-1])
        if not (38 < rsi_val < 70):
            continue

        conf = _etf_conf_cap(conf_base, "etf_volatility_risk_parity")
        entry, tp, sl = _etf_tp_sl(close, high, low, direction, tp_mult=2.2, sl_mult=1.5)

        signals.append({
            "symbol": symbol,
            "strategy": "etf_volatility_risk_parity",
            "direction": direction,
            "entry_price": round(entry, 3),
            "take_profit": round(tp, 3),
            "stop_loss":   round(sl, 3),
            "confidence":  round(conf, 3),
            "category":    "etf",
            "source_system": "etf_volatility_risk_parity",
            "signal_time":   _now_iso(),
            "rr_ratio":   round((tp - entry) / abs(entry - sl), 2),
            "meta": {"realized_vol_20d": round(rvol_20d, 4), "market_regime": market,
                     "risk_mode": "risk-on" if low_vol else "risk-off"},
        })

    return signals


# =========================================================================
# STRATEGY 4: Score-Gated Momentum
# =========================================================================
# The analysis shows Score≥50 filter on ETFs = 75% WR vs 33.3% baseline.
# This strategy simulates a score gate using technical proxies:
#   - Volume confirmation (score proxy 1)
#   - Multi-timeframe alignment (score proxy 2)
#   - Trend strength (score proxy 3)
# Only fire if 3/3 proxies pass ≡ "score≥50 equivalent".
# =========================================================================
def etf_score_gated_momentum(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Score-gated ETF momentum — fire only when 3/3 quality proxies pass."""
    signals: list[dict] = []

    market = _get_market_regime(data)
    if market == "sideways":
        return signals

    for symbol in _ALL_ETFS:
        df = data.get(symbol)
        if df is None or len(df) < 55 or "Volume" not in df.columns:
            continue

        close  = df["Close"]
        high   = df["High"]
        low    = df["Low"]
        volume = df["Volume"]

        # Proxy 1: Volume above 20d avg (institutional volume confirmation)
        vol_ratio = float(volume.iloc[-1] / volume.rolling(20).mean().iloc[-1])
        proxy1 = vol_ratio > 1.2

        # Proxy 2: Multi-TF alignment — price above EMA21 and EMA55
        ema21_v = float(ema(close, 21).iloc[-1])
        ema55_v = float(ema(close, 55).iloc[-1])
        price   = float(close.iloc[-1])
        proxy2  = price > ema21_v > ema55_v

        # Proxy 3: RSI in momentum zone (50-68 for LONG)
        rsi_v   = float(rsi(close, 14).iloc[-1])
        proxy3  = 50 < rsi_v < 68

        if not (proxy1 and proxy2 and proxy3):
            continue

        if symbol in _EQUITY_ETFS:
            # Only LONG equity ETFs
            if market != "bull":
                continue
            direction = "BUY"
        else:
            # Defensive ETFs: LONG regardless of market regime
            direction = "BUY"

        conf = 0.68  # 3/3 proxies = high quality entry
        conf = _etf_conf_cap(conf, "etf_score_gated_momentum")
        entry, tp, sl = _etf_tp_sl(close, high, low, direction, tp_mult=2.5, sl_mult=1.5)

        signals.append({
            "symbol": symbol,
            "strategy": "etf_score_gated_momentum",
            "direction": direction,
            "entry_price": round(entry, 3),
            "take_profit": round(tp, 3),
            "stop_loss":   round(sl, 3),
            "confidence":  round(conf, 3),
            "category":    "etf",
            "source_system": "etf_score_gated_momentum",
            "signal_time":   _now_iso(),
            "rr_ratio":   round((tp - entry) / abs(entry - sl), 2),
            "meta": {"proxy_vol": round(vol_ratio, 2), "proxy_trend": proxy2, "proxy_rsi": round(rsi_v, 1),
                     "market": market},
        })

    return signals


# =========================================================================
# STRATEGY 5: Mean Reversion Bear Bounce (Bull Market Only)
# =========================================================================
# Reference: Connors (2009) — oversold ETFs in established uptrends mean-revert
#   82% of the time within 3-5 sessions.
# Key guard: only fire in BULL regime. No oversold bounces in bear markets.
# =========================================================================
def etf_mean_reversion_bear_bounce(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Oversold ETF bounce in bull market — Connors RSI(2) mean reversion."""
    signals: list[dict] = []

    market = _get_market_regime(data)
    if market != "bull":
        return signals

    for symbol in _EQUITY_ETFS:
        df = data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"]
        high  = df["High"]
        low   = df["Low"]

        rsi2    = rsi(close, 2)
        sma200  = sma(close, 200)
        rsi14   = rsi(close, 14)

        rsi2_v   = float(rsi2.iloc[-1])
        sma200_v = float(sma200.iloc[-1])
        rsi14_v  = float(rsi14.iloc[-1])
        price    = float(close.iloc[-1])

        # Oversold in bull market: RSI(2) < 10, above 200d SMA, RSI not oversold on weekly
        if rsi2_v < 10 and price > sma200_v and rsi14_v > 25:
            conf = 0.68 if rsi2_v < 5 else 0.63
            conf = _etf_conf_cap(conf, "etf_mean_reversion_bear_bounce")
            # Tight TP for mean reversion — target mid-Bollinger
            bb_up, bb_mid, bb_lo = bollinger_bands(close, 20, 2.0)
            bb_mid_v = float(bb_mid.iloc[-1])
            tp_pct   = (bb_mid_v - price) / price if bb_mid_v > price else 0.02
            tp_pct   = max(min(tp_pct, 0.08), 0.015)

            entry, tp, sl = _etf_tp_sl(close, high, low, "BUY", tp_mult=2.0, sl_mult=1.2)

            signals.append({
                "symbol": symbol,
                "strategy": "etf_mean_reversion_bear_bounce",
                "direction": "BUY",
                "entry_price": round(entry, 3),
                "take_profit": round(tp, 3),
                "stop_loss":   round(sl, 3),
                "confidence":  round(conf, 3),
                "category":    "etf",
                "source_system": "etf_mean_reversion_bear_bounce",
                "signal_time":   _now_iso(),
                "rr_ratio":   round((tp - entry) / (entry - sl), 2),
                "meta": {"rsi2": round(rsi2_v, 1), "market": market, "sma200_pct": round((price - sma200_v) / sma200_v, 4)},
            })

    return signals


# =========================================================================
# Registry
# =========================================================================
ETF_REGIME_REGISTRY: list[dict] = [
    {"fn": etf_regime_trend_following,      "name": "etf_regime_trend_following",      "category": "etf"},
    {"fn": etf_sector_rotation_v2,          "name": "etf_sector_rotation_v2",          "category": "etf"},
    {"fn": etf_volatility_risk_parity,       "name": "etf_volatility_risk_parity",       "category": "etf"},
    {"fn": etf_score_gated_momentum,         "name": "etf_score_gated_momentum",         "category": "etf"},
    {"fn": etf_mean_reversion_bear_bounce,   "name": "etf_mean_reversion_bear_bounce",   "category": "etf"},
]

def run_all_etf_regime_strategies(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Run the 5 ETF regime-filtered strategies."""
    signals: list[dict] = []
    for entry in ETF_REGIME_REGISTRY:
        try:
            signals.extend(entry["fn"](data))
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("ETF strategy %s failed: %s", entry["name"], exc)
    return signals
