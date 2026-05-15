"""
Inverse Alpha Engine Mutation — DNA reversal strategy.
Mechanic: flips LONG→SHORT, SHORT→LONG on alpha_engine base logic.
Precedent: 408-case inverse benchmark with 74.6% WR (see DNA_MUTATION_EXPANSION_DELIVERY.md)
"""

from typing import Optional
from dataclasses import dataclass

# Import base alpha engine — path depends on deployment location
ALPHA_IMPORT_FAILED = False
try:
    from alpha_engine.alpha_core import generate_signal as base_generate_signal
except ImportError:
    try:
        from strategies.alpha_engine_core import generate_signal as base_generate_signal
    except ImportError:
        ALPHA_IMPORT_FAILED = True
        base_generate_signal = None


@dataclass
class Signal:
    symbol: str
    direction: str  # "LONG" | "SHORT" | "NEUTRAL"
    confidence: float
    strategy: str = "alpha_engine_inverse"
    metadata: dict = None


def generate_signal(symbol: str, timeframe: str = "1h") -> Optional[Signal]:
    """
    Inverse mutation wrapper for alpha_engine.
    - Calls base signal generator
    - Flips explicit direction with 0.9 confidence multiplier (inversion adds uncertainty)
    - NEUTRAL passes through unchanged
    """
    if base_generate_signal is None:
        # Fallback stub for testing; in production codebase should be resolvable
        return None

    base = base_generate_signal(symbol, timeframe)
    if base is None:
        return None

    # Inverse direction
    if base.direction == "LONG":
        return Signal(
            symbol=symbol,
            direction="SHORT",
            confidence=base.confidence * 0.9,
            metadata={"base_signal": base.to_dict() if hasattr(base, 'to_dict') else str(base),
                      "mutation": "INVERSE"},
            strategy="alpha_engine_inverse",
        )
    elif base.direction == "SHORT":
        return Signal(
            symbol=symbol,
            direction="LONG",
            confidence=base.confidence * 0.9,
            metadata={"base_signal": base.to_dict() if hasattr(base, 'to_dict') else str(base),
                      "mutation": "INVERSE"},
            strategy="alpha_engine_inverse",
        )
    else:  # NEUTRAL or unknown
        return Signal(
            symbol=symbol,
            direction="NEUTRAL",
            confidence=base.confidence,
            metadata=base.metadata if hasattr(base, 'metadata') else {},
            strategy="alpha_engine_inverse",
        )


# ── Registry marker ─────────────────────────────────────────────────────────
MUTATION_REGISTRY = {
    "mutation_id": "alpha_engine_inverse",
    "base_strategy": "alpha_engine",
    "mutation_type": "INVERSE",
    "enabled": False,  # flip to True after forward test completes
    "forward_test_start": None,
    "forward_test_trades_required": 30,
    "min_forward_wr": 0.60,  # 60% threshold to graduate from test
    "confidence_dampener": 0.9,
    "notes": "Inverse of bleeding alpha_engine (base WR ~31%). 408-case inverse benchmark WR 74.6%.",
}
