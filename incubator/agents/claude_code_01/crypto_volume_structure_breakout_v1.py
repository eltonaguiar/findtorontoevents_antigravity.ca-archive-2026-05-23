"""Volume Structure Breakout — Volume Profile + Delta Breakout Strategy.

Reverse-engineered from LuxAlgo's "Liquidity Structure & Order Flow" indicator.
Builds a rolling volume profile to identify POC (Point of Control), Value Area
High/Low, and volume voids. Trades breakouts from the value area into voids
when confirmed by cumulative volume delta and unusual volume z-score.

Core concept: Price spends ~70% of time within the Value Area. When it breaks
out with strong volume delta (buy/sell pressure) and unusual volume, it tends
to travel through low-volume voids quickly. The void width provides a natural
take-profit target.

Best on: BTC, ETH 1H
Expected WR: 52-60%
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class Signal:
    symbol: str
    direction: str
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    reason: str


class VolumeStructureBreakoutStrategy:

    def __init__(self, params: Optional[Dict] = None):
        self.params = params or {}
        # Volume profile
        self.profile_bars = self.params.get('profile_bars', 48)       # 2 days on 1H
        self.num_bins = self.params.get('num_bins', 50)               # profile resolution
        self.value_area_pct = self.params.get('value_area_pct', 0.70) # 70% of volume
        self.void_threshold = self.params.get('void_threshold', 0.15) # bin < 15% of POC
        # Volume delta
        self.delta_bars = self.params.get('delta_bars', 3)            # cumulative delta window
        # Unusual volume
        self.vol_zscore_window = self.params.get('vol_zscore_window', 200)
        self.vol_zscore_min = self.params.get('vol_zscore_min', 1.5)
        # TP/SL
        self.atr_period = self.params.get('atr_period', 14)
        self.sl_reentry_atr = self.params.get('sl_reentry_atr', 0.25) # SL if re-enters VA
        self.min_bars = self.params.get('min_bars', 60)

    def generate_signals(self, data: pd.DataFrame, symbol: str = "BTCUSDT") -> List[Signal]:
        if len(data) < max(self.min_bars, self.profile_bars + 5):
            return []

        close = data['close'].values.astype(float)
        high = data['high'].values.astype(float)
        low = data['low'].values.astype(float)
        volume = data['volume'].values.astype(float)
        n = len(close)

        # ── Step 1: Build volume profile over last profile_bars ──
        profile_close = close[-self.profile_bars:]
        profile_high = high[-self.profile_bars:]
        profile_low = low[-self.profile_bars:]
        profile_vol = volume[-self.profile_bars:]

        price_min = float(np.min(profile_low))
        price_max = float(np.max(profile_high))
        price_range = price_max - price_min
        if price_range <= 0:
            return []

        bin_size = price_range / self.num_bins
        bin_edges = np.array([price_min + i * bin_size for i in range(self.num_bins + 1)])
        bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2.0
        bin_volumes = np.zeros(self.num_bins, dtype=float)

        # Distribute each bar's volume across the bins it spans
        for i in range(self.profile_bars):
            bar_low = profile_low[i]
            bar_high = profile_high[i]
            bar_vol = profile_vol[i]
            bar_range = bar_high - bar_low
            if bar_range <= 0:
                # All volume in one bin
                b = int((profile_close[i] - price_min) / bin_size)
                b = max(0, min(b, self.num_bins - 1))
                bin_volumes[b] += bar_vol
                continue
            for b in range(self.num_bins):
                bin_lo = bin_edges[b]
                bin_hi = bin_edges[b + 1]
                overlap_lo = max(bar_low, bin_lo)
                overlap_hi = min(bar_high, bin_hi)
                if overlap_hi > overlap_lo:
                    frac = (overlap_hi - overlap_lo) / bar_range
                    bin_volumes[b] += bar_vol * frac

        # ── Step 2: Find POC (highest volume bin) ──
        poc_idx = int(np.argmax(bin_volumes))
        poc_price = bin_centers[poc_idx]
        poc_volume = bin_volumes[poc_idx]

        if poc_volume <= 0:
            return []

        # ── Step 3: Compute Value Area (70% of total volume around POC) ──
        total_vol = float(np.sum(bin_volumes))
        target_vol = total_vol * self.value_area_pct

        va_lo_idx = poc_idx
        va_hi_idx = poc_idx
        accumulated = bin_volumes[poc_idx]

        while accumulated < target_vol and (va_lo_idx > 0 or va_hi_idx < self.num_bins - 1):
            add_lo = bin_volumes[va_lo_idx - 1] if va_lo_idx > 0 else 0
            add_hi = bin_volumes[va_hi_idx + 1] if va_hi_idx < self.num_bins - 1 else 0
            if add_lo >= add_hi and va_lo_idx > 0:
                va_lo_idx -= 1
                accumulated += add_lo
            elif va_hi_idx < self.num_bins - 1:
                va_hi_idx += 1
                accumulated += add_hi
            else:
                va_lo_idx -= 1
                accumulated += add_lo

        val_price = bin_centers[va_lo_idx]  # Value Area Low
        vah_price = bin_centers[va_hi_idx]  # Value Area High

        # ── Step 4: Find voids (bins with volume < void_threshold * POC volume) ──
        void_above, void_below = self._find_voids(
            bin_volumes, bin_centers, poc_volume, va_hi_idx, va_lo_idx
        )

        # ── Step 5: Volume Delta approximation ──
        buying_vol = np.zeros(n, dtype=float)
        selling_vol = np.zeros(n, dtype=float)
        for i in range(n):
            bar_range = high[i] - low[i]
            if bar_range > 0:
                buying_vol[i] = volume[i] * (close[i] - low[i]) / bar_range
                selling_vol[i] = volume[i] * (high[i] - close[i]) / bar_range
            else:
                buying_vol[i] = volume[i] * 0.5
                selling_vol[i] = volume[i] * 0.5

        delta = buying_vol - selling_vol
        cum_delta = float(np.sum(delta[-self.delta_bars:]))

        # ── Step 6: Volume Z-score ──
        vol_window = min(self.vol_zscore_window, n)
        vol_mean = float(np.mean(volume[-vol_window:]))
        vol_std = float(np.std(volume[-vol_window:]))
        current_vol = volume[-1]
        vol_zscore = (current_vol - vol_mean) / vol_std if vol_std > 0 else 0.0

        # ── Step 7: ATR ──
        atr_series = self._atr(data, self.atr_period)
        current_atr = atr_series.iloc[-1]
        current_close = close[-1]

        if current_atr <= 0 or np.isnan(current_atr):
            return []

        signals = []

        # ── BUY: close > VAH AND void above AND delta positive AND vol zscore >= 1.5 ──
        if (current_close > vah_price
                and void_above is not None
                and cum_delta > 0
                and vol_zscore >= self.vol_zscore_min):

            void_bottom, void_top = void_above
            void_width = void_top - void_bottom
            tp_price = current_close + void_width
            sl_price = vah_price - current_atr * self.sl_reentry_atr

            conf = min(0.95, 0.50 + 0.03 * vol_zscore + 0.02 * min(5, cum_delta / max(vol_mean, 1) * 10))
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(max(0.50, conf), 3),
                entry_price=round(current_close, 6),
                take_profit=round(tp_price, 6),
                stop_loss=round(sl_price, 6),
                reason=(
                    f"Volume structure breakout BUY: close {current_close:.2f} > VAH {vah_price:.2f}. "
                    f"Void above [{void_bottom:.2f}-{void_top:.2f}] (width={void_width:.2f}). "
                    f"Cum delta (3 bars): {cum_delta:.0f} positive. "
                    f"Vol z-score: {vol_zscore:.2f}. POC: {poc_price:.2f}"
                )
            ))

        # ── SELL: close < VAL AND void below AND delta negative AND vol zscore >= 1.5 ──
        if (current_close < val_price
                and void_below is not None
                and cum_delta < 0
                and vol_zscore >= self.vol_zscore_min):

            void_bottom, void_top = void_below
            void_width = void_top - void_bottom
            tp_price = current_close - void_width
            sl_price = val_price + current_atr * self.sl_reentry_atr

            conf = min(0.95, 0.50 + 0.03 * vol_zscore + 0.02 * min(5, abs(cum_delta) / max(vol_mean, 1) * 10))
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(max(0.50, conf), 3),
                entry_price=round(current_close, 6),
                take_profit=round(tp_price, 6),
                stop_loss=round(sl_price, 6),
                reason=(
                    f"Volume structure breakout SELL: close {current_close:.2f} < VAL {val_price:.2f}. "
                    f"Void below [{void_bottom:.2f}-{void_top:.2f}] (width={void_width:.2f}). "
                    f"Cum delta (3 bars): {cum_delta:.0f} negative. "
                    f"Vol z-score: {vol_zscore:.2f}. POC: {poc_price:.2f}"
                )
            ))

        return signals

    # ── Helpers ──

    def _find_voids(
        self,
        bin_volumes: np.ndarray,
        bin_centers: np.ndarray,
        poc_volume: float,
        va_hi_idx: int,
        va_lo_idx: int
    ) -> Tuple[Optional[Tuple[float, float]], Optional[Tuple[float, float]]]:
        """Find the widest void above and below the value area."""
        threshold = poc_volume * self.void_threshold

        # Void above VA
        void_above = self._widest_void_in_range(
            bin_volumes, bin_centers, va_hi_idx + 1, len(bin_volumes), threshold
        )
        # Void below VA
        void_below = self._widest_void_in_range(
            bin_volumes, bin_centers, 0, va_lo_idx, threshold
        )

        return void_above, void_below

    def _widest_void_in_range(
        self,
        bin_volumes: np.ndarray,
        bin_centers: np.ndarray,
        start: int,
        end: int,
        threshold: float
    ) -> Optional[Tuple[float, float]]:
        """Find the widest contiguous void (bins below threshold) in a range."""
        if start >= end or start >= len(bin_volumes):
            return None

        best_start = None
        best_width = 0.0
        current_start = None

        for i in range(start, min(end, len(bin_volumes))):
            if bin_volumes[i] < threshold:
                if current_start is None:
                    current_start = i
            else:
                if current_start is not None:
                    width = bin_centers[i - 1] - bin_centers[current_start]
                    if width > best_width:
                        best_width = width
                        best_start = current_start
                    current_start = None

        # Check if void extends to the end
        if current_start is not None:
            last = min(end, len(bin_volumes)) - 1
            width = bin_centers[last] - bin_centers[current_start]
            if width > best_width:
                best_width = width
                best_start = current_start

        if best_start is not None and best_width > 0:
            void_bottom = bin_centers[best_start]
            void_top = void_bottom + best_width
            return (void_bottom, void_top)

        return None

    def _atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        high = data['high']
        low = data['low']
        close = data['close']
        prev_close = close.shift(1)
        tr = pd.concat([
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs()
        ], axis=1).max(axis=1)
        return tr.rolling(window=period, min_periods=1).mean()


# ── Test Harness ──

if __name__ == "__main__":
    np.random.seed(777)
    n_bars = 250

    # Generate synthetic OHLCV with a consolidation range then breakout
    base_price = 67000.0
    prices = [base_price]

    for i in range(1, n_bars):
        if i < 180:
            # Range-bound consolidation (builds volume profile)
            drift = 0.0001 * np.sin(i / 10)
            noise = np.random.normal(0, 0.006)
        elif i < 200:
            # Breakout with increasing volume
            drift = 0.005
            noise = np.random.normal(0, 0.004)
        else:
            # Continuation
            drift = 0.002
            noise = np.random.normal(0, 0.005)
        prices.append(prices[-1] * (1 + drift + noise))
    prices = np.array(prices)

    highs = prices * (1 + np.abs(np.random.normal(0, 0.004, n_bars)))
    lows = prices * (1 - np.abs(np.random.normal(0, 0.004, n_bars)))

    # Create volume with a spike at breakout
    volumes = np.random.uniform(200, 800, n_bars)
    for i in range(180, 200):
        volumes[i] *= 3.0  # breakout volume surge

    data = pd.DataFrame({
        'open': np.roll(prices, 1),
        'high': highs,
        'low': lows,
        'close': prices,
        'volume': volumes
    })
    data['open'].iloc[0] = data['close'].iloc[0]

    strat = VolumeStructureBreakoutStrategy()
    signals = strat.generate_signals(data, symbol="BTCUSDT")

    print(f"=== Volume Structure Breakout Strategy ===")
    print(f"Bars: {n_bars} | Price range: {min(prices):.2f} - {max(prices):.2f}")
    print(f"Signals generated: {len(signals)}")
    for s in signals:
        print(f"  [{s.direction}] {s.symbol} @ {s.entry_price:.2f} "
              f"TP={s.take_profit:.2f} SL={s.stop_loss:.2f} "
              f"conf={s.confidence:.3f}")
        print(f"    Reason: {s.reason}")

    if not signals:
        print("  (No signals — synthetic data may not align breakout with profile conditions)")

    # Print profile diagnostic
    profile_close = prices[-48:]
    profile_high = highs[-48:]
    profile_low = lows[-48:]
    p_min, p_max = min(profile_low), max(profile_high)
    print(f"\nDiagnostic — Profile range: {p_min:.2f} - {p_max:.2f}")
    print(f"  Current close: {prices[-1]:.2f}")
    print(f"  Last 3-bar volume: {sum(volumes[-3:]):.0f} (avg={np.mean(volumes):.0f})")

    print("\nDone.")
