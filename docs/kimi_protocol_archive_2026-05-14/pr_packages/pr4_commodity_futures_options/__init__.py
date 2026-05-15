"""
PR4: COMMODITY + FUTURES + OPTIONS + CEF Package

Triple-screen commodity momentum, futures accumulation with CFTC COT,
defined-risk options strategies, and closed-end fund NAV discount mean reversion.

Asset Classes:
- Commodity: Triple-screen replacement (momentum + term structure + volatility)
- Futures: Accumulation mode (scoreFloor 25, fwdWR 40%) with roll yield overlay
- Options: Defined-risk only (credit spreads, iron condors) — NO naked options
- CEF: NAV discount mean reversion (17.3% annual, Sharpe 1.86)

Academic References:
- Fuertes et al. (2010): "Commodity Strategies," JBF 34:274-285
- CUNY working paper: CEF NAV discount mean reversion

Version: 1.0.0
"""

from pathlib import Path

PACKAGE_ROOT = Path(__file__).parent

__version__ = "1.0.0"
__all__ = [
    "commodity_triple_screen",
    "futures_accumulation",
    "options_defined_risk",
    "cef_nav_strategy",
]