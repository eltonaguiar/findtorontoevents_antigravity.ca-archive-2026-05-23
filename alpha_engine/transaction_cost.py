"""
Transaction Cost Model
======================
Per-asset-class transaction cost modeling for realistic P&L calculations.
Standard bps rates:
  - EQUITY: 10 bps (0.10%) - typical retail broker spreads + fees
  - FOREX: 5 bps (0.05%) - tight spreads on major pairs
  - CRYPTO: 20 bps (0.20%) - higher fees + slippage on exchanges
  - BOND: 15 bps (0.15%) - less liquid, wider spreads
  - ETF: 8 bps (0.08%) - competitive ETF spreads
  - FUTURES: 12 bps (0.12%) - exchange fees + clearing
Usage:
    from transaction_cost import TransactionCostModel
    
    model = TransactionCostModel()
    cost = model.calculate_cost("BTCUSDT", "CRYPTO", 10000)  # Returns 20.0 USD
"""

from typing import Dict, Optional
from enum import Enum


class AssetClass(Enum):
    EQUITY = "equity"
    FOREX = "forex"
    CRYPTO = "crypto"
    BOND = "bond"
    ETF = "etf"
    FUTURES = "futures"
    UNKNOWN = "unknown"


# Standard transaction costs in basis points (bps)
# 1 bps = 0.01% = 0.0001 decimal
DEFAULT_COSTS_BPS: Dict[str, float] = {
    AssetClass.EQUITY.value: 10.0,    # 0.10%
    AssetClass.FOREX.value: 5.0,      # 0.05%
    AssetClass.CRYPTO.value: 20.0,    # 0.20%
    AssetClass.BOND.value: 15.0,      # 0.15%
    AssetClass.ETF.value: 8.0,        # 0.08%
    AssetClass.FUTURES.value: 12.0,   # 0.12%
    AssetClass.UNKNOWN.value: 15.0,    # Conservative default
}


class TransactionCostModel:
    """
    Per-asset-class transaction cost calculator.
    
    Models realistic trading costs including:
    - Spread costs
    - Exchange fees
    - Slippage estimates
    - Market impact (for larger orders)
    """
    
    def __init__(self, custom_costs_bps: Optional[Dict[str, float]] = None):
        """
        Initialize with optional custom cost overrides.
        
        Args:
            custom_costs_bps: Dict mapping asset class to bps cost (e.g., {"crypto": 25.0})
        """
        self.costs_bps = DEFAULT_COSTS_BPS.copy()
        if custom_costs_bps:
            self.costs_bps.update(custom_costs_bps)
        
        # Market impact threshold: orders above this size incur additional impact cost
        self.impact_thresholds = {
            AssetClass.EQUITY.value: 100000,    # $100k
            AssetClass.FOREX.value: 500000,     # $500k (standard lot = $100k)
            AssetClass.CRYPTO.value: 50000,     # $50k
            AssetClass.BOND.value: 200000,     # $200k
            AssetClass.ETF.value: 150000,       # $150k
            AssetClass.FUTURES.value: 100000,   # $100k
        }
        
        # Market impact additional cost in bps for large orders
        self.impact_costs_bps = {
            AssetClass.EQUITY.value: 5.0,
            AssetClass.FOREX.value: 2.0,
            AssetClass.CRYPTO.value: 10.0,
            AssetClass.BOND.value: 8.0,
            AssetClass.ETF.value: 4.0,
            AssetClass.FUTURES.value: 6.0,
        }
    
    def get_cost_bps(self, asset_class: str) -> float:
        """Get transaction cost in basis points for an asset class."""
        normalized = asset_class.lower().strip()
        return self.costs_bps.get(normalized, self.costs_bps[AssetClass.UNKNOWN.value])
    
    def get_cost_decimal(self, asset_class: str) -> float:
        """Get transaction cost as decimal (e.g., 0.002 for 20 bps)."""
        return self.get_cost_bps(asset_class) / 10000.0
    
    def calculate_cost(self, symbol: str, asset_class: str, notional_value: float) -> float:
        """
        Calculate transaction cost in currency units.
        
        Args:
            symbol: Trading symbol (for potential symbol-specific overrides)
            asset_class: Asset class (equity, forex, crypto, bond, etf, futures)
            notional_value: USD value of the trade
            
        Returns:
            Transaction cost in USD
        """
        if notional_value <= 0:
            return 0.0
            
        base_cost = notional_value * self.get_cost_decimal(asset_class)
        
        # Add market impact cost for large orders
        normalized_class = asset_class.lower().strip()
        threshold = self.impact_thresholds.get(normalized_class, float('inf'))
        
        if notional_value > threshold:
            impact_bps = self.impact_costs_bps.get(normalized_class, 0)
            impact_cost = notional_value * (impact_bps / 10000.0)
            base_cost += impact_cost
        
        return round(base_cost, 2)
    
    def calculate_round_trip_cost(self, symbol: str, asset_class: str, 
                                   notional_value: float) -> float:
        """
        Calculate round-trip (entry + exit) transaction cost.
        
        Args:
            symbol: Trading symbol
            asset_class: Asset class
            notional_value: USD value of the trade
            
        Returns:
            Total round-trip transaction cost in USD
        """
        return self.calculate_cost(symbol, asset_class, notional_value) * 2
    
    def apply_cost_to_pnl(self, pnl: float, symbol: str, asset_class: str,
                          entry_notional: float, exit_notional: float) -> float:
        """
        Apply transaction costs to raw P&L to get net P&L.
        
        Args:
            pnl: Raw P&L before costs
            symbol: Trading symbol
            asset_class: Asset class
            entry_notional: Notional value at entry
            exit_notional: Notional value at exit
            
        Returns:
            Net P&L after transaction costs
        """
        entry_cost = self.calculate_cost(symbol, asset_class, entry_notional)
        exit_cost = self.calculate_cost(symbol, asset_class, exit_notional)
        total_cost = entry_cost + exit_cost
        return pnl - total_cost
    
    def get_cost_breakdown(self, symbol: str, asset_class: str, 
                           notional_value: float) -> dict:
        """
        Get detailed cost breakdown for a trade.
        
        Returns dict with:
            - base_cost_bps: Base cost in bps
            - base_cost_usd: Base cost in USD
            - impact_cost_bps: Market impact cost in bps (if applicable)
            - impact_cost_usd: Market impact cost in USD
            - total_cost_bps: Total cost in bps
            - total_cost_usd: Total cost in USD
        """
        normalized_class = asset_class.lower().strip()
        base_bps = self.get_cost_bps(asset_class)
        base_cost = notional_value * (base_bps / 10000.0)
        
        threshold = self.impact_thresholds.get(normalized_class, float('inf'))
        impact_bps = 0.0
        impact_cost = 0.0
        
        if notional_value > threshold:
            impact_bps = self.impact_costs_bps.get(normalized_class, 0)
            impact_cost = notional_value * (impact_bps / 10000.0)
        
        total_cost = base_cost + impact_cost
        total_bps = base_bps + impact_bps
        
        return {
            "base_cost_bps": base_bps,
            "base_cost_usd": round(base_cost, 2),
            "impact_cost_bps": impact_bps,
            "impact_cost_usd": round(impact_cost, 2),
            "total_cost_bps": total_bps,
            "total_cost_usd": round(total_cost, 2),
            "asset_class": normalized_class,
            "notional_value": notional_value,
        }


