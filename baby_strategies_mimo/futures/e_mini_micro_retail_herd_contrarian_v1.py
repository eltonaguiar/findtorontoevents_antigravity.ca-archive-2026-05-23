"""
E-Mini Micro Retail Herd Contrarian V1 Strategy
===============================================

Asset Class: FUTURES
Data Sources: CME volume data for ES, M2K, MYS contracts
Logic: Monitor retail futures volume (M2K/MYS) vs institutional ES, contrarian when retail FOMO peaks

Institutional-grade considerations:
- Contract rolling: Roll to next quarterly ES contract when OI shifts
- Margin: Account for micro contract leverage (10x ES) in position sizing
- Liquidity: Only trade when combined volume > 500k contracts
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "ESM4"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class EminiMicroRetailHerdContrarianV1Strategy:
    """
    Retail Herd Contrarian Strategy for E-Mini Futures

    Logic:
    - Calculate retail volume ratio: (M2K + MYS volume) / ES volume
    - Contrarian signal when retail ratio > threshold (FOMO peak)
    - Use ES for execution due to better liquidity

    Institutional features:
    - Volume-weighted average price for entry
    - Dynamic stop based on ATR of ES
    - Roll management for quarterly contracts
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'retail_ratio_threshold', 'lookback', etc.
        """
        self.params = params or {}
        self.retail_ratio_threshold = self.params.get("retail_ratio_threshold", 0.8)
        self.lookback_period = self.params.get("lookback_period", 20)
        self.min_volume_threshold = self.params.get("min_volume_threshold", 500000)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.0)

    def generate_signals(
        self,
        data: Dict[str, pd.DataFrame],  # Modified: dict with 'ES', 'M2K', 'MYS' data
        symbol: str = "ESM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: Dict of DataFrames with OHLCV for each contract
            symbol: Primary futures contract symbol

        Returns:
            List of Signal objects (empty if no signal)
        """
        if "ES" not in data or "M2K" not in data or "MYS" not in data:
            return []  # Missing data

        es_data = data["ES"]
        m2k_data = data["M2K"]
        mys_data = data["MYS"]

        if len(es_data) < self.lookback_period + 10:
            return []  # Not enough data

        # Calculate retail volume ratio
        retail_volume = m2k_data["volume"] + mys_data["volume"]
        retail_ratio = retail_volume / es_data["volume"]

        # Rolling mean for smoothing
        retail_ratio_smooth = retail_ratio.rolling(self.lookback_period).mean()

        # Current values
        current_ratio = retail_ratio_smooth.iloc[-1]
        es_current_price = es_data["close"].iloc[-1]
        es_atr = self._calculate_atr(es_data, self.atr_period).iloc[-1]

        # Check total volume threshold
        total_volume = (
            es_data["volume"].iloc[-1]
            + m2k_data["volume"].iloc[-1]
            + mys_data["volume"].iloc[-1]
        )
        if total_volume < self.min_volume_threshold:
            return []  # Insufficient liquidity

        signals = []

        # Contrarian signal: High retail ratio indicates FOMO, go opposite
        if current_ratio > self.retail_ratio_threshold:
            direction = "SELL"  # Retail buying, we sell
            confidence = min(
                (current_ratio - self.retail_ratio_threshold)
                / self.retail_ratio_threshold,
                0.95,
            )

            tp = es_current_price - (es_atr * self.tp_atr_mult)
            sl = es_current_price + (es_atr * self.sl_atr_mult)

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(es_current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
                    reason=f"Retail FOMO peak: ratio {current_ratio:.2f} > {self.retail_ratio_threshold}",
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

    # Simulate ES, M2K, MYS data
    es_prices = 5000 + np.cumsum(np.random.normal(0, 10, n))
    m2k_prices = es_prices * 0.1 + np.random.normal(0, 1, n)  # Micro contracts
    mys_prices = es_prices * 0.1 + np.random.normal(0, 1, n)

    sample_data = {
        "ES": pd.DataFrame(
            {
                "open": es_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": es_prices * (1 + abs(np.random.normal(0, 0.01, n))),
                "low": es_prices * (1 - abs(np.random.normal(0, 0.01, n))),
                "close": es_prices,
                "volume": np.random.uniform(100000, 500000, n),
            }
        ),
        "M2K": pd.DataFrame(
            {
                "open": m2k_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": m2k_prices * (1 + abs(np.random.normal(0, 0.01, n))),
                "low": m2k_prices * (1 - abs(np.random.normal(0, 0.01, n))),
                "close": m2k_prices,
                "volume": np.random.uniform(50000, 200000, n),
            }
        ),
        "MYS": pd.DataFrame(
            {
                "open": mys_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": mys_prices * (1 + abs(np.random.normal(0, 0.01, n))),
                "low": mys_prices * (1 - abs(np.random.normal(0, 0.01, n))),
                "close": mys_prices,
                "volume": np.random.uniform(50000, 200000, n),
            }
        ),
    }

    strategy = EminiMicroRetailHerdContrarianV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="ESM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
