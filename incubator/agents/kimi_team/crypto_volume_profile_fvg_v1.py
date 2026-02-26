"""
Volume Profile Fair Value Gap (FVG) Strategy
============================================

Baby Strat: Volume Profile FVG v1
Author: Kimi Team

STRATEGY CONCEPT:
This strategy uses volume profile analysis to identify high-probability fair value 
gaps (FVGs) - price levels where volume was historically thin, creating "gaps" 
that price often returns to fill.

CORE LOGIC:
- FVGs are created when price gaps up or down (current bar doesn't overlap previous bar)
- Not all FVGs are equal - we use Volume Profile to find those at institutional levels
- HIGH volume nodes act as support/resistance - FVGs here have higher probability
- POC (Point of Control) above price = bullish, below = bearish

ENTRY CONDITIONS (BUY):
1. Price gaps down (current low > previous high 2 bars ago) - creates FVG
2. Gap is in a HIGH volume node area (support level)
3. Previous 10-bar volume profile shows POC above current price
4. RSI < 50 but > 30 (not oversold, room to run up)
5. Current volume > 1.8x average (institutional interest)

ENTRY CONDITIONS (SELL):
1. Price gaps up (current high < previous low 2 bars ago) - creates FVG above
2. Gap is in a HIGH volume node area (resistance level)
3. POC is below current price
4. RSI > 50 but < 70 (not overbought, room to run down)
5. Current volume > 1.8x average

RISK MANAGEMENT:
- Take Profit: Fill the FVG (previous close of gap bar)
- Stop Loss: Beyond the gap fill point + 0.5x ATR
- Max hold: 36 hours (enforced by position manager, not here)

UNIQUE VALUE:
Only one existing strategy mentions "Smart Money FVG" but it uses a simple 
price-action approach. This adds volume profile confirmation to find the 
HIGHEST probability FVGs at institutional levels.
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
    """Volume profile data structure."""
    poc_price: float          # Point of Control price (highest volume)
    poc_volume: float         # Volume at POC
    high_volume_nodes: List[Tuple[float, float]]  # List of (price_low, price_high) HVN zones
    value_area_high: float    # Upper bound of value area
    value_area_low: float     # Lower bound of value area
    bins: np.ndarray          # Price bins
    volumes: np.ndarray       # Volume per bin


class VolumeProfileFVGStrategy:
    """
    Volume Profile Fair Value Gap Strategy
    
    Uses volume profile analysis to identify high-probability FVGs at
    institutional support/resistance levels for both long and short entries.
    """
    
    def __init__(self, params: Optional[Dict] = None):
        """
        Initialize strategy with parameters.
        
        Args:
            params: Dict with strategy parameters
        """
        self.params = params or {}
        
        # Volume Profile Parameters
        self.vp_lookback = self.params.get('vp_lookback', 50)      # Bars for volume profile
        self.vp_bins = self.params.get('vp_bins', 10)              # Number of price bins
        self.hvn_threshold = self.params.get('hvn_threshold', 0.7)  # 70% of POC = high volume node
        
        # FVG Detection Parameters
        self.fvg_lookback = self.params.get('fvg_lookback', 2)     # Bars back to check for gap
        
        # RSI Parameters
        self.rsi_period = self.params.get('rsi_period', 14)
        self.rsi_buy_min = self.params.get('rsi_buy_min', 30)      # Min RSI for buy
        self.rsi_buy_max = self.params.get('rsi_buy_max', 50)      # Max RSI for buy
        self.rsi_sell_min = self.params.get('rsi_sell_min', 50)    # Min RSI for sell
        self.rsi_sell_max = self.params.get('rsi_sell_max', 70)    # Max RSI for sell
        
        # Volume Parameters
        self.volume_period = self.params.get('volume_period', 20)
        self.volume_multiplier = self.params.get('volume_multiplier', 1.8)  # 1.8x avg volume
        
        # Risk Management
        self.atr_period = self.params.get('atr_period', 14)
        self.sl_atr_mult = self.params.get('sl_atr_mult', 0.5)     # 0.5x ATR beyond gap fill
    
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
        min_bars = max(self.vp_lookback, self.rsi_period, self.volume_period) + 10
        if len(data) < min_bars:
            return []  # Not enough data
        
        # Get current and lookback data
        current_idx = len(data) - 1
        current_bar = data.iloc[current_idx]
        
        # Calculate indicators
        rsi = self._calculate_rsi(data['close'], self.rsi_period)
        current_rsi = rsi.iloc[-1]
        
        atr = self._calculate_atr(data, self.atr_period)
        current_atr = atr.iloc[-1]
        
        # Volume statistics
        avg_volume = data['volume'].iloc[-self.volume_period:].mean()
        current_volume = current_bar['volume']
        volume_spike = current_volume > (avg_volume * self.volume_multiplier)
        
        # Calculate Volume Profile over lookback period
        vp_data = data.iloc[-self.vp_lookback:]
        volume_profile = self._calculate_volume_profile(vp_data)
        
        # Detect FVGs
        fvg_bullish, fvg_bearish, gap_info = self._detect_fvg(data)
        
        signals = []
        
        # === BUY SIGNAL CONDITIONS ===
        # 1. Bullish FVG detected (price gapped down)
        # 2. Current price is in a HIGH volume node (institutional support)
        # 3. POC is above current price (bullish volume structure)
        # 4. RSI between 30-50 (room to run up, not oversold)
        # 5. Volume spike confirms institutional interest
        
        if fvg_bullish:
            current_price = current_bar['close']
            in_hvn = self._is_price_in_hvn(current_price, volume_profile.high_volume_nodes)
            poc_above = volume_profile.poc_price > current_price
            rsi_valid = self.rsi_buy_min < current_rsi < self.rsi_buy_max
            
            if in_hvn and poc_above and rsi_valid and volume_spike:
                # Calculate entry, TP, SL
                entry_price = current_price
                # TP is the gap fill level (top of the FVG)
                take_profit = gap_info['bullish_fill_level']
                # SL is beyond the opposite side of gap + ATR buffer
                stop_loss = gap_info['bullish_gap_bottom'] - (current_atr * self.sl_atr_mult)
                
                # Confidence based on how many conditions are strongly met
                confidence = self._calculate_buy_confidence(
                    current_rsi, volume_spike, in_hvn, poc_above, current_volume, avg_volume
                )
                
                signals.append(Signal(
                    symbol=symbol,
                    direction="BUY",
                    confidence=round(confidence, 3),
                    entry_price=round(entry_price, 2),
                    take_profit=round(take_profit, 2),
                    stop_loss=round(stop_loss, 2),
                    reason=(
                        f"Bullish FVG at HVN support | "
                        f"RSI: {current_rsi:.1f} | "
                        f"POC: ${volume_profile.poc_price:,.2f} | "
                        f"Vol: {current_volume/avg_volume:.1f}x avg"
                    )
                ))
        
        # === SELL SIGNAL CONDITIONS ===
        # 1. Bearish FVG detected (price gapped up)
        # 2. Current price is in a HIGH volume node (institutional resistance)
        # 3. POC is below current price (bearish volume structure)
        # 4. RSI between 50-70 (room to run down, not overbought)
        # 5. Volume spike confirms institutional interest
        
        elif fvg_bearish:
            current_price = current_bar['close']
            in_hvn = self._is_price_in_hvn(current_price, volume_profile.high_volume_nodes)
            poc_below = volume_profile.poc_price < current_price
            rsi_valid = self.rsi_sell_min < current_rsi < self.rsi_sell_max
            
            if in_hvn and poc_below and rsi_valid and volume_spike:
                # Calculate entry, TP, SL
                entry_price = current_price
                # TP is the gap fill level (bottom of the FVG)
                take_profit = gap_info['bearish_fill_level']
                # SL is beyond the opposite side of gap + ATR buffer
                stop_loss = gap_info['bearish_gap_top'] + (current_atr * self.sl_atr_mult)
                
                # Confidence calculation
                confidence = self._calculate_sell_confidence(
                    current_rsi, volume_spike, in_hvn, poc_below, current_volume, avg_volume
                )
                
                signals.append(Signal(
                    symbol=symbol,
                    direction="SELL",
                    confidence=round(confidence, 3),
                    entry_price=round(entry_price, 2),
                    take_profit=round(take_profit, 2),
                    stop_loss=round(stop_loss, 2),
                    reason=(
                        f"Bearish FVG at HVN resistance | "
                        f"RSI: {current_rsi:.1f} | "
                        f"POC: ${volume_profile.poc_price:,.2f} | "
                        f"Vol: {current_volume/avg_volume:.1f}x avg"
                    )
                ))
        
        return signals
    
    def _calculate_volume_profile(self, data: pd.DataFrame) -> VolumeProfile:
        """
        Calculate Volume Profile from price and volume data.
        
        Divides price range into N bins and calculates volume per bin.
        Identifies POC (Point of Control) and High Volume Nodes.
        
        Args:
            data: DataFrame with [high, low, close, volume]
            
        Returns:
            VolumeProfile object with POC, HVNs, and binned data
        """
        # Get price range
        price_low = data['low'].min()
        price_high = data['high'].max()
        
        # Create price bins (use typical price for each bar)
        typical_price = (data['high'] + data['low'] + data['close']) / 3
        
        # Create bins
        bins = np.linspace(price_low, price_high, self.vp_bins + 1)
        bin_centers = (bins[:-1] + bins[1:]) / 2
        
        # Calculate volume per bin using numpy histogram
        volumes, _ = np.histogram(typical_price, bins=bins, weights=data['volume'])
        
        # Find POC (Point of Control) - bin with highest volume
        poc_idx = np.argmax(volumes)
        poc_price = bin_centers[poc_idx]
        poc_volume = volumes[poc_idx]
        
        # Identify High Volume Nodes (>70% of POC volume)
        hvn_threshold_volume = poc_volume * self.hvn_threshold
        high_volume_nodes = []
        
        for i, vol in enumerate(volumes):
            if vol >= hvn_threshold_volume:
                # This bin is a high volume node
                node_low = bins[i]
                node_high = bins[i + 1]
                high_volume_nodes.append((node_low, node_high))
        
        # Calculate Value Area (approximately 70% of volume around POC)
        sorted_indices = np.argsort(volumes)[::-1]  # Descending
        cumsum = 0
        value_area_indices = []
        total_volume = volumes.sum()
        
        for idx in sorted_indices:
            cumsum += volumes[idx]
            value_area_indices.append(idx)
            if cumsum >= total_volume * 0.7:
                break
        
        value_area_low = bins[min(value_area_indices)]
        value_area_high = bins[max(value_area_indices) + 1]
        
        return VolumeProfile(
            poc_price=poc_price,
            poc_volume=poc_volume,
            high_volume_nodes=high_volume_nodes,
            value_area_high=value_area_high,
            value_area_low=value_area_low,
            bins=bins,
            volumes=volumes
        )
    
    def _detect_fvg(self, data: pd.DataFrame) -> Tuple[bool, bool, Dict]:
        """
        Detect Fair Value Gaps in the price data.
        
        A bullish FVG occurs when current low > previous high 2 bars ago.
        A bearish FVG occurs when current high < previous low 2 bars ago.
        
        Args:
            data: DataFrame with [high, low, close]
            
        Returns:
            Tuple of (bullish_fvg, bearish_fvg, gap_info_dict)
        """
        current_idx = len(data) - 1
        fvg_lookback = self.fvg_lookback
        
        # Need at least lookback + 1 bars
        if current_idx < fvg_lookback:
            return False, False, {}
        
        current = data.iloc[current_idx]
        gap_bar = data.iloc[current_idx - fvg_lookback]
        
        gap_info = {}
        
        # Bullish FVG: Current low > High of gap bar
        # This means price gapped down and left a void above
        bullish_fvg = current['low'] > gap_bar['high']
        
        if bullish_fvg:
            gap_info['bullish_fill_level'] = gap_bar['high']  # TP target
            gap_info['bullish_gap_bottom'] = current['low']   # SL reference
            gap_info['bullish_gap_size'] = current['low'] - gap_bar['high']
        
        # Bearish FVG: Current high < Low of gap bar
        # This means price gapped up and left a void below
        bearish_fvg = current['high'] < gap_bar['low']
        
        if bearish_fvg:
            gap_info['bearish_fill_level'] = gap_bar['low']   # TP target
            gap_info['bearish_gap_top'] = current['high']     # SL reference
            gap_info['bearish_gap_size'] = gap_bar['low'] - current['high']
        
        return bullish_fvg, bearish_fvg, gap_info
    
    def _is_price_in_hvn(self, price: float, high_volume_nodes: List[Tuple[float, float]]) -> bool:
        """
        Check if a price is within any High Volume Node zone.
        
        Args:
            price: Current price to check
            high_volume_nodes: List of (low, high) HVN zones
            
        Returns:
            True if price is in a HVN, False otherwise
        """
        for low, high in high_volume_nodes:
            if low <= price <= high:
                return True
        return False
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """
        Calculate Relative Strength Index (RSI).
        
        Args:
            prices: Price series
            period: RSI calculation period
            
        Returns:
            RSI series (0-100)
        """
        delta = prices.diff()
        gains = delta.where(delta > 0, 0)
        losses = (-delta.where(delta < 0, 0))
        avg_gains = gains.rolling(window=period, min_periods=1).mean()
        avg_losses = losses.rolling(window=period, min_periods=1).mean()
        rs = avg_gains / avg_losses.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        return rsi.fillna(50)  # Neutral for NaN values
    
    def _calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """
        Calculate Average True Range (ATR).
        
        Args:
            data: DataFrame with [high, low, close]
            period: ATR calculation period
            
        Returns:
            ATR series
        """
        high = data['high']
        low = data['low']
        close = data['close']
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period, min_periods=1).mean()
        return atr
    
    def _calculate_buy_confidence(
        self, 
        rsi: float, 
        volume_spike: bool, 
        in_hvn: bool, 
        poc_above: bool,
        current_volume: float,
        avg_volume: float
    ) -> float:
        """
        Calculate confidence score for BUY signal.
        
        Confidence factors:
        - RSI closer to 30 = higher confidence (more room to run)
        - Volume spike present = +confidence
        - In HVN = +confidence
        - POC above = +confidence
        - Higher volume ratio = +confidence
        """
        confidence = 0.5  # Base confidence
        
        # RSI factor: closer to oversold = better
        rsi_score = (self.rsi_buy_max - rsi) / (self.rsi_buy_max - self.rsi_buy_min)
        confidence += rsi_score * 0.2
        
        # Volume spike
        if volume_spike:
            vol_ratio = min(current_volume / (avg_volume * self.volume_multiplier), 3.0)
            confidence += 0.1 * (vol_ratio / 3.0)
        
        # HVN location
        if in_hvn:
            confidence += 0.1
        
        # POC structure
        if poc_above:
            confidence += 0.1
        
        return min(confidence, 0.95)
    
    def _calculate_sell_confidence(
        self, 
        rsi: float, 
        volume_spike: bool, 
        in_hvn: bool, 
        poc_below: bool,
        current_volume: float,
        avg_volume: float
    ) -> float:
        """
        Calculate confidence score for SELL signal.
        
        Confidence factors:
        - RSI closer to 70 = higher confidence (more room to run down)
        - Volume spike present = +confidence
        - In HVN = +confidence
        - POC below = +confidence
        - Higher volume ratio = +confidence
        """
        confidence = 0.5  # Base confidence
        
        # RSI factor: closer to overbought = better
        rsi_score = (rsi - self.rsi_sell_min) / (self.rsi_sell_max - self.rsi_sell_min)
        confidence += rsi_score * 0.2
        
        # Volume spike
        if volume_spike:
            vol_ratio = min(current_volume / (avg_volume * self.volume_multiplier), 3.0)
            confidence += 0.1 * (vol_ratio / 3.0)
        
        # HVN location
        if in_hvn:
            confidence += 0.1
        
        # POC structure
        if poc_below:
            confidence += 0.1
        
        return min(confidence, 0.95)


if __name__ == "__main__":
    """
    Full test of the Volume Profile FVG Strategy.
    
    Creates synthetic data with:
    - Various market regimes (trending, ranging)
    - Deliberate FVG patterns for testing
    - Volume spikes at key levels
    """
    np.random.seed(42)
    
    print("=" * 60)
    print("VOLUME PROFILE FVG STRATEGY - FULL TEST")
    print("=" * 60)
    
    # Create test data with intentional FVG patterns
    n = 100
    
    # Base price movement with trend
    returns = np.random.normal(0.0005, 0.015, n)
    prices = 50000 * np.exp(np.cumsum(returns))
    
    # Create OHLC with realistic ranges
    data_list = []
    for i in range(n):
        close = prices[i]
        # Intraday range ~1.5% of price
        daily_range = close * 0.015
        high = close + daily_range * np.random.uniform(0.3, 1.0)
        low = close - daily_range * np.random.uniform(0.3, 1.0)
        open_price = low + (high - low) * np.random.uniform(0.2, 0.8)
        
        # Base volume with occasional spikes
        base_volume = np.random.uniform(500, 1500)
        if np.random.random() < 0.1:  # 10% chance of spike
            volume = base_volume * np.random.uniform(2.0, 4.0)
        else:
            volume = base_volume
            
        data_list.append({
            'open': open_price,
            'high': high,
            'low': low,
            'close': close,
            'volume': volume
        })
    
    # Force a bullish FVG at bar 95 (for testing)
    # Gap down scenario: current low > previous high 2 bars ago
    data_list[93]['high'] = data_list[94]['low'] - 200  # Create the gap
    data_list[95]['volume'] = 3000  # Volume spike
    
    # Force a bearish FVG pattern earlier
    data_list[85]['low'] = data_list[86]['high'] + 150  # Gap up
    data_list[87]['volume'] = 3500  # Volume spike
    
    sample_data = pd.DataFrame(data_list)
    
    # Initialize and test strategy
    strategy = VolumeProfileFVGStrategy()
    
    print(f"\nTest Data: {len(sample_data)} bars")
    print(f"Price Range: ${sample_data['low'].min():,.2f} - ${sample_data['high'].max():,.2f}")
    print(f"Volume Range: {sample_data['volume'].min():,.0f} - {sample_data['volume'].max():,.0f}")
    
    # Test volume profile calculation
    print("\n" + "-" * 40)
    print("VOLUME PROFILE TEST")
    print("-" * 40)
    vp_test_data = sample_data.iloc[-50:]
    vp = strategy._calculate_volume_profile(vp_test_data)
    print(f"POC Price: ${vp.poc_price:,.2f}")
    print(f"POC Volume: {vp.poc_volume:,.0f}")
    print(f"High Volume Nodes: {len(vp.high_volume_nodes)}")
    for i, (low, high) in enumerate(vp.high_volume_nodes[:3]):
        print(f"  HVN {i+1}: ${low:,.2f} - ${high:,.2f}")
    
    # Test FVG detection
    print("\n" + "-" * 40)
    print("FVG DETECTION TEST")
    print("-" * 40)
    
    # Test at various bars
    for test_idx in [87, 95]:
        test_data = sample_data.iloc[:test_idx+1]
        bull, bear, gap_info = strategy._detect_fvg(test_data)
        print(f"\nBar {test_idx}:")
        print(f"  Bullish FVG: {bull}")
        print(f"  Bearish FVG: {bear}")
        if gap_info:
            for key, value in gap_info.items():
                if isinstance(value, float):
                    print(f"  {key}: ${value:,.2f}")
                else:
                    print(f"  {key}: {value}")
    
    # Full signal generation test
    print("\n" + "-" * 40)
    print("SIGNAL GENERATION TEST")
    print("-" * 40)
    
    # Test at each bar to see signal generation
    all_signals = []
    for i in range(60, n):
        test_slice = sample_data.iloc[:i+1]
        signals = strategy.generate_signals(test_slice, symbol="BTCUSDT")
        all_signals.extend(signals)
    
    print(f"\nTotal Signals Generated: {len(all_signals)}")
    print(f"BUY Signals: {len([s for s in all_signals if s.direction == 'BUY'])}")
    print(f"SELL Signals: {len([s for s in all_signals if s.direction == 'SELL'])}")
    
    # Show sample signals
    print("\n" + "-" * 40)
    print("SAMPLE SIGNALS")
    print("-" * 40)
    
    for i, sig in enumerate(all_signals[:5]):
        print(f"\nSignal {i+1}: {sig.direction} {sig.symbol}")
        print(f"  Confidence: {sig.confidence:.1%}")
        print(f"  Entry: ${sig.entry_price:,.2f}")
        print(f"  TP: ${sig.take_profit:,.2f} | SL: ${sig.stop_loss:,.2f}")
        print(f"  R:R: {abs(sig.take_profit - sig.entry_price) / abs(sig.entry_price - sig.stop_loss):.2f}")
        print(f"  Reason: {sig.reason}")
    
    # Test with custom parameters
    print("\n" + "-" * 40)
    print("CUSTOM PARAMETERS TEST")
    print("-" * 40)
    
    custom_strategy = VolumeProfileFVGStrategy(params={
        'vp_bins': 15,
        'hvn_threshold': 0.65,
        'volume_multiplier': 2.0,
        'sl_atr_mult': 0.75
    })
    
    custom_signals = custom_strategy.generate_signals(sample_data, symbol="BTCUSDT")
    print(f"Custom strategy signals: {len(custom_signals)}")
    
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)
    print("\nStrategy Summary:")
    print("- Volume Profile FVG identifies gaps at institutional levels")
    print("- Uses POC positioning and HVN zones for confirmation")
    print("- RSI and volume filters for entry quality")
    print("- Ready for backtest engine integration")
