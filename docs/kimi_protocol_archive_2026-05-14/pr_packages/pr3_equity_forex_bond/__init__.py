"""
PR3: EQUITY + FOREX + BOND Package

Factor-based equity allocation, G10 carry trades, and yield curve strategies
integrated with updated gate configurations for post-bug recovery.

Asset Classes:
- Equity: Factor sleeves (Quality, Momentum, Value, Low-Vol, ML Overlay)
- Forex: G10 carry trade with regime filtering
- Bond: Yield curve steepener/flattener with duration-neutral positioning

Academic References:
- Piotroski (2000): F-Score for value investing
- Burnside et al. (2011): Carry trade puzzles
- Fuertes et al. (2010): Commodity term structure (PR4)

Version: 1.0.0
"""

from pathlib import Path

# Package root
PACKAGE_ROOT = Path(__file__).parent

__version__ = "1.0.0"
__all__ = [
    "equity_factor_sleeves",
    "forex_carry_sleeve",
    "bond_yield_curve",
    "equity_forex_bond_gates",
]