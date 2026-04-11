"""ATR-based risk manager utilities across asset classes."""

from __future__ import annotations

from dataclasses import dataclass

from audit_trail.tpsl_policy import (
    calculate_position_qty,
    round_to_increment,
    update_trailing_stop,
)


@dataclass(frozen=True)
class ATRRiskConfig:
    sl_mult: float
    tp_mult: float
    contract_multiplier: float = 1.0
    tick_size: float = 0.0


def multipliers_for_asset_class(asset_class: str) -> tuple[float, float]:
    """Baseline ATR multipliers aligned to best-practice guide."""
    ac = str(asset_class or "UNKNOWN").upper()
    mapping = {
        "CRYPTO": (2.0, 4.0),
        "FOREX": (1.25, 2.5),
        "EQUITY": (1.5, 3.0),
        "STOCK": (1.5, 3.0),
        "FUTURES": (1.5, 3.0),
        "MICRO_FUTURES": (1.5, 3.0),
        "COMMODITY": (1.5, 3.0),
        "OPTIONS": (1.0, 2.0),
    }
    return mapping.get(ac, (1.5, 2.5))


def apply_high_vol_adjustment(
    sl_mult: float,
    tp_mult: float,
    atr_value: float,
    atr_median_60: float,
    reduce_size_factor: float = 0.6,
) -> tuple[float, float, float]:
    """If ATR spikes > 2x median, widen stop modestly and reduce size."""
    if atr_median_60 > 0 and atr_value > 2.0 * atr_median_60:
        return sl_mult * 1.15, tp_mult * 0.95, reduce_size_factor
    return sl_mult, tp_mult, 1.0


def calculate_sl_tp(
    *,
    entry_price: float,
    atr_value: float,
    side: str,
    sl_mult: float,
    tp_mult: float,
    tick_size: float = 0.0,
) -> tuple[float, float]:
    side_u = str(side or "").upper()
    if side_u in ("LONG", "BUY"):
        sl = entry_price - (sl_mult * atr_value)
        tp = entry_price + (tp_mult * atr_value)
    else:
        sl = entry_price + (sl_mult * atr_value)
        tp = entry_price - (tp_mult * atr_value)
    if tick_size > 0:
        sl = round_to_increment(sl, tick_size)
        tp = round_to_increment(tp, tick_size)
    return sl, tp


def calculate_tp1(
    *,
    entry_price: float,
    atr_value: float,
    side: str,
    sl_mult: float,
    tick_size: float = 0.0,
) -> float:
    side_u = str(side or "").upper()
    if side_u in ("LONG", "BUY"):
        tp1 = entry_price + (sl_mult * atr_value)  # 1:1
    else:
        tp1 = entry_price - (sl_mult * atr_value)
    return round_to_increment(tp1, tick_size) if tick_size > 0 else tp1


def calculate_qty(
    *,
    equity: float,
    risk_pct: float,
    atr_value: float,
    sl_mult: float,
    contract_multiplier: float = 1.0,
    size_scale: float = 1.0,
) -> float:
    qty = calculate_position_qty(
        equity=equity,
        risk_pct=risk_pct,
        atr_value=atr_value,
        sl_multiplier=sl_mult,
        contract_multiplier=contract_multiplier,
    )
    return qty * max(0.0, size_scale)


def trailing_stop(
    *,
    side: str,
    current_price: float,
    prior_stop: float,
    atr_value: float,
    sl_mult: float,
    tick_size: float = 0.0,
) -> float:
    out = update_trailing_stop(
        side=side,
        current_price=current_price,
        prior_stop=prior_stop,
        atr_value=atr_value,
        sl_multiplier=sl_mult,
    )
    return round_to_increment(out, tick_size) if tick_size > 0 else out


def adjust_sl_multiplier_from_recent_trades(
    base_sl_mult: float,
    recent_trades: list[dict],
    *,
    lookback: int = 20,
    early_stop_threshold: int = 5,
    bump: float = 0.2,
    max_sl_mult: float = 4.0,
) -> tuple[float, int]:
    """Increase SL ATR multiplier when early volatility stopouts are frequent.

    Rule implemented from strategy self-diagnostic:
    - Inspect last `lookback` trades
    - If early stop-outs due to volatility exceed threshold, increase SL multiplier
    """
    if base_sl_mult <= 0:
        return base_sl_mult, 0
    window = recent_trades[-lookback:] if recent_trades else []
    early_count = 0
    for t in window:
        if not isinstance(t, dict):
            continue
        if bool(t.get("stopped_early", False)):
            early_count += 1
            continue
        reason = str(t.get("exit_reason", "") or t.get("stop_reason", "")).lower()
        if "volatility" in reason and "stop" in reason:
            early_count += 1
            continue
        tag = str(t.get("event_tag", "")).lower()
        if tag in {"early_stop", "volatility_spike_stop"}:
            early_count += 1
    if early_count > early_stop_threshold:
        return min(base_sl_mult + bump, max_sl_mult), early_count
    return base_sl_mult, early_count
