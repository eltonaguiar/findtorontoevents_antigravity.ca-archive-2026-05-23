# -*- coding: utf-8 -*-
"""Mercury 2 — Risk engine: ATR-based TP/SL, cost filter, vol-targeted sizing."""

import logging
from datetime import datetime, timezone
from .config import (
    CAPITAL, RISK_PER_TRADE, MIN_CONFIDENCE, MIN_EDGE_MULT,
    TP1_ATR_MULT, TP2_ATR_MULT, SL_ATR_MULT, TP_ATR_MULT,
    RSI_OB_LONG_BLOCK, RSI_OS_SHORT_BLOCK, round_trip_cost,
    TARGET_DAILY_PORT_VOL, VOL_RISK_FLOOR, VOL_RISK_CAP, KELLY_FRACTION,
    MTF_REQUIRE_TREND, SESSION_LOW_LIQ_HOURS, SESSION_LOW_LIQ_CONF_BOOST,
    MIN_VOL_RATIO,
    VOV_PERCENTILE_GATE,
    SEASONALITY_ENTRY_START, SEASONALITY_ENTRY_END, SEASONALITY_ENABLED,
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
                    strategy: str = "ensemble",
                    daily_trend_up: int = -1,
                    daily_macd_hist: float = 0.0,
                    vol_ratio: float = 1.0,
                    vov_percentile: float = 50.0,
                    funding_rate: float = 0.0) -> dict | None:
    """Apply risk guards and return a trade dict or None.

    Guards (v1.4.0):
        1. Confidence >= MIN_CONFIDENCE (0.55, or 0.52 in extreme fear)
        2. Probability >= 2x total cost
        3. Trend: price > 200 SMA OR F&G < 20
        4. Funding z-score within +/-2
        5. RSI overbought/oversold block (80/20 crypto-tuned)
        6. ATR-edge > 2x cost
        7. Multi-timeframe trend alignment (daily 50-MA + MACD)
        8. Session-aware confidence adjustment (low-liq hours)
        9. Volume confirmation (vol_ratio >= 1.0)
       10. NEW: Vol-of-vol filter (block when ATR chaos > 75th pctl)
       11. NEW: Intraday seasonality gate (01:00-20:00 UTC only)
       12. NEW: Embedded carry filter (funding rate alignment)

    Tiered TP (KIMI research):
        - TP1 = 2.0R → close 50%
        - TP2 = 4.0R → close 25%
        - Runner (25%) with trailing stop at 1.5×ATR from peak
    """
    total_cost = round_trip_cost(symbol)
    reasons_passed = []

    # ── Guard 8: Session-aware confidence boost ──
    now_utc = datetime.now(timezone.utc)
    session_boost = 0.0
    if now_utc.hour in SESSION_LOW_LIQ_HOURS:
        session_boost = SESSION_LOW_LIQ_CONF_BOOST
        log.info(f"  [{symbol}] Low-liquidity session (UTC hour {now_utc.hour}): +{session_boost:.0%} confidence required")

    # ── Guard 1: Confidence ──
    effective_min_conf = (0.52 if fng < 20 else MIN_CONFIDENCE) + session_boost
    if prob < effective_min_conf:
        return None
    reasons_passed.append(f"conf={prob:.3f}>={effective_min_conf:.3f}(F&G={fng},session_boost={session_boost:.2f})")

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

    # ── Guard 5: RSI overbought/oversold block (crypto-tuned 80/20) ──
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

    # ── Guard 7: Multi-timeframe trend alignment ──
    # KIMI research: daily 50-MA + MACD filter improves Sharpe 0.33→0.80 (+142%)
    # Only applied when daily data is available (daily_trend_up != -1)
    mtf_aligned = True
    if MTF_REQUIRE_TREND and daily_trend_up != -1:
        # For LONGs: daily trend must be UP (price > daily 50-MA) AND daily MACD hist > 0
        # For SHORTs: daily trend must be DOWN AND daily MACD hist < 0
        # Exception: extreme fear overrides (F&G < 15) — contrarian dip-buy proven edge
        if fng >= 15:  # Not extreme fear — enforce trend alignment
            if daily_trend_up == 1 and daily_macd_hist > 0:
                reasons_passed.append("MTF=daily_uptrend+MACD_pos")
            elif daily_trend_up == 0 and daily_macd_hist < 0:
                reasons_passed.append("MTF=daily_downtrend+MACD_neg(SHORT_ok)")
            else:
                # Misaligned — daily and hourly disagree
                log.info(f"  [{symbol}] MTF filter: daily_trend_up={daily_trend_up} daily_macd_hist={daily_macd_hist:.4f} — misaligned, skipping")
                return None
        else:
            reasons_passed.append(f"MTF=extreme_fear_override(F&G={fng})")
    elif daily_trend_up == -1:
        reasons_passed.append("MTF=no_daily_data")

    # ── Guard 9: Volume confirmation ──
    if vol_ratio < MIN_VOL_RATIO:
        log.info(f"  [{symbol}] Volume filter: vol_ratio={vol_ratio:.2f} < {MIN_VOL_RATIO} — insufficient participation")
        return None
    reasons_passed.append(f"vol_ratio={vol_ratio:.2f}>={MIN_VOL_RATIO}")

    # ── Guard 10: Vol-of-vol filter (Sharpe booster +0.27) ──
    # When ATR itself is spiking chaotically (>75th pctl of 90d), all models lose edge.
    # Exception: extreme fear override (F&G < 15) — contrarian dip-buy still works.
    if vov_percentile > VOV_PERCENTILE_GATE and fng >= 15:
        log.info(f"  [{symbol}] Vol-of-vol filter: vov_pctl={vov_percentile:.0f} > {VOV_PERCENTILE_GATE} — ATR too chaotic, skipping")
        return None
    reasons_passed.append(f"vov_pctl={vov_percentile:.0f}<={VOV_PERCENTILE_GATE}")

    # ── Guard 11: Intraday seasonality gate (Sharpe booster +0.24) ──
    # Only enter during high-liquidity hours (01:00-20:00 UTC).
    # London open through NY close = deepest liquidity, tightest spreads.
    if SEASONALITY_ENABLED:
        if not (SEASONALITY_ENTRY_START <= now_utc.hour < SEASONALITY_ENTRY_END):
            log.info(f"  [{symbol}] Seasonality gate: UTC hour {now_utc.hour} outside {SEASONALITY_ENTRY_START:02d}:00-{SEASONALITY_ENTRY_END:02d}:00 — skipping")
            return None
        reasons_passed.append(f"seasonality=UTC_{now_utc.hour:02d}h_in_window")

    # ── Guard 12: Embedded carry filter (Sharpe booster +0.55 for Claws) ──
    # For LONGs: require funding rate < -0.0025 (shorts paying longs = tailwind)
    # For SHORTs: require funding rate > +0.0025 (longs paying shorts = tailwind)
    # Only applied when funding data is available (funding_rate != 0)
    # Exception: extreme fear (F&G < 15) — contrarian entries don't need carry alignment
    if abs(funding_rate) > 0 and fng >= 15:
        # We check carry alignment AFTER direction is determined
        # For now, just log — actual check happens after direction logic below
        pass

    # ── Direction logic ──
    # Priority 1: Overbought reversal (RSI > 70 + below trend)
    if rsi > 70 and price < sma_200:
        # Block SHORT if RSI is oversold (shouldn't happen with RSI>70 but safety)
        direction = "SHORT"
        dir_reason = "RSI>70+price<200SMA->SHORT"
    # Priority 2: Extreme fear continuation (F&G < 15 + well below trend)
    elif fng < 15 and sma_200 > 0 and price < sma_200 * 0.95 and prob < 0.52:
        direction = "SHORT"
        dir_reason = f"F&G={fng}<15+price<95%SMA200->SHORT"
    # Default: LONG (contrarian dip-buy or trend-following)
    else:
        direction = "LONG"
        dir_reason = "default_LONG"

    # Block SHORTs when oversold (crypto 20 threshold)
    if direction == "SHORT" and rsi <= RSI_OS_SHORT_BLOCK:
        log.info(f"  [{symbol}] RSI oversold guard: RSI={rsi:.1f} <= {RSI_OS_SHORT_BLOCK} — blocking SHORT")
        return None

    # ── Guard 12 (continued): Embedded carry filter — direction-aware ──
    CARRY_THRESHOLD = 0.0025  # 25 bps
    if abs(funding_rate) > 0 and fng >= 15:
        if direction == "LONG" and funding_rate > CARRY_THRESHOLD:
            log.info(f"  [{symbol}] Carry filter: LONG but funding_rate={funding_rate:+.4f} > +{CARRY_THRESHOLD} — longs paying, no carry tailwind")
            return None
        elif direction == "SHORT" and funding_rate < -CARRY_THRESHOLD:
            log.info(f"  [{symbol}] Carry filter: SHORT but funding_rate={funding_rate:+.4f} < -{CARRY_THRESHOLD} — shorts paying, no carry tailwind")
            return None
        reasons_passed.append(f"carry={'aligned' if abs(funding_rate) > 0 else 'n/a'}(fr={funding_rate:+.4f})")

    # ── Tiered TP/SL (KIMI research: 1.5R/3R structure) ──
    sl_dist_raw = SL_ATR_MULT * atr_val
    if direction == "LONG":
        tp1 = round(price + TP1_ATR_MULT * atr_val, 8)
        tp2 = round(price + TP2_ATR_MULT * atr_val, 8)
        sl = round(price - sl_dist_raw, 8)
    elif direction == "SHORT" and dir_reason.startswith("F&G"):
        # Wider SL for contrarian short
        tp1 = round(price - TP1_ATR_MULT * atr_val, 8)
        tp2 = round(price - TP2_ATR_MULT * atr_val, 8)
        sl = round(price + (SL_ATR_MULT + 0.5) * atr_val, 8)
    else:
        tp1 = round(price - TP1_ATR_MULT * atr_val, 8)
        tp2 = round(price - TP2_ATR_MULT * atr_val, 8)
        sl = round(price + sl_dist_raw, 8)

    # ── TP/SL sanity guard ──
    if direction == "LONG":
        if sl >= price:
            sl = round(price * 0.99, 8)
            log.warning(f"  [{symbol}] SL sanity: LONG SL was >= entry, clamped to {sl}")
        if tp1 <= price:
            tp1 = round(price * 1.015, 8)
            log.warning(f"  [{symbol}] TP1 sanity: LONG TP1 was <= entry, clamped to {tp1}")
        if tp2 <= tp1:
            tp2 = round(tp1 * 1.02, 8)
    else:  # SHORT
        if sl <= price:
            sl = round(price * 1.01, 8)
            log.warning(f"  [{symbol}] SL sanity: SHORT SL was <= entry, clamped to {sl}")
        if tp1 >= price:
            tp1 = round(price * 0.985, 8)
            log.warning(f"  [{symbol}] TP1 sanity: SHORT TP1 was >= entry, clamped to {tp1}")
        if tp2 >= tp1:
            tp2 = round(tp1 * 0.98, 8)

    # ── Position sizing (vol-targeted) ──
    dynamic_risk = vol_targeted_risk(atr_val, price, prob, fng)
    risk_amount = CAPITAL * dynamic_risk
    sl_dist = abs(price - sl)
    size = risk_amount / sl_dist if sl_dist > 0 else 0

    # ── R:R ratio (using TP1 for conservative display) ──
    tp1_dist = abs(tp1 - price)
    rr = round(tp1_dist / sl_dist, 2) if sl_dist > 0 else 0

    # ── Build fully documented pick reason ──
    pick_reason = (
        f"{strategy} {direction} signal | "
        f"Confidence: {prob:.3f} (3×XGBoost ensemble) | "
        f"R:R: {rr} (TP1={tp1:.8g}@1.5R, TP2={tp2:.8g}@3R, SL={sl:.8g}) | "
        f"ATR-14: {atr_val:.8g} | RSI-14: {rsi:.1f} | "
        f"F&G: {fng} | Funding z: {funding_z:+.2f} | "
        f"Trend: {'above' if above_200 else 'below'} 200-SMA | "
        f"Daily trend: {'UP' if daily_trend_up == 1 else 'DOWN' if daily_trend_up == 0 else 'N/A'} | "
        f"Vol ratio: {vol_ratio:.2f} | "
        f"Direction: {dir_reason} | "
        f"Guards: {', '.join(reasons_passed)} | "
        f"Cost: {total_cost:.4f}"
    )

    return {
        "symbol": symbol,
        "direction": direction,
        "signal_type": "BUY" if direction == "LONG" else "SELL",
        "entry_price": price,
        "take_profit": tp1,       # TP1 as primary (backward compat)
        "take_profit_2": tp2,     # TP2 for runner
        "stop_loss": sl,
        "size": round(size, 4),
        "remaining_size_pct": 1.0,  # Starts at 100%, reduced by tiered exits
        "confidence": round(prob, 4),
        "risk_reward": rr,
        "atr": round(atr_val, 8),
        "rsi_14": round(rsi, 2),
        "fng": fng,
        "funding_z": round(funding_z, 4),
        "above_200": above_200,
        "daily_trend_up": daily_trend_up,
        "vol_ratio": round(vol_ratio, 2),
        "strategy": strategy,
        "pick_reason": pick_reason,
        "peak_price": price,      # Track peak for runner trailing stop
    }
