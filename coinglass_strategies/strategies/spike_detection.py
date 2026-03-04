"""S8: Spike Detection — event-driven sudden ratio change."""
from typing import Dict, List, Optional
from .base import Signal
from .. import config

def run(symbol: str, recent_rows: List[Dict], current_ratios: Dict) -> Optional[Signal]:
    if len(recent_rows) < 2:
        return None
    prev = recent_rows[-2] if len(recent_rows) >= 2 else recent_rows[-1]
    threshold_pct = config.SPIKE_THRESHOLD_PCT
    ratio_keys = [("global_ratio", "global", "Global"), ("top_trader_account_ratio", "top_trader_account", "Top-Trader Account"),
                  ("taker_ratio", "taker", "Taker"), ("top_trader_position_ratio", "top_trader_position", "Top-Trader Position")]
    best_spike = None
    best_pct = 0
    for db_col, cur_key, label in ratio_keys:
        prev_val = prev.get(db_col)
        cur_val = current_ratios.get(cur_key)
        if prev_val is None or cur_val is None or prev_val == 0:
            continue
        pct_change = abs(cur_val - float(prev_val)) / float(prev_val) * 100
        if pct_change > threshold_pct and pct_change > best_pct:
            best_pct = pct_change
            best_spike = (label, float(prev_val), cur_val, pct_change)
    if best_spike is None:
        return None
    label, prev_val, cur_val, pct = best_spike
    direction = "LONG" if cur_val > prev_val else "SHORT"
    conf = 0.50 + 0.05 * min(pct / 30.0, 3.0)
    conf = round(min(conf, 0.65), 3)
    return Signal(symbol=symbol, direction=direction, strategy="coinglass_spike_detector",
                  confidence=conf, reason=f"{label} spike: {prev_val:.3f}->{cur_val:.3f} ({pct:.1f}% change)",
                  ratios=current_ratios)
