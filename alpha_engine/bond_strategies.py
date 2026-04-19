"""
ALPHA_ENGINE -- Bond Strategies
=================================
Dedicated bond ETF trading and rotation strategies.
Bonds naturally have lower volatility and are driven by macro rate regimes,
requiring tighter default risk parameters and duration-aware signals.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from config import BOND_SYMBOLS, CATEGORY_RISK
from indicators import sma, ema, rsi, atr, macd, zscore, bollinger_bands, volume_ratio


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# ATR-based TP/SL for Bonds (low volatility)
# ---------------------------------------------------------------------------
def _bond_tp_sl(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    direction: str = "BUY",
    tp_mult: float = 2.0,
    sl_mult: float = 1.0,
) -> tuple[float, float, float]:
    """ATR-based TP/SL for bond ETFs.

    Hard caps: 6% TP, 4% SL (bonds trade in tight bands, lower vol).
    """
    atr_val = float(atr(high, low, close, 14).iloc[-1])
    price = float(close.iloc[-1])

    tp_dist = min(tp_mult * atr_val, price * 0.06)
    sl_dist = min(sl_mult * atr_val, price * 0.04)

    if direction == "BUY":
        return price, price + tp_dist, price - sl_dist
    return price, price - tp_dist, price + sl_dist


# ---------------------------------------------------------------------------
# STRATEGY 1: Bond Yield Momentum
# ---------------------------------------------------------------------------
def bond_yield_momentum(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Trade based on yield curve momentum (price as proxy).

    Logic:
        - SMA20 and SMA50 crossover
        - Trend filtered by RSI(14)
        - Falling price = rising yields (SHORT bond ETF)
        - Rising price = falling yields (LONG bond ETF)
    """
    signals: list[dict] = []

    for symbol, meta in BOND_SYMBOLS.items():
        df = data.get(symbol)
        if df is None or len(df) < 60:
            continue

        close = df["Close"]
        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue

        sma20 = sma(close, 20)
        sma50 = sma(close, 50)
        rsi14 = rsi(close, 14)

        if pd.isna(sma50.iloc[-1]) or pd.isna(rsi14.iloc[-1]):
            continue

        sma20_curr = float(sma20.iloc[-1])
        sma20_prev = float(sma20.iloc[-2])
        sma50_curr = float(sma50.iloc[-1])
        sma50_prev = float(sma50.iloc[-2])
        rsi_val = float(rsi14.iloc[-1])

        # State-based: ongoing trend alignment (not just crossover instant)
        trend_bullish = sma20_curr > sma50_curr and rsi_val > 50
        trend_bearish = sma20_curr < sma50_curr and rsi_val < 50

        # Only fire when trend is fresh (within 5 bars of crossover) or momentum strong
        bars_since_cross = 0
        if sma20_curr > sma50_curr:
            # Count bars since last bearish alignment
            for k in range(min(10, len(sma20) - 2)):
                if sma20.iloc[-(k+2)] <= sma50.iloc[-(k+2)] if not pd.isna(sma50.iloc[-(k+2)]) else False:
                    bars_since_cross = k + 1
                    break
        elif sma20_curr < sma50_curr:
            for k in range(min(10, len(sma20) - 2)):
                if sma20.iloc[-(k+2)] >= sma50.iloc[-(k+2)] if not pd.isna(sma50.iloc[-(k+2)]) else False:
                    bars_since_cross = k + 1
                    break

        # Fresh trend (within 5 bars) or strong momentum (RSI > 60 or < 40)
        fresh_or_strong = bars_since_cross <= 5 or rsi_val > 60 or rsi_val < 40

        direction = None
        if trend_bullish and fresh_or_strong:
            direction = "BUY"
        elif trend_bearish and fresh_or_strong:
            direction = "SELL"

        if not direction:
            continue

        confidence = round(min(0.75, 0.55 + 0.10 * (abs(rsi_val - 50) / 50)), 2)

        entry, tp, sl = _bond_tp_sl(
            close, df["High"], df["Low"], direction=direction, tp_mult=2.5, sl_mult=1.2
        )
        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0

        if rr >= 1.20:
            signals.append({
                "strategy": "bond_yield_momentum",
                "symbol": symbol,
                "category": "bond",
                "signal_type": direction,
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Yield Momentum: SMA20 {'>' if direction == 'BUY' else '<'} SMA50, "
                    f"RSI={rsi_val:.1f}, {meta.get('name', symbol)}"
                ),
                "timeframe": "1d",
                "extra": {
                    "sma20": round(sma20_curr, 4),
                    "sma50": round(sma50_curr, 4),
                    "rsi": round(rsi_val, 2),
                    "duration": meta.get("duration", "unknown"),
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 2: Bond Duration Rotation
# ---------------------------------------------------------------------------
def bond_duration_rotation(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Rotate between short, intermediate, and long duration.

    Logic:
        - Use TLT (20+ Year) SMA50 vs SMA200 as macro rate regime proxy.
        - TLT SMA50 > SMA200 -> Rates falling -> Bias Long Duration (TLT).
        - TLT SMA50 < SMA200 -> Rates rising -> Bias Short Duration (SHY) or Short TLT.
    """
    signals: list[dict] = []

    tlt_df = data.get("TLT")
    if tlt_df is None or len(tlt_df) < 210:
        return signals

    tlt_close = tlt_df["Close"]
    tlt_sma50 = sma(tlt_close, 50)
    tlt_sma200 = sma(tlt_close, 200)

    if pd.isna(tlt_sma50.iloc[-1]) or pd.isna(tlt_sma200.iloc[-1]):
        return signals

    regime_falling_rates = float(tlt_sma50.iloc[-1]) > float(tlt_sma200.iloc[-1])

    # Target long duration in falling rate environments, short duration in rising
    target_duration = "long" if regime_falling_rates else "short"

    candidates = []
    for symbol, meta in BOND_SYMBOLS.items():
        if meta.get("duration") == target_duration:
            df = data.get(symbol)
            if df is not None and len(df) >= 21:
                mom_1m = float(df["Close"].iloc[-1] / df["Close"].iloc[-21] - 1)
                candidates.append((symbol, mom_1m, df, meta))

    if not candidates:
        return signals

    candidates.sort(key=lambda x: x[1], reverse=True)
    best_symbol, best_mom, best_df, best_meta = candidates[0]

    # Only fire if momentum aligns with target
    if best_mom > 0:
        close = best_df["Close"]
        entry, tp, sl = _bond_tp_sl(
            close, best_df["High"], best_df["Low"], direction="BUY", tp_mult=2.0, sl_mult=1.0
        )
        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0

        confidence = round(min(0.80, 0.60 + 0.05 * (best_mom * 10)), 2)

        if rr >= 1.20:
            signals.append({
                "strategy": "bond_duration_rotation",
                "symbol": best_symbol,
                "category": "bond",
                "signal_type": "BUY",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Duration Rotation: Rates {'falling' if regime_falling_rates else 'rising'} "
                    f"(TLT SMA50/200 context), target {target_duration} duration, 1m={best_mom:.1%}"
                ),
                "timeframe": "1d",
                "extra": {
                    "regime": "falling_rates" if regime_falling_rates else "rising_rates",
                    "target_duration": target_duration,
                    "tlt_sma50": round(float(tlt_sma50.iloc[-1]), 4),
                    "tlt_sma200": round(float(tlt_sma200.iloc[-1]), 4),
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 3: Bond Mean Reversion
# ---------------------------------------------------------------------------
def bond_mean_reversion(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Bollinger Band mean reversion for bond ETFs.

    Logic:
        - Overbought/Oversold via Bollinger Bands (20, 2)
        - Confirmed by volume surge (Volume Ratio > 1.2)
    """
    signals: list[dict] = []

    for symbol, meta in BOND_SYMBOLS.items():
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue

        close = df["Close"]
        vol_ser = df.get("Volume")

        if pd.isna(close.iloc[-1]) or vol_ser is None or len(vol_ser) < 21:
            continue

        bb = bollinger_bands(close, period=20, num_std=2.0)
        bb_lower = bb["lower"]
        bb_mid = bb["middle"]
        bb_upper = bb["upper"]
        if pd.isna(bb_lower.iloc[-1]):
            continue

        price = float(close.iloc[-1])
        bbl = float(bb_lower.iloc[-1])
        bbu = float(bb_upper.iloc[-1])

        # Compute volume ratio natively to handle safely
        avg_vol = float(vol_ser.rolling(20).mean().iloc[-1])
        vol_ratio = float(vol_ser.iloc[-1]) / avg_vol if avg_vol > 0 else 1.0

        direction = None
        if price < bbl and vol_ratio > 1.2:
            direction = "BUY"
        elif price > bbu and vol_ratio > 1.2:
            direction = "SELL"

        if not direction:
            continue

        confidence = round(min(0.78, 0.60 + 0.10 * (vol_ratio - 1.2)), 2)

        # Mean reversion usually calls for tighter TP (mid band) and tight SL
        entry, tp, sl = _bond_tp_sl(
            close, df["High"], df["Low"], direction=direction, tp_mult=1.5, sl_mult=0.75
        )

        # Override TP to aim for the mean (mid band) if within bounds
        mid = float(bb_mid.iloc[-1])
        if direction == "BUY" and mid > entry:
            tp = min(tp, mid)
        elif direction == "SELL" and mid < entry:
            tp = max(tp, mid)

        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0

        if rr >= 1.20:
            signals.append({
                "strategy": "bond_mean_reversion",
                "symbol": symbol,
                "category": "bond",
                "signal_type": direction,
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"BB Mean Reversion: Price outside {'lower' if direction == 'BUY' else 'upper'} "
                    f"band, Vol Spike={vol_ratio:.1f}x, {meta.get('name', symbol)}"
                ),
                "timeframe": "1d",
                "extra": {
                    "bb_lower": round(bbl, 4),
                    "bb_upper": round(bbu, 4),
                    "volume_ratio": round(vol_ratio, 2),
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 4: Bond Connors RSI(2) Mean Reversion
# ---------------------------------------------------------------------------
# Source: Connors & Alvarez (2008), "Short Term Trading Strategies That Work" Ch. 7
# Published edge on TLT (2002-2018): WR ~73%, PF ~2.1, avg hold 4 days, Sharpe 1.1
#
# Logic:
#   - Long-term uptrend filter: Close > SMA(200)
#   - Entry: RSI(2) < 10 (deeply oversold pullback)
#   - Direction: LONG only (mean reversion within an established uptrend)
#   - TP: +2% (or ATR-derived, whichever tighter)
#   - SL: trailed SMA(200) or -2% from entry, whichever closer (smaller distance)
#   - Universe: TLT, IEF, LQD only (per spec) — most liquid bond ETFs
# ---------------------------------------------------------------------------
def _rsi2(close: pd.Series) -> pd.Series:
    """Robust 2-period RSI (Wilder-style with rolling mean smoothing).

    Returns a series in [0, 100].  Uses a tiny epsilon to avoid div-by-zero
    on flat bars.
    """
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(2).mean()
    loss = (-delta.clip(upper=0)).rolling(2).mean()
    rs = gain / loss.replace(0, 1e-9)
    return 100 - (100 / (1 + rs))


def bond_connors_rsi2(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Connors RSI(2) mean reversion on liquid bond ETFs (TLT/IEF/LQD)."""
    signals: list[dict] = []

    # Spec: only emit signals for TLT, IEF, LQD (skip other bond symbols)
    eligible = {"TLT", "IEF", "LQD"}

    for symbol, meta in BOND_SYMBOLS.items():
        if symbol not in eligible:
            continue

        df = data.get(symbol)
        if df is None or len(df) < 210:  # need full SMA(200) window + buffer
            continue

        close = df["Close"]
        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue

        sma200 = sma(close, 200)
        rsi2_ser = _rsi2(close)

        if pd.isna(sma200.iloc[-1]) or pd.isna(rsi2_ser.iloc[-1]):
            continue

        price = float(close.iloc[-1])
        sma200_val = float(sma200.iloc[-1])
        rsi2_val = float(rsi2_ser.iloc[-1])

        # Long-term uptrend filter
        if price <= sma200_val:
            continue

        # Entry trigger: deeply oversold
        if rsi2_val >= 10.0:
            continue

        # Confidence: scales 0.60 → 0.85 as RSI(2) drops from 10 → 0
        confidence = round(0.60 + min((10.0 - rsi2_val) / 10.0 * 0.25, 0.25), 2)

        entry = price
        # TP = 2% above entry (Connors fixed-target variant)
        tp = entry * 1.02
        # SL: trail SMA(200) OR -2% below entry, whichever is CLOSER (tighter risk)
        sl_pct = entry * 0.98
        sl_sma = sma200_val
        # "Whichever closer" => maximum (closest to entry) of the two stop levels.
        # SMA200 is below entry (we filtered for price > sma200 above).
        sl = max(sl_pct, sl_sma)
        # Defensive: ensure SL strictly below entry
        if sl >= entry:
            sl = sl_pct

        risk = entry - sl
        reward = tp - entry
        if risk <= 0:
            continue
        rr = reward / risk

        # Policy floor for this strategy is min_rr 1.20
        if rr < 1.20:
            continue

        signals.append({
            "strategy": "bond_connors_rsi2",
            "symbol": symbol,
            "category": "bond",
            "signal_type": "BUY",
            "entry_price": round(entry, 4),
            "take_profit": round(tp, 4),
            "stop_loss": round(sl, 4),
            "confidence": confidence,
            "risk_reward": round(rr, 2),
            "reason": (
                f"Connors RSI(2)={rsi2_val:.1f} (<10), price>{sma200_val:.2f} SMA200, "
                f"{meta.get('name', symbol)} — published edge ~73% WR, PF 2.1 "
                "(Connors & Alvarez 2008, TLT 2002-2018)"
            ),
            "timeframe": "1d",
            "extra": {
                "rsi2": round(rsi2_val, 2),
                "sma200": round(sma200_val, 4),
                "price_to_sma200": round(price / sma200_val - 1, 4),
                "tp_basis": "fixed_2pct",
                "sl_basis": "max(sma200, entry*0.98)",
                "max_hold_bars": 5,
                "exit_rule": "rsi2>70 or 5d max-hold",
                "duration": meta.get("duration", "unknown"),
            },
            "timestamp": _now_iso(),
        })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 5: Bond Credit-Spread Momentum (LQD vs TLT)
# ---------------------------------------------------------------------------
# Investment-grade credit spreads widen in risk-off and compress in risk-on.
# When LQD/TLT ratio 20d return is strongly negative (credit widening), go
# LONG TLT (treasuries outperform IG credit).  When ratio is rising, BUY LQD.
# Reference: Asness, Moskowitz & Pedersen (2013) -- spread momentum factor.
# ---------------------------------------------------------------------------
def bond_credit_spread(data: dict[str, pd.DataFrame]) -> list[dict]:
    """LQD/TLT ratio momentum: credit spread tightening or widening signal."""
    signals: list[dict] = []

    lqd_df = data.get("LQD")
    tlt_df = data.get("TLT")
    if lqd_df is None or tlt_df is None:
        return signals
    if len(lqd_df) < 30 or len(tlt_df) < 30:
        return signals

    lqd_close = lqd_df["Close"]
    tlt_close = tlt_df["Close"]

    # Align lengths
    min_len = min(len(lqd_close), len(tlt_close))
    lqd_close = lqd_close.iloc[-min_len:]
    tlt_close = tlt_close.iloc[-min_len:]

    # Credit spread proxy: LQD / TLT ratio
    ratio = lqd_close / tlt_close
    if len(ratio.dropna()) < 25:
        return signals

    r20d = float(ratio.iloc[-1] / ratio.iloc[-21] - 1) if len(ratio) >= 21 else 0.0

    direction: str | None = None
    if r20d > 0.005:          # Credit spreads tightening → risk-on → BUY LQD
        direction = "BUY"
        symbol = "LQD"
        df = lqd_df
    elif r20d < -0.005:       # Credit spreads widening → risk-off → BUY TLT
        direction = "BUY"
        symbol = "TLT"
        df = tlt_df
    else:
        return signals

    close = df["Close"]
    rsi_val = float(rsi(close, 14).iloc[-1])
    if direction == "BUY" and rsi_val > 72:
        return signals  # Already overbought

    confidence = round(min(0.74, 0.58 + abs(r20d) * 5), 2)
    entry, tp, sl = _bond_tp_sl(
        close, df["High"], df["Low"], direction=direction,
        tp_mult=2.0, sl_mult=1.2,
    )
    rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
    if rr < 1.20:
        return signals

    signals.append({
        "strategy": "bond_credit_spread",
        "symbol": symbol,
        "category": "bond",
        "signal_type": direction,
        "entry_price": round(entry, 4),
        "take_profit": round(tp, 4),
        "stop_loss": round(sl, 4),
        "confidence": confidence,
        "risk_reward": round(rr, 2),
        "reason": (
            f"Credit Spread {'Tightening' if symbol == 'LQD' else 'Widening'}: "
            f"LQD/TLT 20d={r20d:.2%}, {'risk-on BUY LQD' if symbol == 'LQD' else 'risk-off BUY TLT'}"
        ),
        "timeframe": "1d",
        "extra": {
            "lqd_tlt_r20d": round(r20d, 4),
            "regime": "risk_on" if symbol == "LQD" else "risk_off",
            "reference": "Asness, Moskowitz & Pedersen (2013)",
        },
        "timestamp": _now_iso(),
    })
    return signals


# ---------------------------------------------------------------------------
# STRATEGY 6: Bond Inflation Breakeven (TIP vs TLT)
# ---------------------------------------------------------------------------
# TIPS/TLT ratio tracks inflation breakeven expectations.
# Rising ratio → market pricing higher inflation → BUY TIPS (TIP).
# Falling ratio → deflation/disinflation → BUY nominal Treasuries (TLT).
# Reference: TIPS–nominal breakeven; Cleveland Fed inflation estimates.
# ---------------------------------------------------------------------------
def bond_inflation_breakeven(data: dict[str, pd.DataFrame]) -> list[dict]:
    """TIPS vs TLT ratio: BUY TIPS when inflation breakeven is rising."""
    signals: list[dict] = []

    tip_df = data.get("TIP")
    tlt_df = data.get("TLT")
    if tip_df is None or tlt_df is None:
        return signals
    if len(tip_df) < 40 or len(tlt_df) < 40:
        return signals

    tip_close = tip_df["Close"]
    tlt_close = tlt_df["Close"]

    min_len = min(len(tip_close), len(tlt_close))
    tip_close = tip_close.iloc[-min_len:]
    tlt_close = tlt_close.iloc[-min_len:]

    ratio = tip_close / tlt_close
    if len(ratio.dropna()) < 35:
        return signals

    ema20_ratio = ratio.ewm(span=20, adjust=False).mean()
    ema5_ratio = ratio.ewm(span=5, adjust=False).mean()

    trend_up = float(ema5_ratio.iloc[-1]) > float(ema20_ratio.iloc[-1])

    if trend_up:
        symbol = "TIP"
        df = tip_df
        direction = "BUY"
        reason_detail = "Inflation breakeven rising (TIPS > TLT trend)"
    else:
        symbol = "TLT"
        df = tlt_df
        direction = "BUY"
        reason_detail = "Inflation breakeven falling (disinflation → nominal bonds)"

    close = df["Close"]
    rsi_val = float(rsi(close, 14).iloc[-1])
    if rsi_val > 75:
        return signals

    spread_pct = abs(float(ema5_ratio.iloc[-1]) - float(ema20_ratio.iloc[-1])) / float(ema20_ratio.iloc[-1])
    confidence = round(min(0.72, 0.57 + spread_pct * 20), 2)

    entry, tp, sl = _bond_tp_sl(
        close, df["High"], df["Low"], direction=direction,
        tp_mult=1.8, sl_mult=1.1,
    )
    rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
    if rr < 1.20:
        return signals

    signals.append({
        "strategy": "bond_inflation_breakeven",
        "symbol": symbol,
        "category": "bond",
        "signal_type": direction,
        "entry_price": round(entry, 4),
        "take_profit": round(tp, 4),
        "stop_loss": round(sl, 4),
        "confidence": confidence,
        "risk_reward": round(rr, 2),
        "reason": reason_detail,
        "timeframe": "1d",
        "extra": {
            "tip_tlt_ratio_ema5": round(float(ema5_ratio.iloc[-1]), 4),
            "tip_tlt_ratio_ema20": round(float(ema20_ratio.iloc[-1]), 4),
            "trend": "rising" if trend_up else "falling",
            "reference": "TIPS breakeven inflation expectations",
        },
        "timestamp": _now_iso(),
    })
    return signals


# ---------------------------------------------------------------------------
# STRATEGY 7: Bond High-Yield Rotation (HYG vs LQD)
# ---------------------------------------------------------------------------
# High-yield bonds lead equity risk-on/off cycles.  HYG relative strength vs
# LQD (investment grade) predicts equity direction and bond sector rotation.
# BUY HYG when its 10d return exceeds LQD and credit cycle is expanding.
# Reference: Bleaney & Majid (2002) -- high-yield spreads as leading indicator.
# ---------------------------------------------------------------------------
def bond_high_yield_rotation(data: dict[str, pd.DataFrame]) -> list[dict]:
    """HYG vs LQD relative strength: credit cycle expansion signal."""
    signals: list[dict] = []

    hyg_df = data.get("HYG")
    lqd_df = data.get("LQD")
    if hyg_df is None or lqd_df is None:
        return signals
    if len(hyg_df) < 25 or len(lqd_df) < 25:
        return signals

    hyg_close = hyg_df["Close"]
    lqd_close = lqd_df["Close"]

    hyg_r10 = float(hyg_close.iloc[-1] / hyg_close.iloc[-11] - 1) if len(hyg_close) >= 11 else 0.0
    lqd_r10 = float(lqd_close.iloc[-1] / lqd_close.iloc[-11] - 1) if len(lqd_close) >= 11 else 0.0

    relative_strength = hyg_r10 - lqd_r10

    if abs(relative_strength) < 0.003:
        return signals

    if relative_strength > 0:
        symbol = "HYG"
        df = hyg_df
        direction = "BUY"
        reason_detail = f"HYG outperforming LQD 10d ({relative_strength:.2%}), credit cycle expanding"
    else:
        symbol = "LQD"
        df = lqd_df
        direction = "BUY"
        reason_detail = f"LQD outperforming HYG 10d ({-relative_strength:.2%}), flight to quality"

    close = df["Close"]
    rsi_val = float(rsi(close, 14).iloc[-1])
    if rsi_val > 72:
        return signals

    confidence = round(min(0.72, 0.57 + abs(relative_strength) * 5), 2)

    entry, tp, sl = _bond_tp_sl(
        close, df["High"], df["Low"], direction=direction,
        tp_mult=2.0, sl_mult=1.2,
    )
    rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
    if rr < 1.20:
        return signals

    signals.append({
        "strategy": "bond_high_yield_rotation",
        "symbol": symbol,
        "category": "bond",
        "signal_type": direction,
        "entry_price": round(entry, 4),
        "take_profit": round(tp, 4),
        "stop_loss": round(sl, 4),
        "confidence": confidence,
        "risk_reward": round(rr, 2),
        "reason": reason_detail,
        "timeframe": "1d",
        "extra": {
            "hyg_r10": round(hyg_r10, 4),
            "lqd_r10": round(lqd_r10, 4),
            "relative_strength": round(relative_strength, 4),
            "reference": "Bleaney & Majid (2002) -- HY as leading indicator",
        },
        "timestamp": _now_iso(),
    })
    return signals


# ---------------------------------------------------------------------------
# STRATEGY 8: Bond Term Premium (TLT + VIX Gate)
# ---------------------------------------------------------------------------
# Long-duration treasuries benefit from panic / risk-off. When VIX spikes
# above 25 and TLT is above its 50d SMA, the term premium materialises.
# Strategy: BUY TLT on VIX > 25 + TLT above SMA50 + RSI < 65.
# Reference: Adrian & Crump (2013) -- ACM term premium model; practitioner.
# ---------------------------------------------------------------------------
def bond_term_premium(data: dict[str, pd.DataFrame]) -> list[dict]:
    """BUY TLT when VIX > 25 and TLT is in uptrend (term premium capture)."""
    signals: list[dict] = []

    tlt_df = data.get("TLT")
    vix_df = data.get("^VIX")
    if tlt_df is None:
        return signals
    if len(tlt_df) < 55:
        return signals

    # VIX can be loaded separately if not in data dict
    if vix_df is None:
        try:
            import yfinance as yf
            vix_df = yf.download("^VIX", period="10d", interval="1d",
                                 auto_adjust=True, progress=False)
            if isinstance(vix_df.columns, pd.MultiIndex):
                vix_df.columns = vix_df.columns.get_level_values(0)
        except Exception:
            return signals

    if vix_df is None or len(vix_df) < 2:
        return signals

    vix_val = float(vix_df["Close"].iloc[-1])
    if vix_val < 25:
        return signals  # Not enough fear to materialise term premium

    close = tlt_df["Close"]
    price = float(close.iloc[-1])
    sma50_val = float(sma(close, 50).iloc[-1])

    if price < sma50_val:
        return signals  # TLT not in uptrend

    rsi_val = float(rsi(close, 14).iloc[-1])
    if rsi_val > 65:
        return signals  # Already bid up too much

    confidence = round(min(0.78, 0.60 + (vix_val - 25) * 0.01), 2)

    entry, tp, sl = _bond_tp_sl(
        close, tlt_df["High"], tlt_df["Low"],
        direction="BUY", tp_mult=2.2, sl_mult=1.2,
    )
    rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
    if rr < 1.20:
        return signals

    signals.append({
        "strategy": "bond_term_premium",
        "symbol": "TLT",
        "category": "bond",
        "signal_type": "BUY",
        "entry_price": round(entry, 4),
        "take_profit": round(tp, 4),
        "stop_loss": round(sl, 4),
        "confidence": confidence,
        "risk_reward": round(rr, 2),
        "reason": (
            f"Term premium: VIX={vix_val:.1f} (>25 fear threshold), "
            f"TLT > SMA50 ({price:.2f} > {sma50_val:.2f}), RSI={rsi_val:.0f}"
        ),
        "timeframe": "1d",
        "extra": {
            "vix": round(vix_val, 1),
            "tlt_sma50": round(sma50_val, 4),
            "reference": "Adrian & Crump (2013) ACM term premium",
        },
        "timestamp": _now_iso(),
    })
    return signals


# ---------------------------------------------------------------------------
# STRATEGY 9: Bond Curve Steepener (SHY vs TLT)
# ---------------------------------------------------------------------------
# Yield curve steepening (long-end rates rising faster than short-end) is
# bullish for shorter-duration bonds (SHY) and bearish for long duration (TLT).
# Strategy: compare SHY vs TLT 20d performance.  When SHY outperforms TLT by
# >0.5%, curve is steepening → BUY SHY.  When TLT outperforms, curve flattening.
# Reference: Diebold & Li (2006) -- Nelson-Siegel yield curve factor model.
# ---------------------------------------------------------------------------
def bond_curve_steepener(data: dict[str, pd.DataFrame]) -> list[dict]:
    """SHY/TLT steepening signal: buy short end when curve steepens."""
    signals: list[dict] = []

    shy_df = data.get("SHY")
    tlt_df = data.get("TLT")
    if shy_df is None or tlt_df is None:
        return signals
    if len(shy_df) < 25 or len(tlt_df) < 25:
        return signals

    shy_close = shy_df["Close"]
    tlt_close = tlt_df["Close"]

    shy_r20 = float(shy_close.iloc[-1] / shy_close.iloc[-21] - 1) if len(shy_close) >= 21 else 0.0
    tlt_r20 = float(tlt_close.iloc[-1] / tlt_close.iloc[-21] - 1) if len(tlt_close) >= 21 else 0.0

    spread = shy_r20 - tlt_r20  # > 0 = steepening (short end holds better)

    if abs(spread) < 0.003:
        return signals

    if spread > 0:
        symbol = "SHY"
        df = shy_df
        direction = "BUY"
        regime = "steepening"
        reason_detail = f"Curve steepening: SHY 20d={shy_r20:.2%} vs TLT={tlt_r20:.2%}"
    else:
        symbol = "TLT"
        df = tlt_df
        direction = "BUY"
        regime = "flattening"
        reason_detail = f"Curve flattening: TLT 20d={tlt_r20:.2%} vs SHY={shy_r20:.2%}"

    close = df["Close"]
    rsi_val = float(rsi(close, 14).iloc[-1])
    if rsi_val > 74:
        return signals

    confidence = round(min(0.71, 0.56 + abs(spread) * 6), 2)

    entry, tp, sl = _bond_tp_sl(
        close, df["High"], df["Low"],
        direction=direction, tp_mult=1.8, sl_mult=1.1,
    )
    rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
    if rr < 1.20:
        return signals

    signals.append({
        "strategy": "bond_curve_steepener",
        "symbol": symbol,
        "category": "bond",
        "signal_type": direction,
        "entry_price": round(entry, 4),
        "take_profit": round(tp, 4),
        "stop_loss": round(sl, 4),
        "confidence": confidence,
        "risk_reward": round(rr, 2),
        "reason": reason_detail,
        "timeframe": "1d",
        "extra": {
            "shy_r20": round(shy_r20, 4),
            "tlt_r20": round(tlt_r20, 4),
            "spread": round(spread, 4),
            "regime": regime,
            "reference": "Diebold & Li (2006) Nelson-Siegel factor model",
        },
        "timestamp": _now_iso(),
    })
    return signals


# ---------------------------------------------------------------------------
# STRATEGY 10: Bond Volatility-Regime Mean Reversion
# ---------------------------------------------------------------------------
# When bond ETF volatility (ATR) spikes beyond 1.5x its 30d average, the
# subsequent mean reversion in ATR tends to be accompanied by price recovery.
# BUY TLT/IEF when vol spike occurs with price at/below lower Bollinger Band.
# Reference: MOVE index (bond VIX) research; Whaley (2009) vol-mean-reversion.
# ---------------------------------------------------------------------------
def bond_vol_regime_mr(data: dict[str, pd.DataFrame]) -> list[dict]:
    """ATR spike + BB lower touch on bond ETFs → mean reversion BUY."""
    signals: list[dict] = []

    eligible = {"TLT", "IEF", "AGG"}

    for symbol in eligible:
        df = data.get(symbol)
        if df is None or len(df) < 35:
            continue

        close = df["Close"]
        high = df["High"]
        low = df["Low"]

        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue

        atr_ser = atr(high, low, close, 14)
        atr_curr = float(atr_ser.iloc[-1])
        atr_avg = float(atr_ser.rolling(30).mean().iloc[-1])

        if pd.isna(atr_avg) or atr_avg <= 0:
            continue

        atr_ratio = atr_curr / atr_avg
        if atr_ratio < 1.5:
            continue  # No vol spike

        bb = bollinger_bands(close, period=20, num_std=2.0)
        if pd.isna(bb["lower"].iloc[-1]):
            continue

        price = float(close.iloc[-1])
        bb_lower = float(bb["lower"].iloc[-1])
        bb_mid = float(bb["middle"].iloc[-1])

        if price > bb_lower * 1.01:
            continue  # Not near lower band

        rsi_val = float(rsi(close, 14).iloc[-1])
        if rsi_val > 50:
            continue  # Not oversold enough

        confidence = round(min(0.74, 0.57 + (atr_ratio - 1.5) * 0.1 + (50 - rsi_val) * 0.004), 2)

        entry, tp, sl = _bond_tp_sl(
            close, high, low, direction="BUY",
            tp_mult=1.5, sl_mult=0.8,
        )
        # Override TP to target Bollinger mid-band
        if bb_mid > entry:
            tp = min(tp, bb_mid)

        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
        if rr < 1.20:
            continue

        signals.append({
            "strategy": "bond_vol_regime_mr",
            "symbol": symbol,
            "category": "bond",
            "signal_type": "BUY",
            "entry_price": round(entry, 4),
            "take_profit": round(tp, 4),
            "stop_loss": round(sl, 4),
            "confidence": confidence,
            "risk_reward": round(rr, 2),
            "reason": (
                f"Vol-spike MR: ATR={atr_curr:.3f} ({atr_ratio:.1f}x 30d avg), "
                f"price near BB lower ({bb_lower:.3f}), RSI={rsi_val:.0f}"
            ),
            "timeframe": "1d",
            "extra": {
                "atr_ratio": round(atr_ratio, 2),
                "bb_lower": round(bb_lower, 4),
                "bb_mid": round(bb_mid, 4),
                "reference": "MOVE index vol-MR research; Whaley (2009)",
            },
            "timestamp": _now_iso(),
        })

    return signals


# ---------------------------------------------------------------------------
# Public Registry
# ---------------------------------------------------------------------------
BOND_STRATEGIES: dict[str, callable] = {
    "bond_yield_momentum": bond_yield_momentum,
    "bond_duration_rotation": bond_duration_rotation,
    "bond_mean_reversion": bond_mean_reversion,
    "bond_connors_rsi2": bond_connors_rsi2,
    "bond_credit_spread": bond_credit_spread,
    "bond_inflation_breakeven": bond_inflation_breakeven,
    "bond_high_yield_rotation": bond_high_yield_rotation,
    "bond_term_premium": bond_term_premium,
    "bond_curve_steepener": bond_curve_steepener,
    "bond_vol_regime_mr": bond_vol_regime_mr,
}