# Convenience functions for one-off calculations
def get_transaction_cost(symbol: str, asset_class: str, notional_value: float) -> float:
    """One-off function to get transaction cost without instantiating class."""
    model = TransactionCostModel()
    return model.calculate_cost(symbol, asset_class, notional_value)


def get_round_trip_cost(symbol: str, asset_class: str, notional_value: float) -> float:
    """One-off function to get round-trip cost without instantiating class."""
    model = TransactionCostModel()
    return model.calculate_round_trip_cost(symbol, asset_class, notional_value)


# Common asset class detection
def detect_asset_class(symbol: str) -> str:
    """
    Detect asset class from symbol pattern.
    
    Only detects clear patterns - returns 'unknown' for ambiguous cases.
    """
    symbol_upper = symbol.upper()
    
    # Crypto: ends with USDT, USDC, BUSD, etc.
    if symbol_upper.endswith(("USDT", "USDC", "BUSD", "DAI", "TUSD", "USDP")):
        return AssetClass.CRYPTO.value
    
    # Forex: ends with =X or 6-letter major pair
    if symbol_upper.endswith("=X"):
        return AssetClass.FOREX.value
    
    if len(symbol_upper) == 6:
        base = symbol_upper[:3]
        quote = symbol_upper[3:]
        # Check if both are common currency codes
        common_currencies = {"EUR", "GBP", "USD", "JPY", "AUD", "CAD", "CHF", "NZD"}
        if base in common_currencies and quote in common_currencies:
            return AssetClass.FOREX.value
    
    # Futures: ends with =F
    if symbol_upper.endswith("=F"):
        return AssetClass.FUTURES.value
    
    # Bond ETFs
    bond_etfs = {"TLT", "IEF", "SHY", "LQD", "HYG", "AGG", "BND", "EMB"}
    if symbol_upper in bond_etfs:
        return AssetClass.BOND.value
    
    # Equity ETFs (common)
    common_etfs = {"SPY", "QQQ", "IWM", "DIA", "VTI", "VOO", "ARKK", 
                   "XLF", "XLE", "XLK", "GLD", "SLV"}
    if symbol_upper in common_etfs:
        return AssetClass.ETF.value
    
    # Otherwise unknown
    return AssetClass.UNKNOWN.value
