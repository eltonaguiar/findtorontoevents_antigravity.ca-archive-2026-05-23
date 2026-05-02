"""
Liquidity-Adjusted Cost Model — Slippage Scales with Order Size / ADV.

Mercury Feedback Enhancement:
Current transaction_cost_model.py uses flat assumptions. Reality:
a $50K order on a meme coin with $200K daily volume = 2-5% slippage,
not the 0.3% assumed for "CRYPTO_MEME".

Key insight: slippage = f(order_size, avg_daily_volume), not a constant.

Usage:
    from audit_trail.liquidity_adjusted_costs import (
        liquidity_adjusted_slippage,
        max_position_size_by_adv,
        apply_liquidity_costs,
    )
"""

from __future__ import annotations
import logging
import math
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)


# ── SLIPPAGE CURVE PARAMETERS ─────────────────────────────────────────
# Empirical: slippage scales roughly as sqrt(order_size / ADV)
# for liquid markets, linearly for illiquid.
# Parameters derived from Almgren-Chriss market impact model.

# Base slippage at 1% of ADV (order consumes 1% of daily volume)
BASE_SLIPPAGE_AT_1PCT_ADV: Dict[str, float] = {
    "CRYPTO_SPOT": 0.05,      # 5 bps at 1% ADV
    "CRYPTO_PERP": 0.08,      # 8 bps at 1% ADV
    "CRYPTO_MEME": 0.20,      # 20 bps at 1% ADV (thin books)
    "FOREX_MAJOR": 0.002,     # 0.2 bps at 1% ADV (deepest market)
    "FOREX_CROSS": 0.005,     # 0.5 bps at 1% ADV
    "EQUITY": 0.03,           # 3 bps at 1% ADV
    "ETF": 0.02,              # 2 bps at 1% ADV
    "BOND_ETF": 0.04,         # 4 bps at 1% ADV
    "COMMODITY": 0.06,        # 6 bps at 1% ADV
    "FUTURES": 0.05,          # 5 bps at 1% ADV
    "PENNY": 0.50,            # 50 bps at 1% ADV (extremely illiquid)
}

# Slippage curve exponent: slippage = base * (order_pct_adv) ^ exponent
# sqrt (0.5) for liquid, linear (1.0) for illiquid
SLIPPAGE_EXPONENT: Dict[str, float] = {
    "CRYPTO_SPOT": 0.6,
    "CRYPTO_PERP": 0.6,
    "CRYPTO_MEME": 0.8,       # More linear (thin books)
    "FOREX_MAJOR": 0.5,       # Square-root (deepest)
    "FOREX_CROSS": 0.5,
    "EQUITY": 0.5,
    "ETF": 0.5,
    "BOND_ETF": 0.6,
    "COMMODITY": 0.6,
    "FUTURES": 0.5,
    "PENNY": 1.0,             # Fully linear (no depth)
}

# Hard limits: reject orders above this % of ADV
MAX_ADV_PCT: Dict[str, float] = {
    "CRYPTO_SPOT": 5.0,
    "CRYPTO_PERP": 3.0,
    "CRYPTO_MEME": 2.0,       # Don't consume >2% of meme ADV
    "FOREX_MAJOR": 0.1,       # Forex is massive; even 0.1% is huge
    "FOREX_CROSS": 0.5,
    "EQUITY": 3.0,
    "ETF": 2.0,
    "BOND_ETF": 2.0,
    "COMMODITY": 3.0,
    "FUTURES": 2.0,
    "PENNY": 1.0,             # Don't consume >1% of penny ADV
}


def _classify_bucket(asset_class: str, symbol: str = "") -> str:
    """Map to cost bucket. Reuses logic from transaction_cost_model."""
    ac = str(asset_class or "").upper().strip()
    sym = str(symbol or "").upper().strip()

    if ac in ("CRYPTO", "MEMECOIN"):
        if ac == "MEMECOIN":
            return "CRYPTO_MEME"
        memes = ("DOGE", "SHIB", "PEPE", "FLOKI", "BONK", "WIF", "TRUMP",
                 "BRETT", "FARTCOIN", "POPCAT", "MEW", "NEIRO", "TURBO")
        if any(m in sym for m in memes):
            return "CRYPTO_MEME"
        if "!" in sym:
            return "CRYPTO_PERP"
        return "CRYPTO_SPOT"
    if ac == "FOREX":
        majors = {"EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"}
        return "FOREX_MAJOR" if sym.replace("=X", "") in majors else "FOREX_CROSS"
    if ac in ("EQUITY", "STOCK"):
        return "EQUITY"
    if ac == "BOND":
        return "BOND_ETF"
    if ac in ("ETF", "ETF_LEVERAGED"):
        return "ETF"
    if ac == "COMMODITY":
        return "COMMODITY"
    if ac in ("FUTURES", "INDEX"):
        return "FUTURES"
    if ac == "PENNY":
        return "PENNY"
    return "EQUITY"


