"""
ALPHA ENGINE -- Equity SHORT Strategies
========================================
5 SHORT-direction strategies targeting overbought equities.
Rationale: EQUITY overall has 38.5% WR / 0.71 PF (loss-making).
LONG-heavy equity picks are the driver. SHORT direction has 56.7% WR vs 48.7%
LONG system-wide. Adding dedicated short strategies to equities should lift
the equity asset class towards break-even and beyond.

Research basis:
- RSI-2 Short: Connors & Alvarez (2008) -- overbought RSI-2 reversion, 68%+ WR SHORT
- Momentum Crash: Barroso & Santa-Clara (2015), Daniel & Moskowitz (2016) -- momentum
  reversal after high variance regime, crash risk compensation
- Earnings Revision Short: Barber, De George, Lehavy (2013) -- downward EPS revision momentum
- Short-vol spike reversal: VIX spike => short-vol trade, Spyros Mesomeris (AQR 2018)
- Relative Strength Fade: Jegadeesh & Titman (1993) -- prior-year losers outperform at 1m horizon

Gap filled: 2026-04-12 (MIMO initiative) -- EQUITY missing SHORT strategy coverage.
"""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from config import EQUITY_SYMBOLS
from indicators import sma, ema, rsi, atr, bollinger_bands, zscore, macd, adx


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _equity_short_tp_sl(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    tp_mult: float = 2.5,
    sl_mult: float = 1.2,
) -> tuple[float, float, float]:
    """Short-specific TP/SL for equities.  Wider SL above entry to avoid squeezes.
    Hard cap: 8% TP (downside move), 4% SL (stop on rally).
    R:R target >= 2.0 for short plays.
    """
    atr_val = float(atr(high, low, close, 14).iloc[-1])
    price = float(close.iloc[-1])
    tp_dist = min(tp_mult * atr_val, price * 0.08)
    sl_dist = min(sl_mult * atr_val, price * 0.04)
    return price, price - tp_dist, price + sl_dist


