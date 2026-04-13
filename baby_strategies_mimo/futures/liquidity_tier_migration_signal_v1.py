"""
Liquidity Tier Migration Signal V1 Strategy
===========================================

Asset Class: FUTURES
Data Sources: CME Globex volume data for ES, MES, M2K, MYM contracts
Logic: Track volume migration between contract tiers, trade flow direction

Institutional-grade considerations:
- Contract sizes: ES (full), MES (micro E-mini), M2K/MYM (smaller micros)
- Leverage impact: Micro contracts have 10x leverage vs full-size
- Execution: Use appropriate tier based on order size and liquidity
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


class LiquidityTierMigrationSignalV1Strategy:
    """
    Futures Liquidity Tier Migration Strategy

    Logic:
    - Monitor volume ratios between contract sizes
    - Migration from small to large contracts signals institutional interest
    - Migration from large to small signals retail positioning

    Institutional features:
    - Multi-tier volume analysis
    - Leverage-adjusted position sizing
    - Cross-tier arbitrage opportunities
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with keys like 'migration_threshold', 'lookback', etc.
        """
        self.params = params or {}
        self.migration_threshold = self.params.get("migration_threshold", 0.2)
        self.lookback_period = self.params.get("lookback_period", 10)
        self.min_volume_threshold = self.params.get("min_volume_threshold", 100000)
        self.atr_period = self.params.get("atr_period", 14)
        self.tp_atr_mult = self.params.get("tp_atr_mult", 2.5)
        self.sl_atr_mult = self.params.get("sl_atr_mult", 1.2)

    def generate_signals(
        self,
        data: Dict[str, pd.DataFrame],  # Dict with 'ES', 'MES', 'M2K', 'MYM' data
        symbol: str = "ESM4",
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: Dict of DataFrames with OHLCV for each contract tier
            symbol: Primary futures contract symbol

        Returns:
            List of Signal objects (empty if no signal)
        """
        required_contracts = ["ES", "MES", "M2K", "MYM"]
        if not all(contract in data for contract in required_contracts):
            return []  # Missing data

        if len(data["ES"]) < self.lookback_period + 10:
            return []  # Not enough data

        # Calculate volume ratios (micro/total)
        micro_volume = (
            data["MES"]["volume"] + data["M2K"]["volume"] + data["MYM"]["volume"]
        )
        total_volume = data["ES"]["volume"] + micro_volume

        micro_ratio = micro_volume / total_volume
        micro_ratio_smooth = micro_ratio.rolling(self.lookback_period).mean()

        # Migration signal: change in micro ratio
        migration_signal = (
            micro_ratio_smooth - micro_ratio_smooth.shift(self.lookback_period)
        ) / micro_ratio_smooth.shift(self.lookback_period)

        # Current values
        current_migration = migration_signal.iloc[-1]
        es_current_price = data["ES"]["close"].iloc[-1]
        es_atr = self._calculate_atr(data["ES"], self.atr_period).iloc[-1]

        # Check total volume
        if total_volume.iloc[-1] < self.min_volume_threshold:
            return []  # Insufficient liquidity

        signals = []

        # Migration signals
        if abs(current_migration) > self.migration_threshold:
            if current_migration > 0:
                # Volume migrating to larger contracts (institutional buying)
                direction = "BUY"
                confidence = min(current_migration / self.migration_threshold, 0.95)
                reason = f"Institutional migration: micro ratio increasing {current_migration:.1%}"
            else:
                # Volume migrating to smaller contracts (retail positioning)
                direction = "SELL"
                confidence = min(
                    abs(current_migration) / self.migration_threshold, 0.95
                )
                reason = (
                    f"Retail migration: micro ratio decreasing {current_migration:.1%}"
                )

            tp = (
                es_current_price + (es_atr * self.tp_atr_mult)
                if direction == "BUY"
                else es_current_price - (es_atr * self.tp_atr_mult)
            )
            sl = (
                es_current_price - (es_atr * self.sl_atr_mult)
                if direction == "BUY"
                else es_current_price + (es_atr * self.sl_atr_mult)
            )

            signals.append(
                Signal(
                    symbol=symbol,
                    direction=direction,
                    confidence=round(confidence, 3),
                    entry_price=round(es_current_price, 2),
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

    # Simulate different contract tiers
    es_prices = 5000 + np.cumsum(np.random.normal(0, 10, n))
    mes_prices = es_prices + np.random.normal(0, 1, n)
    m2k_prices = es_prices * 0.1 + np.random.normal(0, 0.5, n)
    mym_prices = es_prices * 0.1 + np.random.normal(0, 0.5, n)

    # Volume migration: micro volume increasing
    base_micro_vol = np.random.uniform(50000, 150000, n)
    micro_vol_trend = np.linspace(1, 1.5, n)

    sample_data = {
        "ES": pd.DataFrame(
            {
                "open": es_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": es_prices * (1 + abs(np.random.normal(0, 0.01, n))),
                "low": es_prices * (1 - abs(np.random.normal(0, 0.01, n))),
                "close": es_prices,
                "volume": np.random.uniform(200000, 400000, n),
            }
        ),
        "MES": pd.DataFrame(
            {
                "open": mes_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": mes_prices * (1 + abs(np.random.normal(0, 0.01, n))),
                "low": mes_prices * (1 - abs(np.random.normal(0, 0.01, n))),
                "close": mes_prices,
                "volume": base_micro_vol * micro_vol_trend,
            }
        ),
        "M2K": pd.DataFrame(
            {
                "open": m2k_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": m2k_prices * (1 + abs(np.random.normal(0, 0.01, n))),
                "low": m2k_prices * (1 - abs(np.random.normal(0, 0.01, n))),
                "close": m2k_prices,
                "volume": base_micro_vol * micro_vol_trend * 0.8,
            }
        ),
        "MYM": pd.DataFrame(
            {
                "open": mym_prices * (1 + np.random.normal(0, 0.001, n)),
                "high": mym_prices * (1 + abs(np.random.normal(0, 0.01, n))),
                "low": mym_prices * (1 - abs(np.random.normal(0, 0.01, n))),
                "close": mym_prices,
                "volume": base_micro_vol * micro_vol_trend * 0.7,
            }
        ),
    }

    strategy = LiquidityTierMigrationSignalV1Strategy()
    signals = strategy.generate_signals(sample_data, symbol="ESM4")

    print(f"Generated {len(signals)} signals")
    for sig in signals[:3]:
        print(f"\n{sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  Reason: {sig.reason}")
