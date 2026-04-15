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
# Public Registry
# ---------------------------------------------------------------------------
BOND_STRATEGIES: dict[str, callable] = {
    "bond_yield_momentum": bond_yield_momentum,
    "bond_duration_rotation": bond_duration_rotation,
    "bond_mean_reversion": bond_mean_reversion,
}
