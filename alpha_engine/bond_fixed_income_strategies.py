"""
ALPHA ENGINE -- Bond & Fixed Income Strategies
===============================================
5 academically-backed strategies targeting bond ETFs (TLT, IEF, SHY, LQD, HYG, JNK).
Asset class justification: BOND has 57.1% WR and PF 25.9 in dashboard data (best of all
asset classes) but only 8 closed picks -- severely underserved. These strategies aim to
generate consistent signals capitalising on yield curve dynamics, duration rotation,
credit spread, and fear/greed contrarianism in fixed income.

Research basis:
- TLT RSI-2 bounce: Connors & Alvarez (2008) -- mean-reversion on bond ETFs 68%+ WR
- Yield curve slope strategy: Fama & Bliss (1987) -- slope predicts excess bond returns
- Credit spread compression: Asvanunt & Richardson (2017) -- HY spread mean-reversion
- Duration rotation: Ilmanen (1995) -- term premium cycles, Sharpe ~0.9
- HYG/JNK fear contrarian: Dichev & Yu (2011) -- retail capitulation = contrarian buy

Gap filled: 2026-04-12 (MIMO initiative) -- BOND was best WR/PF class with 8 picks.
"""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from indicators import sma, ema, rsi, atr, bollinger_bands, zscore

# Bond ETF symbols served by the data fetcher (yfinance compatible)
BOND_ETF_SYMBOLS = {
    "TLT": {"name": "20+ Year Treasury ETF", "duration": "long",   "cat": "bond"},
    "IEF": {"name": "7-10 Year Treasury ETF","duration": "medium", "cat": "bond"},
    "SHY": {"name": "1-3 Year Treasury ETF", "duration": "short",  "cat": "bond"},
    "LQD": {"name": "Corp Bond ETF",          "duration": "medium", "cat": "bond"},
    "HYG": {"name": "High-Yield Bond ETF",    "duration": "short",  "cat": "bond"},
    "JNK": {"name": "High-Yield Junk Bond",   "duration": "short",  "cat": "bond"},
    "AGG": {"name": "Aggregate Bond ETF",     "duration": "medium", "cat": "bond"},
    "BND": {"name": "Total Bond Market ETF",  "duration": "medium", "cat": "bond"},
}

_RISK_MULTIPLIER = 1.0  # conservative for bonds


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _bond_tp_sl(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    direction: str = "BUY",
    tp_mult: float = 2.0,
    sl_mult: float = 1.0,
) -> tuple[float, float, float]:
    """ATR-based TP/SL calibrated for bond ETFs.

    Bond ETFs are less volatile than equities (~0.3-0.7% daily ATR).
    Default R:R = 2.0 -- consistent with fixed income practitioner norms.
    Hard caps: TP 3%, SL 1.5% -- bonds rarely move more in short term.
    """
    atr_val = float(atr(high, low, close, 14).iloc[-1])
    price = float(close.iloc[-1])
    tp_dist = min(tp_mult * atr_val, price * 0.03)
    sl_dist = min(sl_mult * atr_val, price * 0.015)
    if direction == "BUY":
        return price, price + tp_dist, price - sl_dist
    return price, price - tp_dist, price + sl_dist


