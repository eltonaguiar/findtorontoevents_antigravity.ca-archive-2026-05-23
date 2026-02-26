"""
Funding Rate + Open Interest Divergence Strategy - Baby Strat #10
=================================================================

Created by: deepseek_r1
Date: 2026-02-26

Strategy Logic:
- Entry when: OI proxy (volume trending up) diverges from funding proxy
  (close position within bar) during price consolidation (ATR shrinking)
- BUY: Rising volume + negative funding proxy + tightening ATR = short squeeze setup
- SELL: Rising volume + positive funding proxy + tightening ATR = long squeeze setup
- Exit when: Take profit (2.5x ATR) or stop loss (1.5x ATR)

Unique Value Proposition:
Detects hidden squeeze setups by proxying perpetual futures market mechanics from
plain OHLCV data. When new money enters the market (rising volume = OI proxy) but
one side is dominant (funding proxy), a squeeze is building. The consolidation
filter (shrinking ATR) confirms the coil before the explosion.

Proxy calculations (since we only have OHLCV, no real OI/funding data):
- OI proxy: Volume trend (10-bar SMA > 20-bar SMA) = new positions opening
- Funding proxy: (close - low) / (high - low) - 0.5, smoothed over 8 bars
  Close near high = longs winning (positive funding), near low = shorts winning
- Consolidation: 5-bar ATR < 0.8x 20-bar ATR = price coiling

Academic backing: Squeeze mechanics documented in Shleifer & Vishny (1997) on
limits of arbitrage. Funding rate carry and squeeze dynamics studied in
CryptoQuant Research (2021) and Kraken Intelligence reports.

Signals are uncorrelated with existing systems because no other strategy in the
ecosystem uses funding/OI divergence proxies as the primary entry filter.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    """A trading signal - required return type."""
    symbol: str           # e.g., "BTCUSDT"
    direction: str        # "BUY" or "SELL"
    confidence: float     # 0.0 to 1.0
    entry_price: float    # Suggested entry
    take_profit: float    # Target price
    stop_loss: float      # Stop price
    reason: str           # Why this signal


class FundingOiDivergenceStrategy:
    """
    Funding Rate + Open Interest Divergence Strategy

    Detects hidden squeeze setups using OHLCV proxies for perpetual futures
    funding rate and open interest. Enters when volume is rising (new positions),
    funding is skewed (one side dominant), and price is consolidating (coiling).
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with strategy parameters
        """
        self.params = params or {}
        self.funding_smooth = self.params.get('funding_smooth', 8)
        self.funding_threshold = self.params.get('funding_threshold', 0.15)
        self.vol_short_ma = self.params.get('vol_short_ma', 10)
        self.vol_long_ma = self.params.get('vol_long_ma', 20)
        self.consolidation_ratio = self.params.get('consolidation_ratio', 0.8)
        self.atr_short = self.params.get('atr_short', 5)
        self.atr_long = self.params.get('atr_long', 20)
        self.atr_period = self.params.get('atr_period', 14)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.5)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)

    def generate_signals(
        self,
        data: pd.DataFrame,
        symbol: str = "BTCUSDT"
    ) -> List[Signal]:
        """
        Main method - called by backtest engine.

        Args:
            data: DataFrame with columns [open, high, low, close, volume]
            symbol: Trading pair being analyzed

        Returns:
            List of Signal objects (empty if no signal)
        """
        min_bars = max(self.vol_long_ma, self.atr_long, self.funding_smooth) + 10
        if len(data) < min_bars:
            return []

        # Calculate funding rate proxy
        funding_raw = self._calculate_funding_proxy(data)
        funding_smoothed = funding_raw.rolling(
            window=self.funding_smooth, min_periods=1
        ).mean()

        # Calculate OI proxy: volume trend
        vol_short_sma = data['volume'].rolling(window=self.vol_short_ma).mean()
        vol_long_sma = data['volume'].rolling(window=self.vol_long_ma).mean()

        # Calculate consolidation: short ATR vs long ATR
        atr_short = self._calculate_atr(data, self.atr_short)
        atr_long = self._calculate_atr(data, self.atr_long)
        atr_standard = self._calculate_atr(data, self.atr_period)

        # Current values
        current_price = data['close'].iloc[-1]
        current_funding = funding_smoothed.iloc[-1]
        current_vol_short = vol_short_sma.iloc[-1]
        current_vol_long = vol_long_sma.iloc[-1]
        current_atr_short = atr_short.iloc[-1]
        current_atr_long = atr_long.iloc[-1]
        current_atr = atr_standard.iloc[-1]

        if any(np.isnan(v) for v in [current_funding, current_vol_short,
                                      current_vol_long, current_atr_short,
                                      current_atr_long, current_atr]):
            return []
        if current_vol_long == 0 or current_atr_long == 0 or current_atr == 0:
            return []

        signals = []

        # Check conditions
        volume_rising = current_vol_short > current_vol_long
        consolidating = current_atr_short < (self.consolidation_ratio * current_atr_long)

        # Volume trend strength: how much short vol exceeds long vol
        vol_trend_strength = (current_vol_short / current_vol_long) - 1.0
        vol_trend_strength = max(0, min(vol_trend_strength, 1.0))

        # Funding extremity: how far beyond threshold
        funding_extremity = (abs(current_funding) - self.funding_threshold)
        funding_extremity = max(0, min(funding_extremity, 0.35))

        # Consolidation tightness: how compressed
        if current_atr_long > 0:
            consolidation_tightness = 1.0 - (current_atr_short / current_atr_long)
            consolidation_tightness = max(0, min(consolidation_tightness, 0.5))
        else:
            consolidation_tightness = 0

        # BUY: Volume rising + negative funding (shorts dominant) + consolidating
        # = Short squeeze setup
        if (volume_rising and
                current_funding < -self.funding_threshold and
                consolidating):

            # Confidence weighted by all three components
            confidence = (
                0.45
                + vol_trend_strength * 0.15
                + funding_extremity * 0.20
                + consolidation_tightness * 0.15
            )
            confidence = min(confidence, 0.95)

            tp = current_price + (current_atr * self.tp_atr_mult)
            sl = current_price - (current_atr * self.sl_atr_mult)

            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=(
                    f"Short squeeze setup: funding proxy {current_funding:.3f} "
                    f"(shorts dominant), vol trend +{vol_trend_strength:.1%}, "
                    f"ATR compression {consolidation_tightness:.1%}"
                )
            ))

        # SELL: Volume rising + positive funding (longs dominant) + consolidating
        # = Long squeeze setup
        elif (volume_rising and
              current_funding > self.funding_threshold and
              consolidating):

            confidence = (
                0.45
                + vol_trend_strength * 0.15
                + funding_extremity * 0.20
                + consolidation_tightness * 0.15
            )
            confidence = min(confidence, 0.95)

            tp = current_price - (current_atr * self.tp_atr_mult)
            sl = current_price + (current_atr * self.sl_atr_mult)

            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(tp, 2),
                stop_loss=round(sl, 2),
                reason=(
                    f"Long squeeze setup: funding proxy {current_funding:.3f} "
                    f"(longs dominant), vol trend +{vol_trend_strength:.1%}, "
                    f"ATR compression {consolidation_tightness:.1%}"
                )
            ))

        return signals

    def _calculate_funding_proxy(self, data: pd.DataFrame) -> pd.Series:
        """
        Calculate funding rate proxy from bar position.

        Formula: (close - low) / (high - low) - 0.5
        - Positive: close near high = longs winning = positive funding
        - Negative: close near low = shorts winning = negative funding
        """
        bar_range = data['high'] - data['low']
        # Avoid division by zero for doji bars
        bar_range_safe = bar_range.replace(0, np.nan)
        funding_proxy = (data['close'] - data['low']) / bar_range_safe - 0.5
        return funding_proxy.fillna(0)

    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range."""
        high = data['high']
        low = data['low']
        close = data['close']
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period, min_periods=1).mean()
        return atr


