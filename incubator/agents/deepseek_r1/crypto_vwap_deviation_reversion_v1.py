"""
VWAP Deviation Reversion Strategy - Baby Strat #9
==================================================

Created by: deepseek_r1
Date: 2026-02-26

Strategy Logic:
- Entry when: Price deviates significantly from rolling VWAP (z-score > 2.0),
  volume confirms institutional interest (1.2x average), and RSI confirms direction
- Exit when: Take profit (2x ATR) or stop loss (1.5x ATR)
- Risk management: Confidence scaled by z-score magnitude

Unique Value Proposition:
VWAP (Volume Weighted Average Price) is the institutional execution benchmark.
Unlike Bollinger Bands which use simple price standard deviation, VWAP incorporates
volume weighting, making it sensitive to where institutional money actually transacted.
When price deviates far from VWAP, it signals institutional mispricing that tends to
revert. The volume confirmation filter ensures we only enter when institutions are
actively participating (not during low-liquidity drift).

This is fundamentally different from Bollinger Band strategies because:
1. VWAP weights by volume, not just price variance
2. Z-score normalization allows consistent thresholds across assets
3. Volume confirmation adds a second independent filter

Academic backing: Berkowitz et al. (1988) established VWAP as the standard
institutional execution benchmark. Madhavan (2002) showed VWAP deviation
as a measure of execution quality and mean-reversion tendency.

Signals are uncorrelated with existing systems because VWAP z-score as primary
entry filter with volume confirmation is not used anywhere else in the ecosystem.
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


class VwapDeviationReversionStrategy:
    """
    VWAP Deviation Reversion Strategy

    Enters mean-reversion trades when price deviates significantly from the
    rolling Volume Weighted Average Price, confirmed by rising volume and
    RSI extremes.
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dict with strategy parameters
        """
        self.params = params or {}
        self.vwap_window = self.params.get('vwap_window', 20)
        self.zscore_threshold = self.params.get('zscore_threshold', 2.0)
        self.volume_confirm_mult = self.params.get('volume_confirm_mult', 1.2)
        self.tp_atr_mult = self.params.get('tp_atr_mult', 2.0)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 1.5)
        self.rsi_period = self.params.get('rsi_period', 14)
        self.atr_period = self.params.get('atr_period', 14)
        self.rsi_oversold = self.params.get('rsi_oversold', 40)
        self.rsi_overbought = self.params.get('rsi_overbought', 60)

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
        min_bars = max(self.vwap_window, self.rsi_period, self.atr_period) + 10
        if len(data) < min_bars:
            return []

        # Calculate rolling VWAP
        vwap = self._calculate_rolling_vwap(data, self.vwap_window)

        # Calculate VWAP z-score
        zscore = self._calculate_vwap_zscore(data, vwap, self.vwap_window)

        # Calculate volume average for confirmation
        vol_avg = data['volume'].rolling(window=self.vwap_window).mean()

        # Calculate RSI and ATR
        rsi = self._calculate_rsi(data['close'], self.rsi_period)
        atr = self._calculate_atr(data, self.atr_period)

        # Current values
        current_price = data['close'].iloc[-1]
        current_zscore = zscore.iloc[-1]
        current_volume = data['volume'].iloc[-1]
        current_vol_avg = vol_avg.iloc[-1]
        current_rsi = rsi.iloc[-1]
        current_atr = atr.iloc[-1]
        current_vwap = vwap.iloc[-1]

        if any(np.isnan(v) for v in [current_zscore, current_vol_avg,
                                      current_rsi, current_atr, current_vwap]):
            return []
        if current_atr == 0 or current_vol_avg == 0:
            return []

        signals = []
        volume_rising = current_volume > (self.volume_confirm_mult * current_vol_avg)

        # BUY: Price far below VWAP + volume rising + RSI oversold
        if (current_zscore < -self.zscore_threshold and
                volume_rising and
                current_rsi < self.rsi_oversold):

            # Confidence scaled by z-score magnitude
            zscore_magnitude = abs(current_zscore)
            confidence = min(0.50 + (zscore_magnitude - self.zscore_threshold) * 0.15, 0.95)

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
                    f"VWAP reversion BUY: z-score {current_zscore:.2f} "
                    f"(below -{self.zscore_threshold}), "
                    f"vol {current_volume / current_vol_avg:.1f}x avg, "
                    f"RSI {current_rsi:.1f}, "
                    f"VWAP ${current_vwap:,.2f}"
                )
            ))

        # SELL: Price far above VWAP + volume rising + RSI overbought
        elif (current_zscore > self.zscore_threshold and
              volume_rising and
              current_rsi > self.rsi_overbought):

            zscore_magnitude = abs(current_zscore)
            confidence = min(0.50 + (zscore_magnitude - self.zscore_threshold) * 0.15, 0.95)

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
                    f"VWAP reversion SELL: z-score {current_zscore:.2f} "
                    f"(above +{self.zscore_threshold}), "
                    f"vol {current_volume / current_vol_avg:.1f}x avg, "
                    f"RSI {current_rsi:.1f}, "
                    f"VWAP ${current_vwap:,.2f}"
                )
            ))

        return signals

    def _calculate_rolling_vwap(
        self, data: pd.DataFrame, window: int
    ) -> pd.Series:
        """Calculate rolling VWAP: sum(typical_price * volume) / sum(volume)."""
        typical_price = (data['high'] + data['low'] + data['close']) / 3.0
        tp_vol = typical_price * data['volume']
        rolling_tp_vol = tp_vol.rolling(window=window).sum()
        rolling_vol = data['volume'].rolling(window=window).sum()
        vwap = rolling_tp_vol / rolling_vol.replace(0, np.nan)
        return vwap

    def _calculate_vwap_zscore(
        self, data: pd.DataFrame, vwap: pd.Series, window: int
    ) -> pd.Series:
        """Calculate z-score of price deviation from VWAP."""
        typical_price = (data['high'] + data['low'] + data['close']) / 3.0
        deviation = typical_price - vwap
        # Volume-weighted standard deviation
        dev_squared = deviation ** 2
        vol_weighted_var = (
            (dev_squared * data['volume']).rolling(window=window).sum()
            / data['volume'].rolling(window=window).sum().replace(0, np.nan)
        )
        vwap_std = np.sqrt(vol_weighted_var)
        zscore = deviation / vwap_std.replace(0, np.nan)
        return zscore

    def _calculate_rsi(self, series: pd.Series, period: int = 14) -> pd.Series:
        """Calculate Relative Strength Index."""
        delta = series.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = (-delta).where(delta < 0, 0.0)
        avg_gain = gain.ewm(com=period - 1, min_periods=period).mean()
        avg_loss = loss.ewm(com=period - 1, min_periods=period).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100.0 - (100.0 / (1.0 + rs))
        return rsi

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
    """Expanding-window backtest simulation over synthetic mean-reverting data."""
    np.random.seed(42)
    n = 300

    # Generate synthetic data with mean-reverting characteristics and volume spikes
    # Use an OU process to create natural mean-reversion around a slow trend
    prices = np.zeros(n)
    prices[0] = 50000.0
    mean_level = 50000.0
    theta = 0.05  # mean-reversion speed
    sigma = 0.02

    for i in range(1, n):
        # Slow drift in mean level
        mean_level += np.random.normal(5, 50)
        # OU process
        log_return = theta * (np.log(mean_level) - np.log(prices[i - 1])) + sigma * np.random.normal()
        prices[i] = prices[i - 1] * np.exp(log_return)

    # Volume: base with periodic spikes (simulating institutional activity)
    base_volume = np.random.uniform(500, 1500, n)
    # Add volume spikes at deviation extremes
    for i in range(20, n):
        recent_mean = np.mean(prices[max(0, i - 20):i])
        deviation = abs(prices[i] - recent_mean) / recent_mean
        if deviation > 0.03:  # 3% deviation = volume spike
            base_volume[i] *= np.random.uniform(1.5, 3.0)

    highs = prices * (1 + abs(np.random.normal(0, 0.008, n)))
    lows = prices * (1 - abs(np.random.normal(0, 0.008, n)))
    opens = prices * (1 + np.random.normal(0, 0.002, n))

    test_data = pd.DataFrame({
        'open': opens,
        'high': highs,
        'low': lows,
        'close': prices,
        'volume': base_volume
    })

    strategy = VwapDeviationReversionStrategy()
    all_signals = []
    min_bars = 35  # vwap_window(20) + rsi_period(14) + buffer

    print("=" * 65)
    print("VWAP Deviation Reversion Strategy - Expanding Window Backtest")
    print("=" * 65)
    print(f"Bars: {n} | Min window: {min_bars} | Symbol: BTCUSDT")
    print(f"Params: vwap_window={strategy.vwap_window}, "
          f"zscore_thresh={strategy.zscore_threshold}, "
          f"vol_confirm={strategy.volume_confirm_mult}x, "
          f"tp={strategy.tp_atr_mult}x ATR, sl={strategy.sl_atr_mult}x ATR")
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
        print("\n  (No signals generated - VWAP deviation conditions are selective)")
    print("\n" + "=" * 65)
