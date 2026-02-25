# -*- coding: utf-8 -*-
"""Mercury 2 — Risk engine: ATR-based TP/SL, cost filter, position sizing."""

import logging
from .config import (
    CAPITAL, RISK_PER_TRADE, MIN_CONFIDENCE, MIN_EDGE_MULT,
    round_trip_cost,
)

log = logging.getLogger("mercury2.risk")


def evaluate_signal(symbol: str, price: float, atr_val: float,
                    prob: float, rsi: float, sma_200: float,
                    above_200: int, fng: int, funding_z: float,
                    strategy: str = "ensemble") -> dict | None:
    """Apply all 5 risk guards and return a trade dict or None.

    Guards:
        1. Confidence ≥ MIN_CONFIDENCE (0.55)
        2. Probability ≥ 2× total cost
        3. Trend: price > 200 SMA OR F&G < 20
        4. Funding z-score within ±2
        5. ATR-edge > 2× cost

    Returns:
        Trade dict with symbol, direction, entry, tp, sl, size, confidence,
        pick_reason (fully documented), or None if filtered.
    """
    total_cost = round_trip_cost(symbol)
    reasons_passed = []
    reasons_failed = []

    # ── Guard 1: Confidence ──
    # In extreme fear (F&G < 20), lower threshold: model hasn't seen enough
    # bear market data, so we rely more on the short overlay + ATR edge
    effective_min_conf = 0.52 if fng < 20 else MIN_CONFIDENCE
    if prob < effective_min_conf:
        return None
    reasons_passed.append(f"conf={prob:.3f}≥{effective_min_conf}(F&G={fng})")

    # ── Guard 2: Cost-adjusted edge ──
    cost_threshold = total_cost * MIN_EDGE_MULT
    if prob < cost_threshold:
        return None
    reasons_passed.append(f"edge={prob:.3f}≥{cost_threshold:.4f}(2×cost)")

    # ── Guard 3: Trend / Fear-Greed ──
    trend_ok = above_200 == 1
    fear_ok = fng < 20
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

    # ── Direction: Short overlay ──
    if rsi > 70 and price < sma_200:
        direction = "SHORT"
        tp = round(price - 3 * atr_val, 8)
        sl = round(price + 2 * atr_val, 8)
        dir_reason = "RSI>70+price<200SMA→SHORT"
    else:
        direction = "LONG"
        tp = round(price + 3 * atr_val, 8)
        sl = round(price - 2 * atr_val, 8)
        dir_reason = "default_LONG"

    # ── Position sizing ──
    risk_amount = CAPITAL * RISK_PER_TRADE
    sl_dist = abs(price - sl)
    size = risk_amount / sl_dist if sl_dist > 0 else 0

    # ── R:R ratio ──
    tp_dist = abs(tp - price)
    rr = round(tp_dist / sl_dist, 2) if sl_dist > 0 else 0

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