def liquidity_adjusted_slippage(
    order_size_usd: float,
    avg_daily_volume_usd: float,
    asset_class: str = "CRYPTO",
    symbol: str = "",
) -> float:
    """Compute liquidity-adjusted slippage percentage.

    Uses Almgren-Chriss inspired model:
        slippage = base_slippage * (order_size / ADV) ^ exponent

    Args:
        order_size_usd: Order size in USD
        avg_daily_volume_usd: Average daily volume in USD (20-day)
        asset_class: Asset class string
        symbol: Symbol string

    Returns:
        Estimated slippage as a percentage (e.g., 0.5 for 0.5%)
    """
    bucket = _classify_bucket(asset_class, symbol)
    base = BASE_SLIPPAGE_AT_1PCT_ADV.get(bucket, 0.05)
    exponent = SLIPPAGE_EXPONENT.get(bucket, 0.5)

    if avg_daily_volume_usd <= 0:
        # No volume data — assume worst case
        return base * 10.0  # 10× base as fallback

    order_pct_adv = (order_size_usd / avg_daily_volume_usd) * 100.0

    # Slippage curve
    slippage = base * (max(0.01, order_pct_adv) ** exponent)

    # Floor: minimum 1 basis point
    slippage = max(0.0001, slippage)

    return slippage


def max_position_size_by_adv(
    avg_daily_volume_usd: float,
    asset_class: str = "CRYPTO",
    symbol: str = "",
    max_pct_adv: Optional[float] = None,
) -> float:
    """Compute maximum position size based on ADV.

    Returns max position in USD that won't exceed the ADV% limit.
    """
    bucket = _classify_bucket(asset_class, symbol)
    if max_pct_adv is None:
        max_pct_adv = MAX_ADV_PCT.get(bucket, 3.0)

    return avg_daily_volume_usd * (max_pct_adv / 100.0)


def apply_liquidity_costs(
    pick: Dict[str, Any],
    avg_daily_volume_usd: Optional[float] = None,
    order_size_usd: Optional[float] = None,
) -> Dict[str, Any]:
    """Apply liquidity-adjusted costs to a pick.

    If ADV is not provided, uses a conservative estimate based on asset class.

    Adds fields:
        - _liq_slippage_pct: liquidity-adjusted slippage
        - _liq_total_cost_pct: fee + liq_slippage + spread
        - _liq_order_pct_adv: what % of ADV this order consumes
        - _liq_max_position: max recommended position size
        - _liq_warning: warning if order is too large
    """
    if not isinstance(pick, dict):
        return pick

    out = dict(pick)
    ac = str(pick.get("asset_class") or pick.get("category") or "CRYPTO")
    sym = str(pick.get("symbol") or "")

    # Estimate order size if not provided
    if order_size_usd is None:
        entry = float(pick.get("entry_price") or 0)
        # Default position sizes by class (conservative)
        defaults = {"CRYPTO": 500, "MEMECOIN": 200, "FOREX": 5000,
                    "EQUITY": 2000, "ETF": 3000, "BOND": 5000,
                    "COMMODITY": 2000, "FUTURES": 3000, "PENNY": 100}
        order_size_usd = defaults.get(ac.upper(), 1000)

    # Estimate ADV if not provided
    if avg_daily_volume_usd is None:
        # Conservative ADV estimates by class
        adv_defaults = {
            "CRYPTO_SPOT": 50_000_000, "CRYPTO_PERP": 100_000_000,
            "CRYPTO_MEME": 2_000_000, "FOREX_MAJOR": 500_000_000_000,
            "FOREX_CROSS": 50_000_000_000, "EQUITY": 100_000_000,
            "ETF": 500_000_000, "BOND_ETF": 50_000_000,
            "COMMODITY": 200_000_000, "FUTURES": 500_000_000, "PENNY": 500_000,
        }
        bucket = _classify_bucket(ac, sym)
        avg_daily_volume_usd = adv_defaults.get(bucket, 10_000_000)

    slippage = liquidity_adjusted_slippage(order_size_usd, avg_daily_volume_usd, ac, sym)
    order_pct_adv = (order_size_usd / max(1.0, avg_daily_volume_usd)) * 100.0
    max_pos = max_position_size_by_adv(avg_daily_volume_usd, ac, sym)

    # Total cost: fee + liquidity slippage + spread
    from audit_trail.transaction_cost_model import get_cost_assumption
    costs = get_cost_assumption(ac, sym)
    total_cost = costs.fee_pct + slippage + costs.spread_pct

    out["_liq_slippage_pct"] = round(slippage, 6)
    out["_liq_total_cost_pct"] = round(total_cost, 6)
    out["_liq_order_pct_adv"] = round(order_pct_adv, 4)
    out["_liq_max_position_usd"] = round(max_pos, 2)

    # Warnings
    bucket = _classify_bucket(ac, sym)
    max_pct = MAX_ADV_PCT.get(bucket, 3.0)
    if order_pct_adv > max_pct:
        out["_liq_warning"] = f"CRITICAL: order={order_pct_adv:.1f}% ADV > {max_pct}% limit"
    elif order_pct_adv > max_pct * 0.5:
        out["_liq_warning"] = f"WARNING: order={order_pct_adv:.1f}% ADV approaching {max_pct}% limit"
    else:
        out["_liq_warning"] = None

    return out
