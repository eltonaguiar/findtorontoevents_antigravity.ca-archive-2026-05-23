"""
Smart Money Flow (MFI) Divergence Strategy
===========================================

Created by: gemini_pro
Date: 2026-02-26
Baby Strat #12

Strategy Logic:
- Calculate Money Flow Index (14-period) -- like RSI but volume-weighted
- Find price pivots (local lows/highs over 10-bar windows)
- Detect hidden divergences between price and MFI:
  - Bullish: price makes lower low, MFI makes higher low (smart money accumulating)
  - Bearish: price makes higher high, MFI makes lower high (smart money distributing)
- BUY: bullish MFI divergence + MFI < 40 + price > 200-bar SMA
- SELL: bearish MFI divergence + MFI > 60 + price < 200-bar SMA
- TP: 2.5x ATR, SL: 1.5x ATR

Unique Value Proposition:
MFI divergences reveal institutional accumulation/distribution that pure price
action cannot detect. When price makes lower lows but money flow makes higher
lows, it means large players are buying into weakness -- a strong contrarian
signal. The 200-bar SMA trend filter ensures we only trade with the macro trend.

Academic backing: Quong & Satchell (1993) on MFI construction. Divergence
concept: Andrew Cardwell's refinement of Wilder's RSI divergence framework.
Volume-price divergence: Blume, Easley & O'Hara (1994) "Market Statistics and
Technical Analysis: The Role of Volume."

Parameters (5): mfi_period=14, pivot_window=10, mfi_buy_threshold=40,
                mfi_sell_threshold=60, sma_trend_period=200
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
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


class SmartMoneyFlowDivergenceStrategy:
    """
    Smart Money Flow (MFI) Divergence Strategy

    Detects divergences between price pivots and Money Flow Index pivots.
    When price and MFI disagree, it signals institutional accumulation
    (bullish divergence) or distribution (bearish divergence).

    Logic:
    - MFI = 100 - (100 / (1 + Positive MF / Negative MF))
    - Find local pivot lows and highs using rolling windows
    - Bullish divergence: price lower low + MFI higher low
    - Bearish divergence: price higher high + MFI lower high
    - Trend filter: only BUY above 200-bar SMA, only SELL below
    - Confidence weighted by divergence magnitude (MFI vs price disagreement)
    """

    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize with parameters.

        Args:
            params: Dictionary with keys like 'mfi_period', 'pivot_window', etc.
        """
        self.params = params or {}
        self.mfi_period = self.params.get('mfi_period', 14)
        self.pivot_window = self.params.get('pivot_window', 10)
        self.mfi_buy_threshold = self.params.get('mfi_buy_threshold', 40)
        self.mfi_sell_threshold = self.params.get('mfi_sell_threshold', 60)
        self.sma_trend_period = self.params.get('sma_trend_period', 200)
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
        min_bars = max(
            self.sma_trend_period + 10,
            self.mfi_period + self.pivot_window * 3,
            self.atr_period + 5
        )
        if len(data) < min_bars:
            return []

        # Calculate indicators
        mfi = self._calculate_mfi(data)
        sma = data['close'].rolling(window=self.sma_trend_period, min_periods=self.sma_trend_period).mean()
        atr = self._calculate_atr(data)

        idx = len(data) - 1

        if np.isnan(mfi.iloc[idx]) or np.isnan(sma.iloc[idx]) or np.isnan(atr.iloc[idx]):
            return []

        current_price = float(data['close'].iloc[idx])
        current_mfi = float(mfi.iloc[idx])
        current_sma = float(sma.iloc[idx])
        current_atr = float(atr.iloc[idx])

        signals = []

        # --- Find pivot lows and highs ---
        price_pivot_lows = self._find_pivot_lows(data['close'], self.pivot_window)
        price_pivot_highs = self._find_pivot_highs(data['close'], self.pivot_window)
        mfi_pivot_lows = self._find_pivot_lows(mfi, self.pivot_window)
        mfi_pivot_highs = self._find_pivot_highs(mfi, self.pivot_window)

        # --- Check for bullish divergence (price lower low, MFI higher low) ---
        bullish_div, bull_div_magnitude = self._check_bullish_divergence(
            price_pivot_lows, mfi_pivot_lows, data['close'], mfi, idx
        )

        # --- Check for bearish divergence (price higher high, MFI lower high) ---
        bearish_div, bear_div_magnitude = self._check_bearish_divergence(
            price_pivot_highs, mfi_pivot_highs, data['close'], mfi, idx
        )

        # --- BUY: bullish MFI divergence + MFI in accumulation + uptrend ---
        if bullish_div and current_mfi < self.mfi_buy_threshold and current_price > current_sma:
            # Confidence: higher divergence magnitude = more institutional accumulation
            mfi_zone_score = (self.mfi_buy_threshold - current_mfi) / self.mfi_buy_threshold
            div_score = min(1.0, bull_div_magnitude / 20.0)  # Normalize MFI divergence
            confidence = 0.55 * div_score + 0.45 * mfi_zone_score
            confidence = float(np.clip(confidence, 0.05, 0.95))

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
                    f"Smart Money Accumulation: bullish MFI divergence "
                    f"(magnitude={bull_div_magnitude:.1f}), MFI={current_mfi:.1f} "
                    f"< {self.mfi_buy_threshold} (accumulation zone), "
                    f"price ${current_price:,.2f} > SMA200 ${current_sma:,.2f}"
                )
            ))

        # --- SELL: bearish MFI divergence + MFI in distribution + downtrend ---
        elif bearish_div and current_mfi > self.mfi_sell_threshold and current_price < current_sma:
            mfi_zone_score = (current_mfi - self.mfi_sell_threshold) / (100 - self.mfi_sell_threshold)
            div_score = min(1.0, bear_div_magnitude / 20.0)
            confidence = 0.55 * div_score + 0.45 * mfi_zone_score
            confidence = float(np.clip(confidence, 0.05, 0.95))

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
                    f"Smart Money Distribution: bearish MFI divergence "
                    f"(magnitude={bear_div_magnitude:.1f}), MFI={current_mfi:.1f} "
                    f"> {self.mfi_sell_threshold} (distribution zone), "
                    f"price ${current_price:,.2f} < SMA200 ${current_sma:,.2f}"
                )
            ))

        return signals

    def _calculate_mfi(self, data: pd.DataFrame) -> pd.Series:
        """
        Calculate Money Flow Index.

        MFI is like RSI but volume-weighted:
        - Typical Price = (H + L + C) / 3
        - Raw Money Flow = Typical Price * Volume
        - Positive MF = sum of Raw MF when TP > previous TP (over period)
        - Negative MF = sum of Raw MF when TP < previous TP
        - MFI = 100 - (100 / (1 + Positive MF / Negative MF))
        """
        typical_price = (data['high'] + data['low'] + data['close']) / 3.0
        raw_money_flow = typical_price * data['volume']

        # Determine positive/negative flow
        tp_diff = typical_price.diff()
        positive_flow = raw_money_flow.where(tp_diff > 0, 0.0)
        negative_flow = raw_money_flow.where(tp_diff < 0, 0.0)

        # Sum over rolling window
        positive_mf = positive_flow.rolling(window=self.mfi_period, min_periods=self.mfi_period).sum()
        negative_mf = negative_flow.rolling(window=self.mfi_period, min_periods=self.mfi_period).sum()

        # Avoid division by zero
        money_ratio = positive_mf / negative_mf.replace(0, 1e-10)
        mfi = 100.0 - (100.0 / (1.0 + money_ratio))

        return mfi

    def _find_pivot_lows(
        self, series: pd.Series, window: int
    ) -> List[Tuple[int, float]]:
        """
        Find local pivot lows: points lower than all neighbors within window.
        Returns list of (index, value) tuples.
        """
        pivots = []
        values = series.values
        for i in range(window, len(values) - window):
            if np.isnan(values[i]):
                continue
            left_slice = values[max(0, i - window):i]
            right_slice = values[i + 1:i + window + 1]
            # Remove NaNs
            left_valid = left_slice[~np.isnan(left_slice)]
            right_valid = right_slice[~np.isnan(right_slice)]
            if len(left_valid) == 0 or len(right_valid) == 0:
                continue
            if values[i] <= np.min(left_valid) and values[i] <= np.min(right_valid):
                pivots.append((i, float(values[i])))
        return pivots

    def _find_pivot_highs(
        self, series: pd.Series, window: int
    ) -> List[Tuple[int, float]]:
        """
        Find local pivot highs: points higher than all neighbors within window.
        Returns list of (index, value) tuples.
        """
        pivots = []
        values = series.values
        for i in range(window, len(values) - window):
            if np.isnan(values[i]):
                continue
            left_slice = values[max(0, i - window):i]
            right_slice = values[i + 1:i + window + 1]
            left_valid = left_slice[~np.isnan(left_slice)]
            right_valid = right_slice[~np.isnan(right_slice)]
            if len(left_valid) == 0 or len(right_valid) == 0:
                continue
            if values[i] >= np.max(left_valid) and values[i] >= np.max(right_valid):
                pivots.append((i, float(values[i])))
        return pivots

    def _check_bullish_divergence(
        self,
        price_lows: List[Tuple[int, float]],
        mfi_lows: List[Tuple[int, float]],
        price_series: pd.Series,
        mfi_series: pd.Series,
        current_idx: int
    ) -> Tuple[bool, float]:
        """
        Check for bullish divergence: price lower low + MFI higher low.

        Returns (is_divergent, magnitude).
        Magnitude = how much MFI diverges from price direction (in MFI points).
        """
        # Need at least 2 recent price pivot lows
        recent_price_lows = [
            (i, v) for i, v in price_lows
            if i <= current_idx and i >= current_idx - 60
        ]
        if len(recent_price_lows) < 2:
            return False, 0.0

        # Take the two most recent
        recent_price_lows = sorted(recent_price_lows, key=lambda x: x[0])
        pl1_idx, pl1_val = recent_price_lows[-2]
        pl2_idx, pl2_val = recent_price_lows[-1]

        # Price must make a lower low
        if pl2_val >= pl1_val:
            return False, 0.0

        # Find MFI values at those same indices (or nearest MFI pivot lows)
        mfi_at_pl1 = self._nearest_mfi_pivot_value(mfi_lows, pl1_idx, window=self.pivot_window)
        mfi_at_pl2 = self._nearest_mfi_pivot_value(mfi_lows, pl2_idx, window=self.pivot_window)

        if mfi_at_pl1 is None or mfi_at_pl2 is None:
            # Fallback: use raw MFI values at those bar indices
            if pl1_idx < len(mfi_series) and pl2_idx < len(mfi_series):
                mfi_at_pl1 = float(mfi_series.iloc[pl1_idx])
                mfi_at_pl2 = float(mfi_series.iloc[pl2_idx])
                if np.isnan(mfi_at_pl1) or np.isnan(mfi_at_pl2):
                    return False, 0.0
            else:
                return False, 0.0

        # MFI must make a higher low (divergence)
        if mfi_at_pl2 <= mfi_at_pl1:
            return False, 0.0

        magnitude = mfi_at_pl2 - mfi_at_pl1  # How much MFI diverges
        return True, magnitude

    def _check_bearish_divergence(
        self,
        price_highs: List[Tuple[int, float]],
        mfi_highs: List[Tuple[int, float]],
        price_series: pd.Series,
        mfi_series: pd.Series,
        current_idx: int
    ) -> Tuple[bool, float]:
        """
        Check for bearish divergence: price higher high + MFI lower high.

        Returns (is_divergent, magnitude).
        """
        recent_price_highs = [
            (i, v) for i, v in price_highs
            if i <= current_idx and i >= current_idx - 60
        ]
        if len(recent_price_highs) < 2:
            return False, 0.0

        recent_price_highs = sorted(recent_price_highs, key=lambda x: x[0])
        ph1_idx, ph1_val = recent_price_highs[-2]
        ph2_idx, ph2_val = recent_price_highs[-1]

        # Price must make a higher high
        if ph2_val <= ph1_val:
            return False, 0.0

        # Find MFI values at those indices
        mfi_at_ph1 = self._nearest_mfi_pivot_value(mfi_highs, ph1_idx, window=self.pivot_window)
        mfi_at_ph2 = self._nearest_mfi_pivot_value(mfi_highs, ph2_idx, window=self.pivot_window)

        if mfi_at_ph1 is None or mfi_at_ph2 is None:
            if ph1_idx < len(mfi_series) and ph2_idx < len(mfi_series):
                mfi_at_ph1 = float(mfi_series.iloc[ph1_idx])
                mfi_at_ph2 = float(mfi_series.iloc[ph2_idx])
                if np.isnan(mfi_at_ph1) or np.isnan(mfi_at_ph2):
                    return False, 0.0
            else:
                return False, 0.0

        # MFI must make a lower high (divergence)
        if mfi_at_ph2 >= mfi_at_ph1:
            return False, 0.0

        magnitude = mfi_at_ph1 - mfi_at_ph2
        return True, magnitude

    def _nearest_mfi_pivot_value(
        self,
        mfi_pivots: List[Tuple[int, float]],
        target_idx: int,
        window: int
    ) -> Optional[float]:
        """Find the MFI pivot value nearest to a given bar index."""
        candidates = [
            (i, v) for i, v in mfi_pivots
            if abs(i - target_idx) <= window
        ]
        if not candidates:
            return None
        # Return the closest one
        closest = min(candidates, key=lambda x: abs(x[0] - target_idx))
        return closest[1]

    def _calculate_atr(self, data: pd.DataFrame) -> pd.Series:
        """Calculate Average True Range."""
        high = data['high']
        low = data['low']
        close = data['close']
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=self.atr_period, min_periods=1).mean()
        return atr