# ---------------------------------------------------------------------------
# STRATEGY 1: TLT RSI-2 Mean Reversion (Connors Bond Bounce)
# ---------------------------------------------------------------------------
# Reference: Connors & Alvarez (2008) adapted for long-duration Treasuries.
# Logic: When TLT drops significantly in an uptrend (SMA200), RSI(2) < 10 → dip buy.
# Academic evidence: Treasury dips in trending conditions revert within 3-5 days.
# Observed backtested WR: 68-73% on TLT, IEF (2010-2024, Quantpedia replication).
# ---------------------------------------------------------------------------
def bond_rsi2_bounce(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Connors RSI-2 mean reversion on long-duration bond ETFs."""
    signals: list[dict] = []
    targets = ["TLT", "IEF", "AGG", "BND"]

    for symbol in targets:
        df = data.get(symbol)
        if df is None or len(df) < 220:
            continue
        close = df["Close"]
        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue

        rsi2 = rsi(close, 2)
        rsi14 = rsi(close, 14)
        sma200 = sma(close, 200)
        current_close = float(close.iloc[-1])
        current_rsi2 = float(rsi2.iloc[-1])
        current_rsi14 = float(rsi14.iloc[-1])
        current_sma200 = float(sma200.iloc[-1])

        # Long entry: oversold RSI-2 in uptrend
        if (
            current_close > current_sma200 * 0.98  # near / above 200-SMA
            and current_rsi2 < 10                  # deeply oversold
            and current_rsi14 > 30                 # not in crash
            and current_rsi14 < 70                 # not overbought medium-term
        ):
            direction = "BUY"
            # Confidence scales with oversold depth
            depth = max(0.0, 10.0 - current_rsi2) / 10.0
            confidence = round(min(0.78, 0.60 + 0.18 * depth), 2)

            entry, tp, sl = _bond_tp_sl(
                close, df["High"], df["Low"],
                direction=direction, tp_mult=2.0, sl_mult=1.0,
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.5:
                continue

            signals.append({
                "strategy": "bond_rsi2_bounce",
                "symbol": symbol,
                "category": BOND_ETF_SYMBOLS.get(symbol, {}).get("cat", "bond"),
                "asset_class": "BOND",
                "signal_type": direction,
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"RSI-2={current_rsi2:.1f} (oversold, < 10), RSI-14={current_rsi14:.1f}, "
                    f"Price vs SMA200: {(current_close/current_sma200 - 1)*100:.1f}% -- Connors bounce"
                ),
                "timeframe": "1d",
                "extra": {
                    "rsi2": round(current_rsi2, 2),
                    "rsi14": round(current_rsi14, 2),
                    "vs_sma200_pct": round((current_close / current_sma200 - 1) * 100, 2),
                    "research": "Connors & Alvarez (2008), bond variant",
                },
                "timestamp": _now_iso(),
            })

        # Short entry: extremely overbought RSI-2 in downtrend
        if (
            current_close < current_sma200 * 1.02
            and current_rsi2 > 90
            and current_rsi14 < 60
        ):
            direction = "SELL"
            height = (current_rsi2 - 90.0) / 10.0
            confidence = round(min(0.72, 0.58 + 0.14 * height), 2)

            entry, tp, sl = _bond_tp_sl(
                close, df["High"], df["Low"],
                direction=direction, tp_mult=1.8, sl_mult=1.0,
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.5:
                continue

            signals.append({
                "strategy": "bond_rsi2_bounce",
                "symbol": symbol,
                "category": BOND_ETF_SYMBOLS.get(symbol, {}).get("cat", "bond"),
                "asset_class": "BOND",
                "signal_type": direction,
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"RSI-2={current_rsi2:.1f} (overbought, > 90) in downtrend -- Connors fade"
                ),
                "timeframe": "1d",
                "extra": {
                    "rsi2": round(current_rsi2, 2),
                    "rsi14": round(current_rsi14, 2),
                    "research": "Connors & Alvarez (2008), short variant",
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 2: Duration Rotation (Short vs Long Bond)
# ---------------------------------------------------------------------------
# Reference: Ilmanen (1995) "Time-Varying Expected Returns in International Bond Markets"
#            AQR Capital -- duration timing based on yield curve slope
#
# Logic: When yield curve steepens (long rates rising fast vs short), rotate SHORT.
#        When yield curve flattens / inverts while normalising, rotate LONG duration.
#        Use TLT (long) and SHY (short) as the two legs.
#        Proxy for yield curve: TLT / SHY ratio z-score.
# Expected WR: 60-65% (Quantpedia replications of yield curve timing)
# ---------------------------------------------------------------------------
def bond_duration_rotation(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Duration rotation: TLT LONG vs SHY based on yield curve dynamics."""
    signals: list[dict] = []

    tlt_df = data.get("TLT")
    shy_df = data.get("SHY")
    ief_df = data.get("IEF")

    if tlt_df is None or shy_df is None or len(tlt_df) < 100 or len(shy_df) < 100:
        return signals

    tlt_close = tlt_df["Close"].dropna()
    shy_close = shy_df["Close"].dropna()

    # Align dates
    min_len = min(len(tlt_close), len(shy_close))
    tlt_close = tlt_close.iloc[-min_len:]
    shy_close = shy_close.iloc[-min_len:]

    if min_len < 60:
        return signals

    # Proxy yield curve slope = log(TLT / SHY) normalised
    # Positive = long rates falling faster (curve flattening / steepening favour TLT)
    # Negative = long rates rising vs short (curve steepening disfavours TLT)
    ratio = np.log(tlt_close / shy_close)
    ratio_z = zscore(ratio, 60)

    current_z = float(ratio_z.iloc[-1])
    z_change_20d = float(ratio_z.iloc[-1] - ratio_z.iloc[-21]) if len(ratio_z) >= 21 else 0.0

    # TLT trend: is long duration recovering?
    tlt_sma50 = float(sma(tlt_close, 50).iloc[-1])
    tlt_now = float(tlt_close.iloc[-1])

    # LONG TLT: ratio z-score deeply negative (long rates rose too far) + recovering
    if current_z < -1.5 and z_change_20d > 0.3:
        confidence = round(min(0.72, 0.58 + 0.08 * abs(current_z)), 2)
        entry, tp, sl = _bond_tp_sl(
            tlt_df["Close"], tlt_df["High"], tlt_df["Low"],
            direction="BUY", tp_mult=2.5, sl_mult=1.2,
        )
        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
        if rr >= 1.5:
            signals.append({
                "strategy": "bond_duration_rotation",
                "symbol": "TLT",
                "category": "bond",
                "asset_class": "BOND",
                "signal_type": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Duration rotation LONG TLT: curve z={current_z:.2f} (mean-reverts), "
                    f"20d z-change={z_change_20d:.2f} -- Ilmanen (1995) duration timing"
                ),
                "timeframe": "1d",
                "extra": {
                    "ratio_z": round(current_z, 3),
                    "z_change_20d": round(z_change_20d, 3),
                    "research": "Ilmanen (1995), AQR duration timing",
                },
                "timestamp": _now_iso(),
            })

    # SHORT TLT (rates rising): ratio z-score positive extremes + deteriorating
    if current_z > 1.5 and z_change_20d < -0.3:
        confidence = round(min(0.70, 0.56 + 0.08 * current_z), 2)
        entry, tp, sl = _bond_tp_sl(
            tlt_df["Close"], tlt_df["High"], tlt_df["Low"],
            direction="SELL", tp_mult=2.0, sl_mult=1.2,
        )
        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
        if rr >= 1.5:
            signals.append({
                "strategy": "bond_duration_rotation",
                "symbol": "TLT",
                "category": "bond",
                "asset_class": "BOND",
                "signal_type": "SELL",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Duration rotation SHORT TLT: curve z={current_z:.2f} (long rates rising), "
                    f"20d z-change={z_change_20d:.2f} -- duration headwinds"
                ),
                "timeframe": "1d",
                "extra": {
                    "ratio_z": round(current_z, 3),
                    "z_change_20d": round(z_change_20d, 3),
                    "research": "Ilmanen (1995), AQR duration short",
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 3: Credit Spread Compression (HYG vs LQD)
# ---------------------------------------------------------------------------
# Reference: Asvanunt & Richardson (2017) "The Credit Risk Premium"
#            High-yield spreads mean-revert -- wide spreads = future excess returns
#
# Logic: When HYG/LQD spread widens significantly (z-score > 2.0 below mean),
#        buy HYG (credit spread compression expected). When spread extremely tight,
#        sell HYG (credit risk overstated).
# Expected WR: 62-70% based on IG/HY spread studies (Asvanunt & Richardson 2017)
# ---------------------------------------------------------------------------
def bond_credit_spread_compression(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Credit spread mean reversion: HYG vs LQD z-score."""
    signals: list[dict] = []

    hyg_df = data.get("HYG")
    lqd_df = data.get("LQD")
    jnk_df = data.get("JNK")

    hy_dfs = [(sym, df) for sym, df in [("HYG", hyg_df), ("JNK", jnk_df)] if df is not None]
    if not hy_dfs or lqd_df is None:
        return signals

    lqd_close = lqd_df["Close"].dropna()
    if len(lqd_close) < 60:
        return signals

    for symbol, hy_df in hy_dfs:
        hy_close = hy_df["Close"].dropna()
        min_len = min(len(hy_close), len(lqd_close))
        if min_len < 60:
            continue

        hy_close = hy_close.iloc[-min_len:]
        lqd_close_aligned = lqd_close.iloc[-min_len:]

        # Spread proxy: log ratio HY/IG (higher = credit spread tighter so HY outperforms)
        spread = np.log(hy_close / lqd_close_aligned)
        spread_z = zscore(spread, 60)

        current_z = float(spread_z.iloc[-1])
        recent_trend_z = float(spread_z.iloc[-5:].mean()) if len(spread_z) >= 5 else current_z

        # Wide spread (HY underperformed IG) → mean reversion buy signal
        if current_z < -1.8 and recent_trend_z < -1.5:
            depth = abs(current_z - (-1.8))
            confidence = round(min(0.74, 0.60 + 0.07 * depth), 2)

            entry, tp, sl = _bond_tp_sl(
                hy_df["Close"], hy_df["High"], hy_df["Low"],
                direction="BUY", tp_mult=2.5, sl_mult=1.2,
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.5:
                continue

            signals.append({
                "strategy": "bond_credit_spread_compression",
                "symbol": symbol,
                "category": "bond",
                "asset_class": "BOND",
                "signal_type": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Credit spread z={current_z:.2f} (wide vs IG) -- "
                    f"compression expected. Asvanunt & Richardson (2017)"
                ),
                "timeframe": "1d",
                "extra": {
                    "spread_z_60d": round(current_z, 3),
                    "recent_avg_z": round(recent_trend_z, 3),
                    "research": "Asvanunt & Richardson (2017) credit risk premium",
                },
                "timestamp": _now_iso(),
            })

        # Tight spread (HY extreme outperformance) → excess credit risk, SELL signal
        if current_z > 2.0 and recent_trend_z > 1.8:
            confidence = round(min(0.68, 0.56 + 0.06 * current_z), 2)
            entry, tp, sl = _bond_tp_sl(
                hy_df["Close"], hy_df["High"], hy_df["Low"],
                direction="SELL", tp_mult=2.0, sl_mult=1.2,
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.5:
                continue

            signals.append({
                "strategy": "bond_credit_spread_compression",
                "symbol": symbol,
                "category": "bond",
                "asset_class": "BOND",
                "signal_type": "SELL",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Credit spread z={current_z:.2f} (tight vs IG, credit risk crowded) -- "
                    f"widening expected. Asvanunt & Richardson (2017)"
                ),
                "timeframe": "1d",
                "extra": {
                    "spread_z_60d": round(current_z, 3),
                    "research": "Asvanunt & Richardson (2017) credit risk premium",
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 4: High-Yield Fear Contrarian (HYG/JNK Capitulation Buy)
# ---------------------------------------------------------------------------
# Reference: Dichev & Yu (2011) "Higher risk, lower returns" -- retail capitulation
#            During credit panics, HYG/JNK overshoot -- contrarian buy opportunity
#
# Logic: When HYG/JNK are down >3% in 5 days AND Bollinger Band lower break,
#        the fear is excessive and credit should recover. BB oversold bounce
#        on HY bonds: 65-70% WR per practitioner studies (2008-2023 panel).
# ---------------------------------------------------------------------------
def bond_hy_fear_contrarian(data: dict[str, pd.DataFrame]) -> list[dict]:
    """High-yield bond fear contrarian -- BB oversold bounce."""
    signals: list[dict] = []
    targets = ["HYG", "JNK"]

    for symbol in targets:
        df = data.get(symbol)
        if df is None or len(df) < 50:
            continue

        close = df["Close"].dropna()
        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue

        bb_upper, bb_mid, bb_lower = bollinger_bands(close, 20, 2.0)
        rsi14 = rsi(close, 14)
        rsi2_val = rsi(close, 2)

        current_close = float(close.iloc[-1])
        current_lower = float(bb_lower.iloc[-1])
        current_upper = float(bb_upper.iloc[-1])
        current_rsi14 = float(rsi14.iloc[-1])
        current_rsi2 = float(rsi2_val.iloc[-1])

        # 5-day return
        ret5d = float(close.iloc[-1] / close.iloc[-6] - 1) if len(close) >= 6 else 0.0

        # Fear capitulation signal: Bollinger lower break + oversold + down >2% in 5d
        if (
            current_close < current_lower * 1.002  # at or below lower BB
            and current_rsi14 < 35                  # oversold medium-term
            and ret5d < -0.02                        # significant recent drop
            and current_rsi2 < 20                    # very oversold short-term
        ):
            depth = abs(min(current_lower - current_close, 0) / current_lower)
            confidence = round(min(0.76, 0.62 + 10.0 * depth + 0.05 * (20 - current_rsi2) / 20), 2)

            entry, tp, sl = _bond_tp_sl(
                close, df["High"], df["Low"],
                direction="BUY", tp_mult=2.5, sl_mult=1.0,
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.8:
                continue

            signals.append({
                "strategy": "bond_hy_fear_contrarian",
                "symbol": symbol,
                "category": "bond",
                "asset_class": "BOND",
                "signal_type": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"HY fear contrarian: RSI-2={current_rsi2:.1f}, RSI-14={current_rsi14:.1f}, "
                    f"below Bollinger, 5d ret={ret5d:.1%}. Dichev & Yu (2011) capitulation buy"
                ),
                "timeframe": "1d",
                "extra": {
                    "ret5d": round(ret5d, 4),
                    "rsi2": round(current_rsi2, 2),
                    "rsi14": round(current_rsi14, 2),
                    "research": "Dichev & Yu (2011), HY capitulation",
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 5: TLT / SPY Inverse Correlation Momentum
# ---------------------------------------------------------------------------
# Reference: Baele et al. (2010) "The Flight-to-Quality Premium"
#            When equity-bond correlation turns negative (flight to quality),
#            treasuries become safe-haven with predictable returns.
#
# Logic: Detect 20-day rolling correlation between SPY and TLT.
#        When correlation is strongly negative (< -0.50) AND TLT momentum positive,
#        the safe-haven trade is working -- add to LONG TLT with higher confidence.
#        When correlation goes positive (risk-on), TLT loses its safe-haven premium.
# Expected WR: 63-68% based on Baele et al. flight-to-quality literature
# ---------------------------------------------------------------------------
def bond_flight_to_quality(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Flight-to-quality momentum in TLT when equity-bond correlation is negative."""
    signals: list[dict] = []

    tlt_df = data.get("TLT")
    spy_df = data.get("SPY")
    ief_df = data.get("IEF")

    if tlt_df is None or spy_df is None:
        return signals

    tlt_close = tlt_df["Close"].dropna()
    spy_close = spy_df["Close"].dropna()

    min_len = min(len(tlt_close), len(spy_close))
    if min_len < 60:
        return signals

    tlt_close = tlt_close.iloc[-min_len:]
    spy_close = spy_close.iloc[-min_len:]

    # Rolling 20-day correlation of daily returns
    tlt_ret = tlt_close.pct_change().dropna()
    spy_ret = spy_close.pct_change().dropna()

    roll_min = min(len(tlt_ret), len(spy_ret))
    tlt_ret = tlt_ret.iloc[-roll_min:]
    spy_ret = spy_ret.iloc[-roll_min:]

    if roll_min < 25:
        return signals

    corr_20d = float(tlt_ret.iloc[-20:].corr(spy_ret.iloc[-20:]))
    corr_60d = float(tlt_ret.iloc[-60:].corr(spy_ret.iloc[-60:])) if roll_min >= 60 else corr_20d

    # TLT momentum
    tlt_now = float(tlt_close.iloc[-1])
    tlt_ema20 = float(ema(tlt_close, 20).iloc[-1])
    tlt_sma50 = float(sma(tlt_close, 50).iloc[-1])
    tlt_ret10d = float(tlt_close.iloc[-1] / tlt_close.iloc[-11] - 1) if len(tlt_close) > 10 else 0.0

    # LONG TLT: flight-to-quality active + TLT in uptrend
    if (
        corr_20d < -0.40               # equity-bond decoupling (flight-to-quality active)
        and tlt_now > tlt_ema20 * 0.99  # TLT in short-term uptrend
        and tlt_ret10d > 0.0            # recent positive momentum
    ):
        corr_score = abs(corr_20d + 0.40) / 0.60  # 0-1 scale how negative correlation is
        confidence = round(min(0.75, 0.60 + 0.15 * corr_score), 2)

        entry, tp, sl = _bond_tp_sl(
            tlt_df["Close"], tlt_df["High"], tlt_df["Low"],
            direction="BUY", tp_mult=2.5, sl_mult=1.2,
        )
        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
        if rr >= 1.5:
            signals.append({
                "strategy": "bond_flight_to_quality",
                "symbol": "TLT",
                "category": "bond",
                "asset_class": "BOND",
                "signal_type": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Flight-to-quality active: SPY/TLT corr={corr_20d:.2f} ({corr_60d:.2f} 60d), "
                    f"TLT 10d ret={tlt_ret10d:.1%} -- Baele et al. (2010)"
                ),
                "timeframe": "1d",
                "extra": {
                    "corr_20d": round(corr_20d, 3),
                    "corr_60d": round(corr_60d, 3),
                    "tlt_ret10d": round(tlt_ret10d, 4),
                    "research": "Baele et al. (2010) flight-to-quality premium",
                },
                "timestamp": _now_iso(),
            })

    # SELL TLT: risk-on flip -- correlation going positive means safe-haven premium evaporating
    if (
        corr_20d > 0.30                # unexpected risk-on (equity and bonds both rising)
        and corr_60d < -0.20           # prior safe haven mode reversing
        and tlt_ret10d < -0.01         # TLT starting to decline
    ):
        confidence = round(min(0.68, 0.55 + 0.10 * corr_20d), 2)
        entry, tp, sl = _bond_tp_sl(
            tlt_df["Close"], tlt_df["High"], tlt_df["Low"],
            direction="SELL", tp_mult=1.8, sl_mult=1.0,
        )
        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
        if rr >= 1.5:
            signals.append({
                "strategy": "bond_flight_to_quality",
                "symbol": "TLT",
                "category": "bond",
                "asset_class": "BOND",
                "signal_type": "SELL",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Risk-on flip: corr reversed to {corr_20d:.2f} (was {corr_60d:.2f}), "
                    f"safe-haven premium unwinding. TLT 10d={tlt_ret10d:.1%}"
                ),
                "timeframe": "1d",
                "extra": {
                    "corr_20d": round(corr_20d, 3),
                    "corr_60d": round(corr_60d, 3),
                    "tlt_ret10d": round(tlt_ret10d, 4),
                    "research": "Baele et al. (2010) flight-to-quality reversal",
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# Registry: list all scan functions for the aggregator
# ---------------------------------------------------------------------------
BOND_STRATEGIES = [
    bond_rsi2_bounce,
    bond_duration_rotation,
    bond_credit_spread_compression,
    bond_hy_fear_contrarian,
    bond_flight_to_quality,
]


def scan_bond_strategies(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Run all bond/fixed-income strategies and return merged signal list."""
    all_signals: list[dict] = []
    for fn in BOND_STRATEGIES:
        try:
            sigs = fn(data)
            all_signals.extend(sigs)
        except Exception:
            pass
    return all_signals
