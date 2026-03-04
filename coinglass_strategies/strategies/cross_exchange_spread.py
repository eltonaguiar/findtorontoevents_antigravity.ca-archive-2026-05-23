"""S4: Cross-Exchange Spread — divergence between exchanges."""
from typing import Dict, Optional
from .base import Signal
from .. import config
from ..data_fetcher import fetch_binance, fetch_okx

def run(symbol: str, **kwargs) -> Optional[Signal]:
    binance_ratios = fetch_binance(symbol)
    okx_ratios = fetch_okx(symbol)
    b_global = binance_ratios.get("global")
    o_global = okx_ratios.get("global")
    if b_global is None or o_global is None:
        return None
    spread = b_global - o_global
    if abs(spread) < config.CROSS_EXCHANGE_SPREAD_MIN:
        return None
    direction = "LONG" if b_global > 1 else "SHORT"
    conf = 0.50 + 0.05 * min(abs(spread) / 0.2, 2.0)
    conf = round(min(conf, 0.60), 3)
    return Signal(symbol=symbol, direction=direction, strategy="coinglass_exchange_spread",
                  confidence=conf, reason=f"Binance={b_global:.3f} vs OKX={o_global:.3f} (spread={spread:.3f})",
                  ratios={"binance": binance_ratios, "okx": okx_ratios})