# ==============================================================================
# TESTING - Required: Verify your strategy works
# ==============================================================================

if __name__ == "__main__":
    """Expanding-window backtest with synthetic data."""

    np.random.seed(42)
    n = 400  # Need more bars for 200-period SMA

    # Generate synthetic OHLCV data with divergence-friendly patterns
    # Phase 1 (0-150): uptrend (above SMA200) with pullbacks
    # Phase 2 (150-250): distribution top with bearish divergence setup
    # Phase 3 (250-400): downtrend (below SMA200) with accumulation bottoms
    prices = np.zeros(n)
    prices[0] = 50000.0

    for i in range(1, n):
        if i < 150:
            # Uptrend with oscillation (pullbacks create pivot lows)
            trend = 30
            cycle = 800 * np.sin(i * 0.08)
            prices[i] = prices[i - 1] + trend + np.random.normal(0, 200)
            if i % 25 == 0:
                prices[i] -= 600  # Create pullback lows
        elif i < 250:
            # Distribution: price makes higher highs but on declining volume/flow
            trend = 15
            cycle = 1000 * np.sin(i * 0.06)
            prices[i] = prices[i - 1] + trend + np.random.normal(0, 300)
            if i % 20 == 0:
                prices[i] += 500  # Create higher highs
        else:
            # Downtrend with accumulation bottoms
            trend = -25
            prices[i] = prices[i - 1] + trend + np.random.normal(0, 250)
            if i % 30 == 0:
                prices[i] -= 700  # Create lower lows (price), but volume rising

    # Generate volume: declining during distribution, rising during accumulation
    volume = np.random.uniform(200, 800, n)
    for i in range(150, 250):
        # Distribution phase: declining volume on each new high
        volume[i] *= max(0.3, 1.0 - (i - 150) / 200)
    for i in range(300, 400):
        # Accumulation phase: rising volume on each new low
        volume[i] *= min(3.0, 1.0 + (i - 300) / 100)

    test_data = pd.DataFrame({
        'open': prices * (1 + np.random.normal(0, 0.001, n)),
        'high': prices * (1 + np.abs(np.random.normal(0, 0.012, n))),
        'low': prices * (1 - np.abs(np.random.normal(0, 0.012, n))),
        'close': prices,
        'volume': volume
    })

    strategy = SmartMoneyFlowDivergenceStrategy()
    all_signals = []
    min_bars = 220  # Need enough for 200-bar SMA

    for end_idx in range(min_bars, len(test_data)):
        window = test_data.iloc[:end_idx + 1]
        sigs = strategy.generate_signals(window, symbol="BTCUSDT")
        for s in sigs:
            all_signals.append((end_idx, s))

    # Print results
    buy_count = sum(1 for _, s in all_signals if s.direction == "BUY")
    sell_count = sum(1 for _, s in all_signals if s.direction == "SELL")
    print(f"=== Smart Money Flow Divergence Strategy ===")
    print(f"Bars analyzed: {n - min_bars}")
    print(f"Total signals: {len(all_signals)} (BUY: {buy_count}, SELL: {sell_count})")
    print(f"Signal rate: {len(all_signals) / (n - min_bars) * 100:.1f}%")

    if all_signals:
        avg_conf = np.mean([s.confidence for _, s in all_signals])
        print(f"Avg confidence: {avg_conf:.3f}")

    for bar_idx, sig in all_signals[:5]:
        print(f"\n  Bar {bar_idx}: {sig.direction} {sig.symbol}")
        print(f"    Confidence: {sig.confidence:.1%}")
        print(f"    Entry: ${sig.entry_price:,.2f}")
        print(f"    TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"    Reason: {sig.reason}")

    if len(all_signals) > 5:
        print(f"\n  ... and {len(all_signals) - 5} more signals")