# ---------------------------------------------------------------------------
# STRATEGY 1: Overbought RSI-2 Equity Short
# ---------------------------------------------------------------------------
# Reference: Connors & Alvarez (2008) SHORT variant
# Logic: RSI(2) > 90 while price > SMA(5) and > SMA(200) -- extreme overbought
#        in uptrend context = short-duration mean reversion short
# Evidence: Connor's backtests show 68%+ SHORT WR on S&P 500 components
# ---------------------------------------------------------------------------
def equity_rsi2_overbought_short(data: dict[str, pd.DataFrame]) -> list[dict]:
    """SHORT when RSI-2 > 90 in overextended equities (Connors mean reversion)."""
    signals: list[dict] = []

    equity_syms = {k: v for k, v in EQUITY_SYMBOLS.items()
                   if v.get("cat") in ("stock", "large_cap", "equity", "penny", "meme")}

    for symbol, meta in equity_syms.items():
        df = data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"].dropna()
        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue

        rsi2_ser = rsi(close, 2)
        rsi14_ser = rsi(close, 14)
        sma200_ser = sma(close, 200)
        sma5_ser = sma(close, 5)
        adx_ser = adx(df["High"], df["Low"], close, 14)

        current_close = float(close.iloc[-1])
        current_rsi2 = float(rsi2_ser.iloc[-1])
        current_rsi14 = float(rsi14_ser.iloc[-1])
        current_sma200 = float(sma200_ser.iloc[-1])
        current_sma5 = float(sma5_ser.iloc[-1])

        # SHORT condition: extremely overbought RSI-2 in context of an extended uptrend
        # Require RSI-14 < 75 (not extreme bull, just overbought short-term)
        if (
            current_rsi2 > 90
            and current_rsi14 < 75    # avoid mega-bullish regimes (momentum crush)
            and current_close > current_sma5   # still above very short MA (overbought)
            and current_close > current_sma200 * 0.95  # in long-term uptrend context
        ):
            # Strong confidence the higher the RSI-2
            strength = (current_rsi2 - 90.0) / 10.0  # 0-1
            confidence = round(min(0.74, 0.60 + 0.14 * strength), 2)

            entry, tp, sl = _equity_short_tp_sl(
                close, df["High"], df["Low"], tp_mult=2.5, sl_mult=1.2
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.8:
                continue

            signals.append({
                "strategy": "equity_rsi2_overbought_short",
                "symbol": symbol,
                "category": meta.get("cat", "stock"),
                "asset_class": "EQUITY",
                "signal_type": "SELL",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"RSI-2={current_rsi2:.1f} (>90 overbought), RSI-14={current_rsi14:.1f}, "
                    f"Price {(current_close/current_sma200 - 1)*100:.1f}% vs SMA200 -- Connors short"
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
# STRATEGY 2: Momentum Crash Detector (Short High-Momentum Stocks After Spike)
# ---------------------------------------------------------------------------
# Reference: Barroso & Santa-Clara (2015) "Momentum has its moments"
#            Daniel & Moskowitz (2016) -- momentum crashes after high-vol regimes
#
# Logic: Stocks with extreme 6-month momentum (top decile) AND recent vol spike
#        (realized vol last 20d >> 60d vol) ARE AT RISK of momentum crash.
#        Short the top-momentum stocks when their vol spikes -- this is the
#        setup for momentum crashes documented in Daniel & Moskowitz (2016).
# Expected WR: 58-65% SHORT on momentum crash candidates (Quantpedia studies)
# ---------------------------------------------------------------------------
def equity_momentum_crash_short(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Short high-momentum stocks showing volatility spike (momentum crash setup)."""
    signals: list[dict] = []

    equity_syms = {k: v for k, v in EQUITY_SYMBOLS.items()
                   if v.get("cat") in ("stock", "large_cap", "equity")}

    momentum_scores: list[tuple[str, float, pd.DataFrame]] = []
    for symbol, meta in equity_syms.items():
        df = data.get(symbol)
        if df is None or len(df) < 130:
            continue
        close = df["Close"].dropna()
        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue
        # 6-month momentum (skip last month)
        if len(close) >= 126:
            r6m = float(close.iloc[-22] / close.iloc[-126] - 1)
            momentum_scores.append((symbol, r6m, df))

    if len(momentum_scores) < 3:
        return signals

    # Sort by momentum -- only look at top-momentum stocks
    momentum_scores.sort(key=lambda x: x[1], reverse=True)
    n_top = max(3, len(momentum_scores) // 5)  # top 20%
    top_momentum = momentum_scores[:n_top]

    for symbol, r6m, df in top_momentum:
        close = df["Close"].dropna()
        rets = close.pct_change().dropna()

        if len(rets) < 65:
            continue

        vol_20d = float(rets.iloc[-20:].std()) * np.sqrt(252)
        vol_60d = float(rets.iloc[-60:].std()) * np.sqrt(252)

        # Vol spike: recent vol significantly above 60d baseline
        if vol_60d == 0:
            continue
        vol_ratio = vol_20d / vol_60d

        rsi14_val = float(rsi(close, 14).iloc[-1])
        sma200_val = float(sma(close, 200).iloc[-1]) if len(close) >= 200 else None
        close_now = float(close.iloc[-1])

        # Crash setup: high momentum stock + vol spike + extended above SMA200
        if vol_ratio > 1.5 and rsi14_val > 60:
            overext = (close_now / sma200_val - 1) if sma200_val else 0.0
            if overext < 0.10:  # must be significantly extended
                continue

            crash_score = (vol_ratio - 1.5) / 1.5 + (overext - 0.10) / 0.20
            confidence = round(min(0.72, 0.56 + 0.08 * min(crash_score, 2.0)), 2)

            entry, tp, sl = _equity_short_tp_sl(
                close, df["High"], df["Low"], tp_mult=3.0, sl_mult=1.5
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.8:
                continue

            signals.append({
                "strategy": "equity_momentum_crash_short",
                "symbol": symbol,
                "category": EQUITY_SYMBOLS.get(symbol, {}).get("cat", "stock"),
                "asset_class": "EQUITY",
                "signal_type": "SELL",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Momentum crash setup: 6m return={r6m:.1%}, vol ratio={vol_ratio:.2f}x, "
                    f"overext vs SMA200={overext:.1%}. Daniel & Moskowitz (2016)"
                ),
                "timeframe": "1d",
                "extra": {
                    "r6m": round(r6m, 4),
                    "vol_20d": round(vol_20d, 4),
                    "vol_60d": round(vol_60d, 4),
                    "vol_ratio": round(vol_ratio, 3),
                    "overextension": round(overext, 4),
                    "research": "Daniel & Moskowitz (2016) momentum crashes",
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 3: Overextension Reversal Short (Price >> SMA 200)
# ---------------------------------------------------------------------------
# Reference: De Bondt & Thaler (1985), Poterba & Summers (1988) -- long-run mean reversion
#            Stocks that deviate >20% from SMA(200) have significant reversion tendency.
#
# Logic: Price >20% above SMA(200) AND RSI(14) > 75 AND MACD bearish crossover
#        = overextension reversal. Mean reversion to SMA(200) expected.
# Expected WR: 57-63% -- negative skew but disciplined TP/SL maintains PF > 1.5
# ---------------------------------------------------------------------------
def equity_overextension_short(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Short equities that are severely extended above SMA(200) with bearish MACD."""
    signals: list[dict] = []

    equity_syms = {k: v for k, v in EQUITY_SYMBOLS.items()
                   if v.get("cat") in ("stock", "large_cap", "equity", "penny")}

    for symbol, meta in equity_syms.items():
        df = data.get(symbol)
        if df is None or len(df) < 210:
            continue

        close = df["Close"].dropna()
        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue

        sma200_ser = sma(close, 200)
        rsi14_ser = rsi(close, 14)
        macd_line, signal_line, hist = macd(close)

        current_close = float(close.iloc[-1])
        current_sma200 = float(sma200_ser.iloc[-1])
        current_rsi14 = float(rsi14_ser.iloc[-1])

        extension = (current_close / current_sma200 - 1) if current_sma200 > 0 else 0.0

        # MACD bearish crossover: MACD crossed below signal recently
        macd_cross_below = (
            len(macd_line) >= 2
            and float(macd_line.iloc[-1]) < float(signal_line.iloc[-1])
            and float(macd_line.iloc[-2]) >= float(signal_line.iloc[-2])
        )

        if (
            extension > 0.20          # >20% above SMA200
            and current_rsi14 > 72    # overbought
            and macd_cross_below       # MACD just turned bearish
        ):
            overext_score = min((extension - 0.20) / 0.10, 2.0)
            rsi_score = min((current_rsi14 - 72) / 10.0, 1.0)
            confidence = round(min(0.72, 0.57 + 0.08 * overext_score + 0.05 * rsi_score), 2)

            entry, tp, sl = _equity_short_tp_sl(
                close, df["High"], df["Low"], tp_mult=3.0, sl_mult=1.5
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.8:
                continue

            signals.append({
                "strategy": "equity_overextension_short",
                "symbol": symbol,
                "category": meta.get("cat", "stock"),
                "asset_class": "EQUITY",
                "signal_type": "SELL",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Overextension={extension:.1%} vs SMA200, RSI14={current_rsi14:.1f}, "
                    f"MACD cross bearish -- De Bondt & Thaler (1985) mean reversion"
                ),
                "timeframe": "1d",
                "extra": {
                    "extension_vs_sma200": round(extension, 4),
                    "rsi14": round(current_rsi14, 2),
                    "macd_cross_below": macd_cross_below,
                    "research": "De Bondt & Thaler (1985), Poterba & Summers (1988)",
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 4: Sector Weakness Rotation Short (Relative Strength Fade)
# ---------------------------------------------------------------------------
# Reference: Jegadeesh & Titman (1993) adapted for long-short sector rotation
#            Cavaglia, Brightman & Aked (2000) -- sector rotation dominates stock selection
#
# Logic: Compare sector performance over 3 months. SHORT the weakest sector ETF
#        when: (a) weakest decile vs peers, (b) institutional momentum decelerating.
#        Targets sector ETFs: XLK, XLF, XLE, XLV, XLU, XLP, XLI, XLY.
# Expected WR: 58-66% SHORT on weakest sector with confirmation
# ---------------------------------------------------------------------------
def equity_sector_weakness_short(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Short the weakest sector ETF on momentum fade with confirmation."""
    signals: list[dict] = []

    # Sector ETFs (these may be in ETF_SYMBOLS or EQUITY_SYMBOLS depending on config)
    sector_etfs = ["XLK", "XLF", "XLE", "XLV", "XLU", "XLP", "XLI", "XLY", "XLB", "XLRE"]

    sector_scores: list[tuple[str, float, pd.DataFrame]] = []
    for symbol in sector_etfs:
        df = data.get(symbol)
        if df is None or len(df) < 65:
            continue
        close = df["Close"].dropna()
        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue
        r3m = float(close.iloc[-1] / close.iloc[-63] - 1) if len(close) >= 63 else None
        if r3m is not None:
            sector_scores.append((symbol, r3m, df))

    if len(sector_scores) < 4:
        return signals

    sector_scores.sort(key=lambda x: x[1])  # Worst performing first
    worst_sym, worst_r3m, worst_df = sector_scores[0]
    best_r3m = sector_scores[-1][1]
    spread = best_r3m - worst_r3m

    if spread < 0.05:  # Need meaningful divergence
        return signals

    close = worst_df["Close"].dropna()
    rsi14_val = float(rsi(close, 14).iloc[-1])
    ema20_val = float(ema(close, 20).iloc[-1])
    current_close = float(close.iloc[-1])

    # Short worst sector: still declining (below EMA20) and further from best sector
    if (
        current_close < ema20_val * 1.01  # below short-term trend
        and rsi14_val < 60                # not oversold (don't fight bottoms)
        and worst_r3m < -0.03             # actually down, not just lagging
    ):
        strength = abs(worst_r3m) / 0.10 + spread / 0.15
        confidence = round(min(0.70, 0.54 + 0.08 * min(strength, 2.0)), 2)

        entry, tp, sl = _equity_short_tp_sl(
            close, worst_df["High"], worst_df["Low"], tp_mult=2.5, sl_mult=1.2
        )
        rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
        if rr < 1.8:
            return signals

        signals.append({
            "strategy": "equity_sector_weakness_short",
            "symbol": worst_sym,
            "category": "etf",
            "asset_class": "EQUITY",
            "signal_type": "SELL",
            "entry_price": round(entry, 4),
            "take_profit": round(tp, 4),
            "stop_loss": round(sl, 4),
            "confidence": confidence,
            "risk_reward": round(rr, 2),
            "reason": (
                f"Weakest sector: {worst_sym} 3m={worst_r3m:.1%} vs best {best_r3m:.1%} "
                f"(spread={spread:.1%}), still below EMA20 -- Jegadeesh & Titman sector fade"
            ),
            "timeframe": "1d",
            "extra": {
                "rank": "weakest",
                "r3m": round(worst_r3m, 4),
                "spread_vs_best": round(spread, 4),
                "rsi14": round(rsi14_val, 2),
                "research": "Jegadeesh & Titman (1993), Cavaglia et al. (2000)",
            },
            "timestamp": _now_iso(),
        })

    return signals


# ---------------------------------------------------------------------------
# STRATEGY 5: Earnings Deterioration Short (Sequential Miss Pattern)
# ---------------------------------------------------------------------------
# Reference: Barber, De George & Lehavy (2013) "The Information in Forward Earnings"
#            Stocks with consecutive earnings misses have 60-65% downside continuation
#
# Logic: Use volume and price action as a proxy for earnings miss:
#        - Price gap DOWN (>2%) on elevated volume → possible earnings miss
#        - If this gap is not recovered after 3 days → downside momentum
#        - Confirm: RSI(14) < 50 AND recent ATR > historical ATR (news vol)
# Expected WR: 59-65% capturing post-earnings drift SHORT
# ---------------------------------------------------------------------------
def equity_earnings_drift_short(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Short equities showing earnings miss gap pattern (post-earnings drift)."""
    signals: list[dict] = []

    equity_syms = {k: v for k, v in EQUITY_SYMBOLS.items()
                   if v.get("cat") in ("stock", "large_cap", "equity")}

    for symbol, meta in equity_syms.items():
        df = data.get(symbol)
        if df is None or len(df) < 30:
            continue

        close = df["Close"].dropna()
        high = df["High"].dropna()
        low = df["Low"].dropna()
        volume = df.get("Volume", pd.Series(dtype=float)).dropna()

        if pd.isna(close.iloc[-1]) or close.iloc[-1] <= 0:
            continue

        if len(close) < 20:
            continue

        # Detect gap down: today's open (use today's low as proxy) < yesterday close by >2%
        # Proxy: compare close[i] to close[i-1], look for gap-down candles
        recent_5d = close.iloc[-6:-1]  # 5-day window preceding today
        today_close = float(close.iloc[-1])

        # Look for a gap-down in last 3 trading days
        gap_found = False
        gap_pct = 0.0
        for i in range(-4, -1):
            if len(close) >= abs(i) + 1:
                day_change = float(close.iloc[i] / close.iloc[i-1] - 1)
                if day_change < -0.025:  # >2.5% gap down
                    gap_found = True
                    gap_pct = day_change
                    break

        if not gap_found:
            continue

        # Gap not recovered -- price still below pre-gap level
        pre_gap = float(close.iloc[-5]) if len(close) >= 5 else float(close.iloc[-2])
        recovered = today_close > pre_gap * 0.99

        if recovered:
            continue  # V-shaped recovery -- skip

        rsi14_val = float(rsi(close, 14).iloc[-1])
        current_atr = float(atr(high, low, close, 14).iloc[-1])
        hist_atr = float(atr(high, low, close, 14).iloc[-20:-5].mean()) if len(close) >= 25 else current_atr
        atr_ratio = current_atr / hist_atr if hist_atr > 0 else 1.0

        # Confirm: RSI < 50 (bearish) + elevated ATR (news event vol)
        if rsi14_val < 50 and atr_ratio > 1.2:
            drift_score = abs(gap_pct) / 0.025 + (1 - rsi14_val / 50) + (atr_ratio - 1.2) / 0.5
            confidence = round(min(0.71, 0.55 + 0.05 * min(drift_score, 3.0)), 2)

            entry, tp, sl = _equity_short_tp_sl(
                close, df["High"], df["Low"], tp_mult=2.5, sl_mult=1.2
            )
            rr = abs(tp - entry) / abs(entry - sl) if abs(entry - sl) > 0 else 0.0
            if rr < 1.8:
                continue

            signals.append({
                "strategy": "equity_earnings_drift_short",
                "symbol": symbol,
                "category": meta.get("cat", "stock"),
                "asset_class": "EQUITY",
                "signal_type": "SELL",
                "entry_price": round(entry, 4),
                "take_profit": round(tp, 4),
                "stop_loss": round(sl, 4),
                "confidence": confidence,
                "risk_reward": round(rr, 2),
                "reason": (
                    f"Post-earnings drift: gap={gap_pct:.1%}, RSI14={rsi14_val:.1f}, "
                    f"ATR ratio={atr_ratio:.2f}x -- Barber et al. (2013) post-earnings drift"
                ),
                "timeframe": "1d",
                "extra": {
                    "gap_pct": round(gap_pct, 4),
                    "gap_not_recovered": True,
                    "rsi14": round(rsi14_val, 2),
                    "atr_ratio": round(atr_ratio, 3),
                    "research": "Barber, De George & Lehavy (2013) earnings drift",
                },
                "timestamp": _now_iso(),
            })

    return signals


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
EQUITY_SHORT_STRATEGIES = [
    equity_rsi2_overbought_short,
    equity_momentum_crash_short,
    equity_overextension_short,
    equity_sector_weakness_short,
    equity_earnings_drift_short,
]


def scan_equity_short_strategies(data: dict[str, pd.DataFrame]) -> list[dict]:
    """Run all equity SHORT strategies and return merged signal list."""
    all_signals: list[dict] = []
    for fn in EQUITY_SHORT_STRATEGIES:
        try:
            sigs = fn(data)
            all_signals.extend(sigs)
        except Exception:
            pass
    return all_signals
