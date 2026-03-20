# -*- coding: utf-8 -*-
"""Mercury 2 — Risk engine: ATR-based TP/SL, cost filter, position sizing."""

import logging
from .config import (
    CAPITAL, RISK_PER_TRADE, MIN_CONFIDENCE, MIN_EDGE_MULT,
    MIN_RR, SYMBOL_BLACKLIST, round_trip_cost,
)

log = logging.getLogger("mercury2.risk")


def evaluate_signal(symbol: str, price: float, atr_val: float,
                    prob: float, rsi: float, sma_200: float,
                    above_200: int, fng: int, funding_z: float,
                    strategy: str = "ensemble",
                    atr_avg_30: float = 0.0) -> dict | None:
    """Apply all risk guards and return a trade dict or None.

    Guards:
        0. Symbol blacklist (0% WR symbols excluded)
        1. Confidence ≥ MIN_CONFIDENCE (0.55, no fear discount)
        2. Probability ≥ 2× total cost
        3. Trend: price > 200 SMA OR F&G < 20
        4. Funding z-score within ±2
        5. ATR-edge > 2× cost
        6. Minimum R:R ≥ MIN_RR (from config)
        7. High-ATR guard: reduce size 50% when ATR > 1.5× avg

    Returns:
        Trade dict with symbol, direction, entry, tp, sl, size, confidence,
        pick_reason (fully documented), or None if filtered.
    """
    # ── Guard 0: Symbol blacklist ──
    if symbol in SYMBOL_BLACKLIST:
        log.info("BLOCKED %s — in SYMBOL_BLACKLIST (0%% WR)", symbol)
        return None

    total_cost = round_trip_cost(symbol)
    reasons_passed = []
    reasons_failed = []

    # ── Guard 1: Confidence ──
    # FIX: removed fear-based discount to 0.52 — was letting bad trades through
    # in extreme fear. Keep MIN_CONFIDENCE=0.55 unconditionally.
    if prob < MIN_CONFIDENCE:
        return None
    reasons_passed.append(f"conf={prob:.3f}≥{MIN_CONFIDENCE}(F&G={fng})")

    # ── Guard 2: Cost-adjusted edge ──
    cost_threshold = total_cost * MIN_EDGE_MULT
    if prob < cost_threshold:
        return None
    reasons_passed.append(f"edge={prob:.3f}≥{cost_threshold:.4f}(2×cost)")

    # ── Guard 3: Trend / Fear-Greed ──
    # Accept if: bullish trend (price > 200 SMA) OR extreme fear (F&G < 20)
    # Reject if: bearish trend (below 200 SMA) AND greedy market (F&G >= 80)
    trend_ok = above_200 == 1
    fear_ok = fng < 20
    bearish_and_greedy = (above_200 == 0) and (fng >= 80)
    if bearish_and_greedy and not fear_ok:
        return None
    if not (trend_ok or fear_ok):
        return None
    if trend_ok:
        reasons_passed.append("trend=above_200SMA")
    if fear_ok:
        reasons_passed.append(f"F&G={fng}<20(extreme_fear)")

    # ── Guard 4: Funding z-score ──
    if abs(funding_z) > 2.0:
        return None
    reasons_passed.append(f"funding_z={funding_z:+.2f}(within±2)")

    # ── Guard 5: ATR-edge ──
    atr_pct = atr_val / price if price > 0 else 0
    if 3 * atr_pct < total_cost * 2:
        return None
    reasons_passed.append(f"ATR_edge={3*atr_pct:.4f}≥{total_cost*2:.4f}")

    # ── Guard 8: RSI overbought guard ──
    # Audit found: LONGs with RSI >= 70 had 3.8% WR vs 90% WR when blocked.
    # Block LONG entries when RSI signals overbought conditions.
    if rsi >= 70:
        log.info("BLOCKED %s — RSI=%.1f >= 70 (overbought guard)", symbol, rsi)
        return None
    reasons_passed.append(f"RSI={rsi:.1f}<70(not_overbought)")

    # ── Direction + TP/SL construction ──
    # Align TP/SL with MIN_RR so the gate is meaningful and not
    # accidentally impossible when config is tightened.
    sl_atr_mult = 2.0
    tp_atr_mult = max(3.0, sl_atr_mult * float(MIN_RR))

    # ── Direction: Short overlay ──
    # FIX: lowered RSI threshold from 70→65 so shorts can actually fire
    if rsi > 65 and price < sma_200:
        direction = "SHORT"
        tp = round(price - tp_atr_mult * atr_val, 8)
        sl = round(price + sl_atr_mult * atr_val, 8)
        dir_reason = "RSI>65+price<200SMA→SHORT"
    else:
        direction = "LONG"
        tp = round(price + tp_atr_mult * atr_val, 8)
        sl = round(price - sl_atr_mult * atr_val, 8)
        dir_reason = "default_LONG"

    # ── Position sizing ──
    risk_amount = CAPITAL * RISK_PER_TRADE
    sl_dist = abs(price - sl)
    size = risk_amount / sl_dist if sl_dist > 0 else 0

    # ── R:R ratio ──
    tp_dist = abs(tp - price)
    rr = round(tp_dist / sl_dist, 2) if sl_dist > 0 else 0

    # ── Guard 6: Minimum R:R gate ──
    if rr < MIN_RR:
        log.info("BLOCKED %s — R:R=%.2f < MIN_RR=%.1f", symbol, rr, MIN_RR)
        return None
    reasons_passed.append(f"TP/SL_atr={tp_atr_mult:.2f}/{sl_atr_mult:.2f}")
    reasons_passed.append(f"R:R={rr}≥{MIN_RR}")

    # ── Guard 7: High-ATR volatility guard ──
    # If current ATR > 1.5× the 30-bar average ATR, cut position size by 50%
    # to avoid getting stopped out by volatile wicks
    high_atr_flag = False
    if atr_avg_30 > 0 and atr_val > 1.5 * atr_avg_30:
        size = size * 0.5
        high_atr_flag = True
        reasons_passed.append(f"high_ATR_guard(ATR={atr_val:.6f}>{1.5*atr_avg_30:.6f})→size_halved")

    # ── Build fully documented pick reason ──
    # Abbreviation legend:
    # conf = ensemble confidence (avg probability from 3 XGBoost classifiers)
    # F&G = Fear & Greed Index (0-100, <20 = extreme fear)
    # ATR = Average True Range (14-period, measures volatility)
    # SMA = Simple Moving Average (200-period trend indicator)
    # RSI = Relative Strength Index (14-period momentum oscillator)
    # R:R = Risk-to-Reward ratio (TP distance / SL distance)
    # funding_z = Funding rate z-score (standard deviations from 48h mean)
    pick_reason = (
        f"{strategy} {direction} signal | "
        f"Confidence (conf): {prob:.3f} (avg of 3 XGBoost: conservative/aggressive/balanced) | "
        f"Risk:Reward (R:R): {rr} (TP={tp:.4f}, SL={sl:.4f}) | "
        f"ATR (Average True Range, 14-period volatility): {atr_val:.6f} | "
        f"RSI (Relative Strength Index, 14-period): {rsi:.1f} | "
        f"F&G (Fear & Greed Index, 0=extreme fear, 100=extreme greed): {fng} | "
        f"Funding z-score (std devs from 48h mean): {funding_z:+.2f} | "
        f"Trend: {'above' if above_200 else 'below'} 200-SMA (Simple Moving Average) | "
        f"Direction logic: {dir_reason} | "
        f"Guards passed: {', '.join(reasons_passed)} | "
        f"Cost (round-trip fee+slippage): {total_cost:.4f}"
    )

    return {
        "symbol": symbol,
        "direction": direction,
        "signal_type": "BUY" if direction == "LONG" else "SELL",
        "entry_price": price,
        "take_profit": tp,
        "stop_loss": sl,
        "size": round(size, 4),
        "confidence": round(prob, 4),
        "risk_reward": rr,
        "atr": round(atr_val, 8),
        "rsi_14": round(rsi, 2),
        "fng": fng,
        "funding_z": round(funding_z, 4),
        "above_200": above_200,
        "strategy": strategy,
        "pick_reason": pick_reason,
    }
