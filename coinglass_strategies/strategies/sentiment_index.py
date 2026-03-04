"""S7: Composite Sentiment Index — weighted 4-ratio score."""
from typing import Dict, List, Optional
from .base import Signal
from .. import config

def _normalize(value: float, values: List[float]) -> float:
    if not values:
        return 0.5
    mn, mx = min(values), max(values)
    if mx == mn:
        return 0.5
    return (value - mn) / (mx - mn)

def run(symbol: str, recent_rows: List[Dict], current_ratios: Dict) -> Optional[Signal]:
    if len(recent_rows) < 5:
        return None
    hist = {"global": [], "top_trader_account": [], "taker": [], "top_trader_position": []}
    for row in recent_rows:
        for key, col in [("global", "global_ratio"), ("top_trader_account", "top_trader_account_ratio"),
                         ("taker", "taker_ratio"), ("top_trader_position", "top_trader_position_ratio")]:
            val = row.get(col)
            if val is not None:
                hist[key].append(float(val))
    cur = {"global": current_ratios.get("global"), "top_trader_account": current_ratios.get("top_trader_account"),
           "taker": current_ratios.get("taker"), "top_trader_position": current_ratios.get("top_trader_position")}
    if cur["global"] is None:
        return None
    weights = {"top_trader_account": 0.40, "taker": 0.30, "global": 0.20, "top_trader_position": 0.10}
    total_weight = 0
    index = 0
    for key, weight in weights.items():
        val = cur.get(key)
        if val is not None and hist.get(key):
            norm = _normalize(val, hist[key])
            index += norm * weight
            total_weight += weight
    if total_weight == 0:
        return None
    index /= total_weight
    long_thresh = config.SENTIMENT_LONG_THRESHOLD
    short_thresh = config.SENTIMENT_SHORT_THRESHOLD
    if short_thresh < index < long_thresh:
        return None
    direction = "LONG" if index >= long_thresh else "SHORT"
    conf = 0.55 + 0.10 * abs(index - 0.5)
    conf = round(min(conf, 0.70), 3)
    return Signal(symbol=symbol, direction=direction, strategy="coinglass_sentiment_composite",
                  confidence=conf, reason=f"Sentiment index={index:.3f} (threshold: long>{long_thresh}, short<{short_thresh})",
                  ratios=current_ratios)
