"""
alpha_engine.alpha_core — thin Signal contract for mutation upstream code.
==========================================================================
PURPOSE
-------
Provide the API surface required by `mutations/inverse_alpha_engine.py`:

    from alpha_engine.alpha_core import generate_signal as base_generate_signal
    base = base_generate_signal(symbol, timeframe)  # -> Signal | None
    base.symbol, base.direction, base.confidence, base.metadata, base.to_dict()

WHY A STUB
----------
The `alpha_engine` label in this repo is a SOURCE TAG written into the pick
JSON by ~30+ generator modules (alligator_strategies.py, cbc_flip.py,
unlock_event_strategy.py, token_unlock_signals.py, strategy_mutations_v1.py,
etc.). There is NO single `alpha_engine.generate_signal()` callable that
unifies all of them — each generator owns its own signal-emission logic.

That means `inverse_alpha_engine.py` cannot meaningfully "flip the base
alpha_engine signal" without naming WHICH base generator. Until that
disambiguation lands (tracked as a P1 — needs a registry mapping
strategy_id -> generator entrypoint), this module is an HONEST STUB:

  * Importable (mutation code degrades gracefully via the `None` return)
  * Returns None always (no fabricated signals)
  * `Signal` dataclass matches the contract so future-you can swap in real
    logic without touching the mutation/inverse wrapper

DO NOT mark `MUTATION_REGISTRY["enabled"]=True` on inverse_alpha_engine until
this module is replaced with a real implementation.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Optional

_log = logging.getLogger("alpha_engine.alpha_core")
_warned_once = False  # one-shot warning so logs don't flood


@dataclass
class Signal:
    """
    Canonical Signal shape required by mutation wrappers.

    Fields:
        symbol:     trading symbol (e.g. "BTCUSDT", "CL=F", "AAPL")
        direction:  "LONG" | "SHORT" | "NEUTRAL"
        confidence: float in [0.0, 1.0]
        strategy:   originating strategy id (for attribution)
        metadata:   free-form (timeframe, drivers, base sub-strategy, etc.)
    """
    symbol: str
    direction: str
    confidence: float
    strategy: str = "alpha_engine"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# STUB: returns None until a unifying alpha-engine generator is wired in.
def generate_signal(
    symbol: str,
    timeframe: str = "1h",
    **kwargs,
) -> Optional[Signal]:
    """
    Unified `alpha_engine` signal entrypoint.

    Currently a stub — see module docstring. Always returns None so that
    `inverse_alpha_engine.generate_signal()` and any other caller degrade
    gracefully (no signal -> no inverse signal -> no trade).

    A real implementation would:
      1. Look up which sub-generator owns `symbol` (per the alpha_engine
         strategy registry, once it exists)
      2. Call that generator
      3. Normalize its output into the Signal dataclass above
    """
    global _warned_once
    if not _warned_once and not os.environ.get("ALPHA_CORE_SUPPRESS_WARN"):
        _log.warning(
            "alpha_engine.alpha_core.generate_signal is a STUB and always returns None. "
            "Mutation wrappers (inverse_alpha_engine, etc.) will produce no signals. "
            "Set ALPHA_CORE_SUPPRESS_WARN=1 to silence."
        )
        _warned_once = True
    return None


__all__ = ["Signal", "generate_signal"]
