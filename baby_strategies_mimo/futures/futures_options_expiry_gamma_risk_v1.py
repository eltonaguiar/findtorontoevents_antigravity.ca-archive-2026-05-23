"""
Futures Options Expiry Gamma Risk V1 Strategy
==============================================

Asset Class: FUTURES
Data Sources: CME options OI data, Bloomberg gamma exposure analytics
Logic: Track large options expiry clusters and resulting gamma hedging flows

Institutional-grade considerations:
- Gamma hedging: Dealers delta-hedge large option positions
- Expiry clusters: Concentrated OI at strike levels
- Flow impact: Hedging flows can move futures prices significantly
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


class FuturesOptionsExpiryGammaRiskV1Strategy:
    """
    Futures Options Expiry Gamma Risk Strategy

    Logic:
    - Monitor options OI clusters near expiry
    - Anticipate gamma hedging flows from dealers
    - Trade in direction of expected hedging pressure

    Institutional features:
    - Options OI analysis
    - Gamma exposure calculations
    - Expiry week dynamics
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'oi_cluster_threshold', 'gamma_sensitivity', etc.
        """
        self.params = params or {}
        self.oi_cluster_threshold = self.params.get("oi_cluster_threshold", 50000)
        self.gamma_sensitivity = self.params.get("gamma_sensitivity", 0.1)
        self.days_to_expiry_window = self.params.get("days_to_expiry_window", (1, 5))
        self.min_volume_threshold = self.params.get("min_volume_threshold", 200000)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.5)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.2)

    def generate_signals(
        self,
        data: pd.DataFrame,  # OHLCV + oi_cluster_score, gamma_flow, days_to_expiry
        symbol: str = "ESM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume, oi_cluster_score, gamma_flow, days_to_expiry]
            symbol: Futures contract symbol

        Returns:
            List of Signal objects (empty if no signal)
        """
        required_cols = [
            "open",
            "high",
            "low",
            "close",
            "volume",
            "oi_cluster_score",
            "gamma_flow",
            "days_to_expiry",
        ]
        if not all(col in data.columns for col in required_cols):
            return []  # Missing data

        if len(data) < 20:
            return []  # Not enough data

        # Current market conditions
        current_cluster = data["oi_cluster_score"].iloc[-1]
        current_gamma_flow = data["gamma_flow"].iloc[-1]
        current_price = data["close"].iloc[-1]
        days_to_expiry = data["days_to_expiry"].iloc[-1]
        current_volume = data["volume"].iloc[-1]

        # Check expiry window
        if not (
            self.days_to_expiry_window[0]
            <= days_to_expiry
            <= self.days_to_expiry_window[1]
        ):
            return []  # Outside expiry window

        # Check volume threshold
        if current_volume < self.min_volume_threshold:
            return []  # Insufficient liquidity

        # ATR for risk management
        atr = self._calculate_atr(data, self.atr_period).iloc[-1]

        signals = []

        # Gamma risk signals
        if current_cluster > self.oi_cluster_threshold:
            # Large OI cluster - expect significant gamma hedging
            if current_gamma_flow > self.gamma_sensitivity:
                # Positive gamma flow - dealers buying futures to hedge
                direction = "BUY"
                confidence = min(current_gamma_flow / self.gamma_sensitivity, 0.95)
                reason = f"Gamma hedging: OI cluster {current_cluster:.0f}, gamma flow {current_gamma_flow:.2f}, {days_to_expiry}d to expiry"
            elif current_gamma_flow < -self.gamma_sensitivity:
                # Negative gamma flow - dealers selling futures to hedge
                direction = "SELL"
                confidence = min(abs(current_gamma_flow) / self.gamma_sensitivity, 0.95)
                reason = f"Gamma hedging: OI cluster {current_cluster:.0f}, gamma flow {current_gamma_flow:.2f}, {days_to_expiry}d to expiry"
            else:
                return []  # No significant flow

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
    n = 30

    # Simulate futures with options expiry data
    prices = 5000 + np.cumsum(np.random.normal(0, 20, n))
    days_to_expiry = np.arange(n, 0, -1)

    # OI clusters and gamma flows
    oi_clusters = np.random.uniform(10000, 100000, n)
    gamma_flows = np.random.normal(0, 0.2, n)

    sample_data = pd.DataFrame(
        {
            "open": prices * (1 + np.random.normal(0, 0.002, n)),
            "high": prices * (1 + abs(np.random.normal(0, 0.02, n))),
            "low": prices * (1 - abs(np.random.normal(0, 0.02, n))),
            "close": prices,
            "volume": np.random.uniform(100000, 600000, n),
            "oi_cluster_score": oi_clusters,
            "gamma_flow": gamma_flows,
            "days_to_expiry": days_to_expiry,
        }
    )

    strategy = FuturesOptionsExpiryGammaRiskV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="ESM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:.2f}")
        print(f"  TP: ${sig.take_profit:.2f} | SL: ${sig.stop_loss:.2f}")
        print(f"  Reason: {sig.reason}")
