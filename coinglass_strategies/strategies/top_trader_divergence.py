"""S2: Top-Trader Divergence — whale lead signal."""
from typing import Dict, List, Optional
from .base import Signal
from .. import config

def run(symbol: str, recent_rows: List[Dict], current_ratios: Dict) -> Optional[Signal]:
    top = current_ratios.get("top_trader_account")
    glob = current_ratios.get("global")
    if top is None or glob is None:
        return None
    top_side = 1 if top > 1 else -1
    glob_side = 1 if glob > 1 else -1
    diff = abs(top - glob)
    if top_side == glob_side or diff < config.WHALE_DIVERGENCE_MIN_DIFF:
        return None
    direction = "LONG" if top > 1 else "SHORT"
    conf = 0.60 + 0.10 * min(diff / 0.3, 2.0)
    conf = round(min(conf, 0.80), 3)
    return Signal(symbol=symbol, direction=direction, strategy="coinglass_whale_divergence",
                  confidence=conf, reason=f"Top-trader={top:.3f} vs Global={glob:.3f} (diff={diff:.3f}), following whales",
                  ratios=current_ratios)