if __name__ == "__main__":
    """Expanding-window backtest simulation over synthetic squeeze data."""
    np.random.seed(42)
    n = 300

    # Generate synthetic data with squeeze patterns:
    # Phase 1 (0-80): consolidation with shorts building (close near low, rising vol)
    # Phase 2 (80-120): short squeeze breakout
    # Phase 3 (120-200): consolidation with longs building (close near high, rising vol)
    # Phase 4 (200-240): long squeeze breakdown
    # Phase 5 (240-300): mixed
    prices = np.zeros(n)
    prices[0] = 50000.0
    volumes = np.zeros(n)
    close_positions = np.zeros(n)  # track where in bar close lands

    for i in range(1, n):
        if i < 80:
            # Consolidation: small moves, close near low, slowly rising volume
            prices[i] = prices[i - 1] * (1 + np.random.normal(0, 0.005))
            volumes[i] = 800 + i * 5 + np.random.normal(0, 100)
            close_positions[i] = np.random.uniform(0.1, 0.35)  # shorts winning
        elif i < 120:
            # Squeeze breakout: big upward moves
            prices[i] = prices[i - 1] * (1 + np.random.normal(0.008, 0.015))
            volumes[i] = 2000 + np.random.normal(0, 200)
            close_positions[i] = np.random.uniform(0.6, 0.9)
        elif i < 200:
            # Consolidation: small moves, close near high, slowly rising volume
            prices[i] = prices[i - 1] * (1 + np.random.normal(0, 0.005))
            volumes[i] = 800 + (i - 120) * 5 + np.random.normal(0, 100)
            close_positions[i] = np.random.uniform(0.65, 0.9)  # longs winning
        elif i < 240:
            # Long squeeze: big downward moves
            prices[i] = prices[i - 1] * (1 + np.random.normal(-0.008, 0.015))
            volumes[i] = 2000 + np.random.normal(0, 200)
            close_positions[i] = np.random.uniform(0.1, 0.4)
        else:
            # Mixed
            prices[i] = prices[i - 1] * (1 + np.random.normal(0, 0.01))
            volumes[i] = 1000 + np.random.normal(0, 200)
            close_positions[i] = np.random.uniform(0.2, 0.8)

    volumes[0] = 800
    close_positions[0] = 0.5
    volumes = np.maximum(volumes, 100)  # floor at 100

    # Construct OHLCV from prices and close positions
    bar_ranges = prices * np.abs(np.random.normal(0.01, 0.003, n))
    highs = np.zeros(n)
    lows = np.zeros(n)
    closes = np.zeros(n)

    for i in range(n):
        half_range = bar_ranges[i] / 2
        highs[i] = prices[i] + half_range
        lows[i] = prices[i] - half_range
        # Place close within the bar according to close_positions
        closes[i] = lows[i] + close_positions[i] * (highs[i] - lows[i])

    opens = closes * (1 + np.random.normal(0, 0.001, n))

    test_data = pd.DataFrame({
        'open': opens,
        'high': highs,
        'low': lows,
        'close': closes,
        'volume': volumes
    })

    strategy = FundingOiDivergenceStrategy()
    all_signals = []
    min_bars = 30  # vol_long_ma(20) + buffer

    print("=" * 65)
    print("Funding/OI Divergence Strategy - Expanding Window Backtest")
    print("=" * 65)
    print(f"Bars: {n} | Min window: {min_bars} | Symbol: BTCUSDT")
    print(f"Params: funding_smooth={strategy.funding_smooth}, "
          f"funding_thresh={strategy.funding_threshold}, "
          f"vol_short={strategy.vol_short_ma}, vol_long={strategy.vol_long_ma}, "
          f"consolidation={strategy.consolidation_ratio}")
    print("-" * 65)

    for end_idx in range(min_bars, len(test_data)):
        window = test_data.iloc[:end_idx + 1]
        sigs = strategy.generate_signals(window, symbol="BTCUSDT")
        for s in sigs:
            all_signals.append((end_idx, s))

    buy_count = sum(1 for _, s in all_signals if s.direction == "BUY")
    sell_count = sum(1 for _, s in all_signals if s.direction == "SELL")

    print(f"\nTotal signals: {len(all_signals)} (BUY: {buy_count}, SELL: {sell_count})")

    if all_signals:
        confidences = [s.confidence for _, s in all_signals]
        print(f"Confidence range: {min(confidences):.3f} - {max(confidences):.3f}")
        print(f"Mean confidence: {np.mean(confidences):.3f}")

    print("\nSample signals (first 5):")
    for bar_idx, sig in all_signals[:5]:
        print(f"\n  Bar {bar_idx}: {sig.direction} {sig.symbol}")
        print(f"    Confidence: {sig.confidence:.1%}")
        print(f"    Entry: ${sig.entry_price:,.2f}")
        print(f"    TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"    Reason: {sig.reason}")

    if not all_signals:
        print("\n  (No signals generated - squeeze conditions are selective)")

    # Show signal distribution by phase
    if all_signals:
        print("\nSignal distribution by market phase:")
        phase_labels = {
            (30, 80): "Consolidation (shorts building)",
            (80, 120): "Short squeeze breakout",
            (120, 200): "Consolidation (longs building)",
            (200, 240): "Long squeeze breakdown",
            (240, 300): "Mixed"
        }
        for (start, end), label in phase_labels.items():
            phase_sigs = [(idx, s) for idx, s in all_signals if start <= idx < end]
            buys = sum(1 for _, s in phase_sigs if s.direction == "BUY")
            sells = sum(1 for _, s in phase_sigs if s.direction == "SELL")
            print(f"  {label}: {len(phase_sigs)} signals (BUY: {buys}, SELL: {sells})")

    print("\n" + "=" * 65)
