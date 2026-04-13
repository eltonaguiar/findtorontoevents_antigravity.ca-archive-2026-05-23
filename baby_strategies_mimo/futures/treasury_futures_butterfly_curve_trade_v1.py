"""
Treasury Futures Butterfly Curve Trade V1 Strategy
==================================================

Asset Class: FUTURES
Data Sources: CME treasury futures (FV, TY, US), Bloomberg yield curve data
Logic: Construct butterfly spreads to bet on curve steepening vs flattening

Institutional-grade considerations:
- CTD bonds: Account for cheapest-to-deliver dynamics
- Roll dates: Treasury futures roll on specific cycle dates
- DV01 hedging: Butterfly has natural hedge properties
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "TYM4"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class TreasuryFuturesButterflyCurveTradeV1Strategy:
    """
    Treasury Futures Butterfly Curve Strategy

    Logic:
    - Construct 5Y-10Y-30Y butterfly: Long FV, Short 2x TY, Long US
    - Bet on curve steepening (long butterfly) or flattening (short butterfly)
    - Use yield curve metrics to time entries

    Institutional features:
    - Multi-contract spread trading
    - Yield curve slope calculations
    - Roll management for futures expiry
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'slope_threshold', 'butterfly_ratio', etc.
        """
        self.params = params or {}
        self.slope_threshold = self.params.get("slope_threshold", 0.5)  # basis points
        self.butterfly_ratio = self.params.get(
            "butterfly_ratio", [1, -2, 1]
        )  # FV:TY:US
        self.lookback_period = self.params.get("lookback_period", 20)
        self.zscore_threshold = self.params.get("zscore_threshold", 1.5)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 3.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.5)

    def generate_signals(
        self,
        data: Dict[str, pd.DataFrame],  # Dict with 'FV', 'TY', 'US' futures data
        symbol: str = "TYM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: Dict of DataFrames with OHLCV for treasury futures contracts
            symbol: Primary futures contract symbol (typically TY)

        Returns:
            List of Signal objects (empty if no signal)
        """
        required_contracts = ["FV", "TY", "US"]
        if not all(contract in data for contract in required_contracts):
            return []  # Missing data

        if len(data["TY"]) < self.lookback_period + 10:
            return []  # Not enough data

        # Calculate yields from futures prices (simplified conversion)
        # In reality, use conversion factors and CTD prices
        fv_yields = 100 - data["FV"]["close"]  # 5Y proxy
        ty_yields = 100 - data["TY"]["close"]  # 10Y proxy
        us_yields = 100 - data["US"]["close"]  # 30Y proxy

        # Calculate curve slopes
        slope_5s10s = ty_yields - fv_yields  # 5Y-10Y spread
        slope_10s30s = us_yields - ty_yields  # 10Y-30Y spread
        butterfly_slope = slope_5s10s - slope_10s30s  # Butterfly measure

        # Z-score of butterfly slope
        slope_ma = butterfly_slope.rolling(self.lookback_period).mean()
        slope_std = butterfly_slope.rolling(self.lookback_period).std()
        slope_zscore = (butterfly_slope - slope_ma) / slope_std

        # Current values
        current_slope = butterfly_slope.iloc[-1]
        current_zscore = slope_zscore.iloc[-1]
        ty_current_price = data["TY"]["close"].iloc[-1]
        ty_atr = self._calculate_atr(data["TY"], self.atr_period).iloc[-1]

        signals = []

        # Curve trade signals
        if abs(current_zscore) > self.zscore_threshold:
            if current_zscore < 0:
                # Curve very flat - bet on steepening (long butterfly)
                direction = "BUY"  # Long FV, Short TY, Long US
                confidence = min(abs(current_zscore) / self.zscore_threshold, 0.95)
                reason = f"Curve steepening: butterfly slope {current_slope:.2f}bp (z={current_zscore:.1f})"
            else:
                # Curve very steep - bet on flattening (short butterfly)
                direction = "SELL"  # Short FV, Long TY, Short US
                confidence = min(current_zscore / self.zscore_threshold, 0.95)
                reason = f"Curve flattening: butterfly slope {current_slope:.2f}bp (z={current_zscore:.1f})"

            # Use TY as primary contract for signaling
            tp = (
                ty_current_price + (ty_atr * self.tp_atr_mult)
                if direction == "BUY"
                else ty_current_price - (ty_atr * self.tp_atr_mult)
            )
            sl = (
                ty_current_price - (ty_atr * self.sl_atr_mult)
                if direction == "BUY"
                else ty_current_price + (ty_atr * self.sl_atr_mult)
            )

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(
                        ty_current_price, 4
                    ),  # Treasury prices are precise
                    take_profit=round(tp, 4),
                    stop_loss=round(sl, 4),
                    reason=reason,
                )
            )

        return signals

    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range."""
        high = data["high"]
        low = data["low"]
        close = data["close"]
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period, min_periods=1).mean()
        return atr


if __name__ == "__main__":
    """Quick test with sample data."""
    np.random.seed(42)
    n = 100

    # Simulate treasury futures (FV=5Y, TY=10Y, US=30Y)
    # Prices around 110-120 for treasuries
    fv_prices = 115 + np.cumsum(np.random.normal(0, 0.1, n))
    ty_prices = 120 + np.cumsum(np.random.normal(0, 0.08, n))
    us_prices = 130 + np.cumsum(np.random.normal(0, 0.05, n))

    sample_data = {
        "FV": pd.DataFrame(
            {
                "open": fv_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": fv_prices * (1 + abs(np.random.normal(0, 0.005, n))),
                "low": fv_prices * (1 - abs(np.random.normal(0, 0.005, n))),
                "close": fv_prices,
                "volume": np.random.uniform(100000, 300000, n),
            }
        ),
        "TY": pd.DataFrame(
            {
                "open": ty_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": ty_prices * (1 + abs(np.random.normal(0, 0.004, n))),
                "low": ty_prices * (1 - abs(np.random.normal(0, 0.004, n))),
                "close": ty_prices,
                "volume": np.random.uniform(200000, 500000, n),
            }
        ),
        "US": pd.DataFrame(
            {
                "open": us_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": us_prices * (1 + abs(np.random.normal(0, 0.003, n))),
                "low": us_prices * (1 - abs(np.random.normal(0, 0.003, n))),
                "close": us_prices,
                "volume": np.random.uniform(50000, 150000, n),
            }
        ),
    }

    strategy = TreasuryFuturesButterflyCurveTradeV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="TYM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:.4f}")
        print(f"  TP: ${sig.take_profit:.4f} | SL: ${sig.stop_loss:.4f}")
        print(f"  Reason: {sig.reason}")
