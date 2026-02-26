# -*- coding: utf-8 -*-
"""Mercury 2 — Risk engine: ATR-based TP/SL, cost filter, vol-targeted sizing."""

import logging
from .config import (
    CAPITAL, RISK_PER_TRADE, MIN_CONFIDENCE, MIN_EDGE_MULT,
    TP_ATR_MULT, SL_ATR_MULT, RSI_OB_LONG_BLOCK, round_trip_cost,
    TARGET_DAILY_PORT_VOL, VOL_RISK_FLOOR, VOL_RISK_CAP, KELLY_FRACTION,
)

log = logging.getLogger("mercury2.risk")


def vol_targeted_risk(
    atr_val: float, price: float, prob: float, fng: int,
    recent_wr: float = 0.60, avg_win_loss_ratio: float = 1.33,
) -> float:
    """Volatility-targeted, regime-aware position sizing.

    Replaces fixed 2% with dynamic risk that:
    1. Scales inversely with volatility (smaller in high-vol)
    2. Scales with edge (Kelly fraction of recent performance)
    3. Boosts in extreme fear (where our edge is strongest)
    4. Reduces in neutral/greedy markets (no proven edge)

    Returns risk fraction (0.005 to 0.04).
    """
    # ATR as fraction of price (daily vol proxy)
    atr_pct = atr_val / price if price > 0 else 0.03

    # --- Vol targeting: shrink size when vol spikes ---
    # Target 0.8% daily port vol -> scale inversely with current vol
    vol_scalar = TARGET_DAILY_PORT_VOL / max(atr_pct, 0.001)
    vol_scalar = max(0.5, min(vol_scalar, 2.0))  # bound 0.5x to 2.0x

    # --- Kelly fraction from recent performance ---
    if recent_wr > 0.50 and avg_win_loss_ratio > 0:
        kelly_raw = (recent_wr - (1 - recent_wr) / avg_win_loss_ratio)
        kelly = max(0.1, min(kelly_raw, 1.0)) * KELLY_FRACTION
    else:
        kelly = 0.25  # conservative default when no edge

    # --- Regime multiplier (F&G-driven) ---
    if fng < 15:
        regime_mult = 1.3   # extreme fear = our proven edge, size up
    elif fng < 25:
        regime_mult = 1.1   # fear zone, slight boost
    elif fng > 60:
        regime_mult = 0.6   # greed = no edge, reduce exposure
    else:
        regime_mult = 1.0   # neutral

    # --- Confidence scaling ---
    # Higher ensemble probability = more edge = slightly more size
    conf_mult = 1.0 + (prob - 0.55) * 2.0  # 0.55 -> 1.0x, 0.65 -> 1.2x
    conf_mult = max(0.8, min(conf_mult, 1.4))

    # --- Combine ---
    risk = RISK_PER_TRADE * vol_scalar * kelly * regime_mult * conf_mult

    # Clamp to floor/cap
    risk = max(VOL_RISK_FLOOR, min(risk, VOL_RISK_CAP))

    log.info(
        f"  vol_targeted_risk: atr_pct={atr_pct:.4f} vol_scalar={vol_scalar:.2f} "
        f"kelly={kelly:.2f} regime_mult={regime_mult:.1f} conf_mult={conf_mult:.2f} "
        f"-> risk={risk:.4f} (F&G={fng})"
    )
    return risk


