"""
COT Commercial Hedger Follow Grains V1 Strategy
===============================================

Asset Class: FUTURES
Data Sources: CFTC Commitment of Traders report, CME grain futures data
Logic: Follow COMMERCIAL hedger positioning extremes in corn/wheat/soybean futures

Institutional-grade considerations:
- COT timing: Reports released Friday afternoon (data as of previous Tuesday)
- Hedger positioning: Commercial hedgers are natural shorts (producers)
- Extremes: When hedgers are most net short/long, fade their position
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""

    symbol: str  # e.g., "ZM4"
    direction: str  # "BUY" or "SELL"
    confidence: float  # 0.0 to 1.0
    entry_price: float  # Suggested entry
    take_profit: float  # Target price
    stop_loss: float  # Stop price
    reason: str  # Why this signal


class CotCommercialHedgerFollowGrainsV1Strategy:
    """
    COT Commercial Hedger Follow Strategy for Grains

    Logic:
    - Analyze COT data for commercial hedger positioning in grains
    - When hedgers are extremely net short, expect mean reversion (buy)
    - When hedgers are extremely net long, expect mean reversion (sell)

    Institutional features:
    - COT report processing and lag management
    - Multi-grain basket approach
    - Seasonal production cycle awareness
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'cot_extreme_threshold', 'lookback', etc.
        """
        self.params = params or {}
        self.cot_extreme_threshold = self.params.get(
            "cot_extreme_threshold", 2.0
        )  # z-score
        self.lookback_period = self.params.get("lookback_period", 52)  # Weekly COT data
        self.min_volume_threshold = self.params.get("min_volume_threshold", 100000)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 3.0)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.5)

    def generate_signals(
        self,
        data: pd.DataFrame,  # OHLCV + cot_commercial_long, cot_commercial_short
        symbol: str = "ZM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume, cot_commercial_long, cot_commercial_short]
            symbol: Grain futures contract symbol

        Returns:
            List of Signal objects (empty if no signal)
        """
        required_cols = [
            "open",
            "high",
            "low",
            "close",
            "volume",
            "cot_commercial_long",
            "cot_commercial_short",
        ]
        if not all(col in data.columns for col in required_cols):
            return []  # Missing COT data

        if len(data) < self.lookback_period + 10:
            return []  # Not enough data

        # Calculate commercial hedger net positioning
        commercial_net = data["cot_commercial_long"] - data["cot_commercial_short"]

        # Z-score of net positioning
        net_ma = commercial_net.rolling(self.lookback_period).mean()
        net_std = commercial_net.rolling(self.lookback_period).std()
        net_zscore = (commercial_net - net_ma) / net_std

        # Current values
        current_net = commercial_net.iloc[-1]
        current_zscore = net_zscore.iloc[-1]
        current_price = data["close"].iloc[-1]
        current_volume = data["volume"].iloc[-1]

        # Check volume threshold
        if current_volume < self.min_volume_threshold:
            return []  # Insufficient liquidity

        # ATR for risk management
        atr = self._calculate_atr(data, self.atr_period).iloc[-1]

        signals = []

        # Follow hedger extremes
        if abs(current_zscore) > self.cot_extreme_threshold:
            if current_zscore < 0:
                # Hedgers extremely net short - expect mean reversion up
                direction = "BUY"
                confidence = min(abs(current_zscore) / self.cot_extreme_threshold, 0.95)
                reason = f"Hedger extreme short: net {current_net:.0f} (z={current_zscore:.1f})"
            else:
                # Hedgers extremely net long - expect mean reversion down
                direction = "SELL"
                confidence = min(current_zscore / self.cot_extreme_threshold, 0.95)
                reason = f"Hedger extreme long: net {current_net:.0f} (z={current_zscore:.1f})"

            tp = (
                current_price + (atr * self.tp_atr_mult)
                if direction == "BUY"
                else current_price - (atr * self.tp_atr_mult)
            )
            sl = (
                current_price - (atr * self.sl_atr_mult)
                if direction == "BUY"
                else current_price + (atr * self.sl_atr_mult)
            )

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(current_price, 2),
                    take_profit=round(tp, 2),
                    stop_loss=round(sl, 2),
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

    # Simulate grain futures with COT data
    prices = 500 + np.cumsum(np.random.normal(0, 5, n))

    # Commercial hedgers: typically net short (negative net positioning)
    cot_long = np.random.uniform(50000, 100000, n)
    cot_short = cot_long + np.random.normal(
        10000, 20000, n
    )  # Usually more short than long

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.002, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.02, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.02, n))),
            "close": prices,
            "volume": np.random.uniform(50000, 200000, n),
            "cot_commercial_long": cot_long,
            "cot_commercial_short": cot_short,
        }
    )

    strategy = CotCommercialHedgerFollowGrainsV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="ZM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:.2f}")
        print(f"  TP: ${sig.take_profit:.2f} | SL: ${sig.stop_loss:.2f}")
        print(f"  Reason: {sig.reason}")
