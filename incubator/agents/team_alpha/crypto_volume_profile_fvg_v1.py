"""
Volume Profile Fair Value Gap (FVG) Strategy - Baby Strat v1
============================================================

Baby Strat: Volume Profile FVG v1
Author: Team Alpha
Location: incubator/agents/team_alpha/crypto_volume_profile_fvg_v1.py

STRATEGY CONCEPT:
This strategy fills a WHITE SPACE by combining Volume Profile (Point of Control) 
with Fair Value Gap detection for precise entries at high-probability levels.

VOLUME PROFILE EXPLAINED:
Volume Profile shows where most trading activity occurred over a period. 
- Point of Control (POC): Price level with the HIGHEST volume
- High Volume Nodes (HVN): Areas with significant volume interest
- POC acts as a magnet - price often revisits this level

FAIR VALUE GAP (FVG) EXPLAINED:
FVGs are price gaps that occur when:
- Gap Up: Current low > previous high (bullish gap - void below)
- Gap Down: Current high < previous low (bearish gap - void above)
Price often returns to fill these gaps, especially at key volume levels.

WHY THIS OUTPERFORMS EXISTING STRATEGIES:
- Existing "Smart Money FVG" strategies don't consider volume context
- POC acts as a magnet for price - combining with FVG = higher probability
- Combines two institutional concepts: volume profile + FVG
- Neutral RSI zone (40-60) avoids extreme conditions

CORE LOGIC:
1. Build simple volume profile over 50 periods
2. Identify Point of Control (POC) = price level with highest volume
3. Detect Fair Value Gaps with volume spike confirmation
4. Entry: Price returns to POC after FVG formation (retest of high-volume node)
5. Confirmation: RSI(14) between 40-60 (momentum neutral, not overbought/oversold)
6. Exit: TP at FVG fill, SL beyond POC with buffer
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

# These imports are provided by the incubator
# from incubator.shared_infra.data_bridge import MarketDataSnapshot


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


@dataclass
class VolumeProfile:
    """Volume profile data structure - simplified POC calculation."""
    poc_price: float          # Point of Control price (highest volume)
    poc_volume: float         # Volume at POC
    price_bins: np.ndarray    # Price bins (10 levels)
    volume_bins: np.ndarray   # Volume per bin


class VolumeProfileFVGStrategy:
    """
    Volume Profile Fair Value Gap Strategy
    
    Combines Volume Profile POC analysis with Fair Value Gap detection
    to identify high-probability entries at institutional volume levels.
    
    Parameters:
    - profile_periods: Number of bars for volume profile (default: 50)
    - volume_spike_mult: Multiplier for volume spike detection (default: 2.0)
    - rsi_lower: Lower RSI bound for neutral zone (default: 40)
    - rsi_upper: Upper RSI bound for neutral zone (default: 60)
    - tp_fvg_fill: Take profit when FVG is filled (default: True)
    - sl_poc_buffer: Stop loss buffer beyond POC as decimal (default: 0.005 = 0.5%)
    """
    
    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize strategy with parameters.
        
        Args:
            params: Dict with strategy parameters
        """
        self.params = params or {}
        
        # Volume Profile Parameters
        self.profile_periods = self.params.get('profile_periods', 50)
        self.num_bins = 10  # Fixed at 10 levels for simplified volume profile
        
        # FVG Detection Parameters
        self.volume_spike_mult = self.params.get('volume_spike_mult', 2.0)
        self.rsi_period = 14
        self.rsi_lower = self.params.get('rsi_lower', 40)
        self.rsi_upper = self.params.get('rsi_upper', 60)
        
        # Risk Management Parameters
        self.tp_fvg_fill = self.params.get('tp_fvg_fill', True)
        self.sl_poc_buffer = self.params.get('sl_poc_buffer', 0.005)  # 0.5%
    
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
        min_bars = max(self.profile_periods, self.rsi_period) + 5
        if len(data) < min_bars:
            return []  # Not enough data
        
        current_idx = len(data) - 1
        current_bar = data.iloc[current_idx]
        current_price = current_bar['close']
        
        # Calculate RSI
        rsi_series = self._calculate_rsi(data['close'], self.rsi_period)
        current_rsi = rsi_series.iloc[-1]
        
        # Check RSI is in neutral zone (40-60)
        if not (self.rsi_lower < current_rsi < self.rsi_upper):
            return []  # RSI not in neutral zone
        
        # Calculate Volume Profile over lookback period
        vp_data = data.iloc[-self.profile_periods:]
        volume_profile = self._calculate_volume_profile(vp_data)
        poc_price = volume_profile.poc_price
        
        # Check if price is near POC (retest condition)
        # Price should be within 0.5% of POC
        price_near_poc = abs(current_price - poc_price) / poc_price < 0.005
        
        if not price_near_poc:
            return []  # Price not retesting POC
        
        # Detect FVG with volume spike
        fvg_detected, fvg_type, fvg_info = self._detect_fvg_with_volume(data)
        
        if not fvg_detected:
            return []  # No FVG detected
        
        # Volume spike check
        avg_volume = data['volume'].iloc[-20:].mean()
        current_volume = current_bar['volume']
        volume_spike = current_volume > (avg_volume * self.volume_spike_mult)
        
        if not volume_spike:
            return []  # No volume spike
        
        signals = []
        
        # === BUY SIGNAL: Bullish FVG + Price at POC + RSI neutral ===
        # Bullish FVG: Price gapped down, now returning to POC to fill gap
        if fvg_type == 'bullish':
            confidence = self._calculate_confidence(
                current_rsi, volume_spike, current_volume, avg_volume
            )
            
            # Take Profit: Fill the FVG (gap fill level)
            take_profit = fvg_info['gap_fill_level']
            
            # Stop Loss: Beyond POC with buffer
            stop_loss = poc_price * (1 - self.sl_poc_buffer)
            
            signals.append(Signal(
                symbol=symbol,
                direction="BUY",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(take_profit, 2),
                stop_loss=round(stop_loss, 2),
                reason=(
                    f"Bullish FVG retest at POC | "
                    f"POC: ${poc_price:,.2f} | "
                    f"RSI: {current_rsi:.1f} | "
                    f"Vol: {current_volume/avg_volume:.1f}x"
                )
            ))
        
        # === SELL SIGNAL: Bearish FVG + Price at POC + RSI neutral ===
        # Bearish FVG: Price gapped up, now returning to POC to fill gap
        elif fvg_type == 'bearish':
            confidence = self._calculate_confidence(
                current_rsi, volume_spike, current_volume, avg_volume
            )
            
            # Take Profit: Fill the FVG (gap fill level)
            take_profit = fvg_info['gap_fill_level']
            
            # Stop Loss: Beyond POC with buffer
            stop_loss = poc_price * (1 + self.sl_poc_buffer)
            
            signals.append(Signal(
                symbol=symbol,
                direction="SELL",
                confidence=round(confidence, 3),
                entry_price=round(current_price, 2),
                take_profit=round(take_profit, 2),
                stop_loss=round(stop_loss, 2),
                reason=(
                    f"Bearish FVG retest at POC | "
                    f"POC: ${poc_price:,.2f} | "
                    f"RSI: {current_rsi:.1f} | "
                    f"Vol: {current_volume/avg_volume:.1f}x"
                )
            ))
        
        return signals
    
    def _calculate_volume_profile(self, data: pd.DataFrame) -> VolumeProfile:
        """
        Calculate simplified Volume Profile with 10 price bins.
        
        VOLUME PROFILE CONCEPT:
        - Divides price range into 10 equal bins (levels)
        - Sums volume for each price bin
        - Point of Control (POC) = bin with highest volume
        
        This simplified approach uses typical price (average of high, low, close)
        and assigns volume to price bins. The POC acts as a key support/resistance
        level that price frequently revisits.
        
        Args:
            data: DataFrame with [high, low, close, volume]
            
        Returns:
            VolumeProfile object with POC and binned data
        """
        # Get price range
        price_low = data['low'].min()
        price_high = data['high'].max()
        
        # Calculate typical price for each bar
        typical_price = (data['high'] + data['low'] + data['close']) / 3
        
        # Create 10 price bins
        price_bins = np.linspace(price_low, price_high, self.num_bins + 1)
        bin_centers = (price_bins[:-1] + price_bins[1:]) / 2
        
        # Calculate volume per bin using histogram
        volume_bins, _ = np.histogram(typical_price, bins=price_bins, weights=data['volume'])
        
        # Find POC (Point of Control) - bin with highest volume
        poc_idx = np.argmax(volume_bins)
        poc_price = bin_centers[poc_idx]
        poc_volume = volume_bins[poc_idx]
        
        return VolumeProfile(
            poc_price=poc_price,
            poc_volume=poc_volume,
            price_bins=price_bins,
            volume_bins=volume_bins
        )
    
    def _detect_fvg_with_volume(self, data: pd.DataFrame) -> Tuple[bool, Optional[str], Dict]:
        """
        Detect Fair Value Gaps with volume confirmation.
        
        FAIR VALUE GAP (FVG) CONCEPT:
        - FVGs are price inefficiencies (gaps) that the market often fills
        - Bullish FVG: Current low > previous high (gap down - void above)
        - Bearish FVG: Current high < previous low (gap up - void below)
        
        This detection looks at the current bar vs 2 bars ago to identify gaps
        that formed with significant volume activity.
        
        Args:
            data: DataFrame with [high, low, close, volume]
            
        Returns:
            Tuple of (fvg_detected, fvg_type, fvg_info_dict)
        """
        if len(data) < 3:
            return False, None, {}
        
        current = data.iloc[-1]
        prev = data.iloc[-2]
        prev2 = data.iloc[-3]
        
        fvg_info = {}
        
        # Bullish FVG: Current low > High of bar 2 bars ago
        # This creates a gap that price may fill by moving up
        bullish_fvg = current['low'] > prev2['high']
        
        if bullish_fvg:
            fvg_info['gap_fill_level'] = prev2['high']
            fvg_info['gap_size'] = current['low'] - prev2['high']
            return True, 'bullish', fvg_info
        
        # Bearish FVG: Current high < Low of bar 2 bars ago
        # This creates a gap that price may fill by moving down
        bearish_fvg = current['high'] < prev2['low']
        
        if bearish_fvg:
            fvg_info['gap_fill_level'] = prev2['low']
            fvg_info['gap_size'] = prev2['low'] - current['high']
            return True, 'bearish', fvg_info
        
        return False, None, {}
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """
        Calculate Relative Strength Index (RSI).
        
        RSI is a momentum oscillator that measures the speed and magnitude
        of recent price changes. Values range from 0 to 100:
        - 0-30: Oversold (potential buy zone)
        - 30-70: Neutral zone
        - 70-100: Overbought (potential sell zone)
        
        This strategy uses RSI 40-60 to avoid extreme conditions.
        
        Args:
            prices: Price series (close prices)
            period: RSI calculation period
            
        Returns:
            RSI series (0-100)
        """
        delta = prices.diff()
        gains = delta.where(delta > 0, 0)
        losses = (-delta.where(delta < 0, 0))
        
        # Use Wilder's smoothing
        avg_gains = gains.ewm(alpha=1/period, min_periods=period).mean()
        avg_losses = losses.ewm(alpha=1/period, min_periods=period).mean()
        
        rs = avg_gains / avg_losses.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        
        return rsi.fillna(50)  # Neutral default
    
    def _calculate_confidence(
        self,
        rsi: float,
        volume_spike: bool,
        current_volume: float,
        avg_volume: float
    ) -> float:
        """
        Calculate signal confidence score (0.0 to 1.0).
        
        Confidence factors:
        - RSI closer to 50 (center of neutral zone) = higher confidence
        - Volume spike present = higher confidence
        - Higher volume ratio = higher confidence
        
        Args:
            rsi: Current RSI value
            volume_spike: Whether volume spike detected
            current_volume: Current bar volume
            avg_volume: Average volume over lookback
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        confidence = 0.5  # Base confidence
        
        # RSI factor: closer to 50 = better (more neutral, room to move)
        rsi_distance_from_center = abs(rsi - 50)
        rsi_score = 1 - (rsi_distance_from_center / 10)  # 40 or 60 = 0, 50 = 1
        confidence += rsi_score * 0.2
        
        # Volume spike factor
        if volume_spike:
            vol_ratio = min(current_volume / avg_volume, 4.0)
            confidence += 0.15 * (vol_ratio / 4.0)
        
        return min(confidence, 0.95)


if __name__ == "__main__":
    """
    Test block with synthetic data.
    
    Creates synthetic OHLCV data with:
    - Realistic price movements with trend
    - Intentional FVG patterns for testing
    - Volume spikes at key levels
    """
    np.random.seed(42)
    
    print("=" * 70)
    print("VOLUME PROFILE FVG STRATEGY - TEST WITH SYNTHETIC DATA")
    print("=" * 70)
    print()
    
    # Create test data
    n = 100
    
    # Generate price with trend and volatility
    returns = np.random.normal(0.0003, 0.02, n)
    prices = 50000 * np.exp(np.cumsum(returns))
    
    # Create OHLC data
    data_list = []
    for i in range(n):
        close = prices[i]
        # Intraday range ~1.5%
        daily_range = close * 0.015
        high = close + daily_range * np.random.uniform(0.2, 0.8)
        low = close - daily_range * np.random.uniform(0.2, 0.8)
        open_price = low + (high - low) * np.random.uniform(0.2, 0.8)
        
        # Base volume with occasional spikes
        base_volume = np.random.uniform(800, 1200)
        volume = base_volume
        
        data_list.append({
            'open': open_price,
            'high': high,
            'low': low,
            'close': close,
            'volume': volume
        })
    
    # Create a bullish FVG scenario at the end
    # Gap down: current low > previous high 2 bars ago
    data_list[-3]['high'] = data_list[-2]['low'] - 150  # Gap down
    data_list[-1]['low'] = data_list[-2]['high'] + 50   # Confirm gap
    data_list[-1]['volume'] = 3000  # Volume spike
    
    # Adjust last bar to be near POC
    sample_data = pd.DataFrame(data_list)
    
    # Calculate POC for context
    strategy = VolumeProfileFVGStrategy()
    vp = strategy._calculate_volume_profile(sample_data.iloc[-50:])
    
    print(f"Test Data: {len(sample_data)} bars")
    print(f"Price Range: ${sample_data['low'].min():,.2f} - ${sample_data['high'].max():,.2f}")
    print()
    
    # Test Volume Profile calculation
    print("-" * 50)
    print("VOLUME PROFILE CALCULATION")
    print("-" * 50)
    print(f"POC Price: ${vp.poc_price:,.2f}")
    print(f"POC Volume: {vp.poc_volume:,.0f}")
    print(f"Volume Distribution (10 bins):")
    for i, vol in enumerate(vp.volume_bins):
        bar = "#" * int(vol / vp.poc_volume * 20)
        print(f"  Bin {i+1:2d}: {bar} {vol:,.0f}")
    print()
    
    # Test FVG Detection
    print("-" * 50)
    print("FVG DETECTION")
    print("-" * 50)
    
    fvg_detected, fvg_type, fvg_info = strategy._detect_fvg_with_volume(sample_data)
    print(f"FVG Detected: {fvg_detected}")
    print(f"FVG Type: {fvg_type}")
    if fvg_info:
        print(f"Gap Fill Level: ${fvg_info.get('gap_fill_level', 0):,.2f}")
        print(f"Gap Size: ${fvg_info.get('gap_size', 0):,.2f}")
    print()
    
    # Test RSI Calculation
    print("-" * 50)
    print("RSI CALCULATION")
    print("-" * 50)
    rsi_series = strategy._calculate_rsi(sample_data['close'], 14)
    current_rsi = rsi_series.iloc[-1]
    print(f"Current RSI: {current_rsi:.2f}")
    print(f"RSI Range: {rsi_series.min():.2f} - {rsi_series.max():.2f}")
    print()
    
    # Test Signal Generation
    print("-" * 50)
    print("SIGNAL GENERATION")
    print("-" * 50)
    
    signals = strategy.generate_signals(sample_data, symbol="BTCUSDT")
    
    print(f"Signals Generated: {len(signals)}")
    print()
    
    for i, sig in enumerate(signals):
        print(f"Signal {i+1}: {sig.direction}")
        print(f"  Symbol: {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  Take Profit: ${sig.take_profit:,.2f}")
        print(f"  Stop Loss: ${sig.stop_loss:,.2f}")
        
        # Calculate R:R
        risk = abs(sig.entry_price - sig.stop_loss)
        reward = abs(sig.take_profit - sig.entry_price)
        if risk > 0:
            rr = reward / risk
            print(f"  Risk:Reward: 1:{rr:.2f}")
        print(f"  Reason: {sig.reason}")
        print()
    
    # Test with custom parameters
    print("-" * 50)
    print("CUSTOM PARAMETERS TEST")
    print("-" * 50)
    
    custom_strategy = VolumeProfileFVGStrategy(params={
        'profile_periods': 30,
        'volume_spike_mult': 1.5,
        'rsi_lower': 35,
        'rsi_upper': 65,
        'sl_poc_buffer': 0.008
    })
    
    custom_signals = custom_strategy.generate_signals(sample_data, symbol="BTCUSDT")
    print(f"Custom params signals: {len(custom_signals)}")
    print()
    
    print("=" * 70)
    print("STRATEGY SUMMARY")
    print("=" * 70)
    print()
    print("UNIQUE VALUE PROPOSITION:")
    print("  • Combines Volume Profile (POC) + Fair Value Gaps")
    print("  • POC acts as price magnet - high-probability retest level")
    print("  • FVGs at volume nodes have higher fill probability")
    print("  • Neutral RSI zone (40-60) avoids overbought/oversold extremes")
    print()
    print("KEY PARAMETERS:")
    print(f"  • Profile Periods: {strategy.profile_periods}")
    print(f"  • Volume Spike Multiplier: {strategy.volume_spike_mult}x")
    print(f"  • RSI Zone: {strategy.rsi_lower} - {strategy.rsi_upper}")
    print(f"  • SL Buffer: {strategy.sl_poc_buffer:.1%}")
    print()
    print("ENTRY CONDITIONS:")
    print("  1. Price near POC (within 0.5%)")
    print("  2. FVG detected (bullish or bearish)")
    print("  3. RSI between 40-60 (neutral momentum)")
    print("  4. Volume spike > 2x average")
    print()
    print("EXIT CONDITIONS:")
    print("  • Take Profit: FVG fill level")
    print("  • Stop Loss: Beyond POC with 0.5% buffer")
    print()
    print("Ready for backtest engine integration!")
    print("=" * 70)