def evaluate_signal(symbol: str, price: float, atr_val: float,
                    prob: float, rsi: float, sma_200: float,
                    above_200: int, fng: int, funding_z: float,
                    strategy: str = "ensemble") -> dict | None:
    """Apply all 5 risk guards and return a trade dict or None.

    Guards:
        1. Confidence >= MIN_CONFIDENCE (0.55, or 0.52 in extreme fear)
        2. Probability >= 2x total cost
        3. Trend: price > 200 SMA OR F&G < 20
        4. Funding z-score within +/-2
        5. RSI overbought block: no new LONGs when RSI >= 70
        6. ATR-edge > 2x cost

    Direction logic:
        - SHORT if RSI > 70 + price < 200 SMA (overbought reversal)
        - SHORT if F&G < 15 + price < 95% of 200 SMA (extreme fear continuation)
        - LONG otherwise (default / contrarian dip-buy)
    """
    total_cost = round_trip_cost(symbol)
    reasons_passed = []

    # ── Guard 1: Confidence ──
    effective_min_conf = 0.52 if fng < 20 else MIN_CONFIDENCE
    if prob < effective_min_conf:
        return None
    reasons_passed.append(f"conf={prob:.3f}>={effective_min_conf}(F&G={fng})")

    # ── Guard 2: Cost-adjusted edge ──
    cost_threshold = total_cost * MIN_EDGE_MULT
    if prob < cost_threshold:
        return None
    reasons_passed.append(f"edge={prob:.3f}>={cost_threshold:.4f}(2xcost)")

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
    reasons_passed.append(f"funding_z={funding_z:+.2f}(within+/-2)")

    # ── Guard 5: RSI overbought block ──
    # Block new LONGs when RSI >= 70 — price has already bounced.
    # Added Feb 26 2026 after 8 consecutive losses entering LONGs at RSI 74-92.
    # The F&G index is daily (stale) so it kept saying "extreme fear" even after
    # a full-day bounce. This guard catches intraday overbought conditions.
    if rsi >= RSI_OB_LONG_BLOCK:
        log.info(f"  [{symbol}] RSI overbought guard: RSI={rsi:.1f} >= {RSI_OB_LONG_BLOCK} — blocking new LONG")
        return None
    reasons_passed.append(f"RSI={rsi:.1f}<{RSI_OB_LONG_BLOCK}(not_overbought)")

    # ── Guard 6: ATR-edge ──
    atr_pct = atr_val / price if price > 0 else 0
    tp_atr_edge = TP_ATR_MULT * atr_pct
    if tp_atr_edge < total_cost * 2:
        return None
    reasons_passed.append(f"ATR_edge={tp_atr_edge:.4f}>={total_cost*2:.4f}")

    # ── Direction logic ──
    # Priority 1: Overbought reversal (RSI > 70 + below trend)
    if rsi > 70 and price < sma_200:
        direction = "SHORT"
        tp = round(price - TP_ATR_MULT * atr_val, 8)
        sl = round(price + SL_ATR_MULT * atr_val, 8)
        dir_reason = "RSI>70+price<200SMA->SHORT"
    # Priority 2: Extreme fear continuation (F&G < 15 + well below trend)
    elif fng < 15 and sma_200 > 0 and price < sma_200 * 0.95 and prob < 0.52:
        direction = "SHORT"
        tp = round(price - TP_ATR_MULT * atr_val, 8)
        sl = round(price + (SL_ATR_MULT + 0.5) * atr_val, 8)  # wider SL for contrarian short
        dir_reason = f"F&G={fng}<15+price<95%SMA200->SHORT"
    # Default: LONG (contrarian dip-buy or trend-following)
    else:
        direction = "LONG"
        tp = round(price + TP_ATR_MULT * atr_val, 8)
        sl = round(price - SL_ATR_MULT * atr_val, 8)
        dir_reason = "default_LONG"

    # ── TP/SL sanity guard ──
    # Ensure SL is always on the correct side of entry.
    # Can be violated if ATR is stale/zero or rounding pushes SL past entry.
    if direction == "LONG":
        if sl >= price:
            sl = round(price * 0.99, 8)  # clamp at least 1% below entry
            log.warning(f"  [{symbol}] SL sanity: LONG SL was >= entry, clamped to {sl}")
        if tp <= price:
            tp = round(price * 1.02, 8)  # clamp at least 2% above entry
            log.warning(f"  [{symbol}] TP sanity: LONG TP was <= entry, clamped to {tp}")
    else:  # SHORT
        if sl <= price:
            sl = round(price * 1.01, 8)  # clamp at least 1% above entry
            log.warning(f"  [{symbol}] SL sanity: SHORT SL was <= entry, clamped to {sl}")
        if tp >= price:
            tp = round(price * 0.98, 8)  # clamp at least 2% below entry
            log.warning(f"  [{symbol}] TP sanity: SHORT TP was <= entry, clamped to {tp}")

    # ── Position sizing (vol-targeted, replaces fixed 2%) ──
    dynamic_risk = vol_targeted_risk(atr_val, price, prob, fng)
    risk_amount = CAPITAL * dynamic_risk
    sl_dist = abs(price - sl)
    size = risk_amount / sl_dist if sl_dist > 0 else 0

    # ── R:R ratio ──
    tp_dist = abs(tp - price)
    rr = round(tp_dist / sl_dist, 2) if sl_dist > 0 else 0

    # ── Build fully documented pick reason ──
    pick_reason = (
        f"{strategy} {direction} signal | "
        f"Confidence (conf): {prob:.3f} (avg of 3 XGBoost: conservative/aggressive/balanced) | "
        f"Risk:Reward (R:R): {rr} (TP={tp:.8g}, SL={sl:.8g}) | "
        f"ATR (Average True Range, 14-period volatility): {atr_val:.8g} | "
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
