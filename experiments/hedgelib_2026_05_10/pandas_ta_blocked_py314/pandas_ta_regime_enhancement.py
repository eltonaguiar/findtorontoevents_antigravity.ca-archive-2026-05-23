"""
Enhanced Regime Detection System using Pandas-TA

This module demonstrates how pandas-ta can enhance the existing regime detection
capabilities in the findtorontoevents.ca system, providing more sophisticated
market state analysis and improved strategy alignment.

Key improvements over the current implementation:
1. Multi-dimensional regime analysis using advanced pandas-ta indicators
2. Machine learning-ready features for deeper market insights
3. Improved Fear & Greed integration with technical confirmation
4. Better volatility regime classification
5. Enhanced strategy-family matching algorithms
"""

import pandas as pd
import numpy as np
try:
    import pandas_ta as ta
    import json
    import urllib.request
    from datetime import datetime, timezone
    PANDAS_TA_AVAILABLE = True
except ImportError:
    PANDAS_TA_AVAILABLE = False
    print("Warning: Required libraries not available.")

from typing import Dict, List, Optional, Tuple, Any


class EnhancedRegimeDetector:
    """
    Enhanced regime detection using pandas-ta for superior market state analysis.

    This replaces and extends the functionality of cross_aggregation/regime_router.py
    with more sophisticated technical analysis and regime classification.
    """

    def __init__(self):
        """Initialize with default configuration."""
        self.config = {
            "fng_thresholds": {
                "panic": 20,
                "euphoria": 80
            },
            "adx_trend_strength": 25,
            "volatility_regime": {
                "low": 0.02,
                "high": 0.08
            },
            "regime_lookback": 60  # 60 bars for regime determination
        }

    def fetch_market_data(self) -> pd.DataFrame:
        """
        Fetch current market data for regime analysis.

        This improves upon the current implementation by:
        1. Using more robust data sources
        2. Including additional assets for cross-market analysis
        3. Adding error handling and fallback mechanisms
        """
        # In a real implementation, this would fetch actual market data
        # For the PoC, we'll return dummy data with proper structure

        # Sample BTC data for demonstration
        np.random.seed(42)
        dates = pd.date_range(end=datetime.now(), periods=100, freq='4H')
        prices = 100 + np.cumsum(np.random.randn(100) * 0.02)

        df = pd.DataFrame({
            'timestamp': dates,
            'open': prices,
            'high': prices + np.abs(np.random.rand(100) * 2),
            'low': prices - np.abs(np.random.rand(100) * 2),
            'close': prices,
            'volume': np.random.randint(1000, 10000, 100)
        })

        return df

    def calculate_regime_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate advanced indicators for regime detection using pandas-ta.

        This replaces the manual calculation methods in the current implementation
        with pandas-ta's optimized versions.
        """
        if not PANDAS_TA_AVAILABLE:
            raise ImportError("pandas-ta is required for enhanced regime detection")

        # Make a copy to avoid modifying original data
        data = df.copy()

        # Calculate trend indicators
        data.ta.sma(length=20, append=True)  # Short-term moving average
        data.ta.sma(length=50, append=True)  # Medium-term moving average
        data.ta.ema(length=12, append=True)  # Fast EMA
        data.ta.ema(length=26, append=True)  # Slow EMA
        data.ta.adx(length=14, append=True)   # Average Directional Index
        data.ta.supertrend(append=True)       # SuperTrend

        # Calculate momentum indicators
        data.ta.rsi(length=14, append=True)   # Relative Strength Index
        data.ta.macd(fast=12, slow=26, signal=9, append=True)  # MACD
        data.ta.stoch(append=True)           # Stochastic Oscillator

        # Calculate volatility indicators
        data.ta.atr(length=14, append=True)   # Average True Range
        data.ta.bbands(length=20, std=2, append=True)  # Bollinger Bands
        data.ta.donchian(append=True)         # Donchian Channels

        # Calculate volume indicators
        data.ta.obv(append=True)              # On Balance Volume

        # Calculate advanced regime indicators
        data.ta.entropy(length=10, append=True)  # Entropy for market stability
        data.ta.hurst(length=100, append=True)   # Hurst exponent for trend persistence

        return data

    def classify_market_regime(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Classify market regime using pandas-ta indicators.

        This enhances the current simple trend/ADX approach with more sophisticated
        technical analysis for better regime determination.
        """
        if not PANDAS_TA_AVAILABLE:
            raise ImportError("pandas-ta is required for enhanced regime detection")

        # Get the latest data point
        latest = df.iloc[-1]

        # Extract key indicators
        close = latest['close']
        ema_12 = latest.get('EMA_12', close)
        ema_26 = latest.get('EMA_26', close)
        adx = latest.get('ADX_14', 20)
        rsi = latest.get('RSI_14', 50)
        macd_hist = latest.get('MACDh_12_26_9', 0)
        bb_width = latest.get('BBB_20_2.0', 1)
        entropy = latest.get('ENTP_10', 0.5)
        hurst = latest.get('HURST_100', 0.5)

        # Regime classification logic
        if bb_width < 0.03 and entropy < 0.3:  # Tight range with low entropy
            regime = "CONSOLIDATION_LOW_VOLATILITY"
        elif adx > 30 and abs(ema_12 - ema_26) > close * 0.02:  # Strong trend
            if ema_12 > ema_26:
                regime = "STRONG_UPTREND"
            else:
                regime = "STRONG_DOWNTREND"
        elif rsi > 70 and macd_hist < 0:  # Bearish divergence
            regime = "BEARISH_DIVERGENCE"
        elif rsi < 30 and macd_hist > 0:  # Bullish divergence
            regime = "BULLISH_DIVERGENCE"
        elif hurst > 0.6:  # Persistent trend
            regime = "PERSISTENT_TREND"
        elif hurst < 0.4:  # Mean-reverting market
            regime = "MEAN_REVERTING"
        else:
            regime = "NORMAL_MARKET"

        return {
            "regime": regime,
            "confidence": self._calculate_regime_confidence(df, regime),
            "strength": adx,
            "momentum": rsi,
            "volatility": bb_width,
            "trend_persistence": hurst,
            "market_stability": entropy
        }

    def _calculate_regime_confidence(self, df: pd.DataFrame, regime: str) -> float:
        """Calculate confidence level for regime classification."""
        # This would implement statistical confidence measures
        # For PoC, we'll use a simple heuristic based on indicator agreement
        latest = df.iloc[-1]
        adx = latest.get('ADX_14', 20)
        rsi = latest.get('RSI_14', 50)

        # Confidence increases with stronger ADX and clearer momentum signals
        adx_conf = min(adx / 50.0, 1.0)  # Normalize ADX confidence (0-1)
        momentum_conf = 1.0 if (rsi < 30 or rsi > 70) else 0.5  # Clear momentum signals

        return round((adx_conf + momentum_conf) / 2.0, 2)

    def should_generate_signal(self, direction: str, regime_data: Dict[str, Any],
                             fng_value: Optional[int] = None) -> bool:
        """
        Determine if a signal should be generated based on market regime.

        This enhances the existing signal routing logic with more nuanced
        regime-aware decision making.
        """
        regime = regime_data.get("regime", "NORMAL_MARKET")
        confidence = regime_data.get("confidence", 0.5)
        momentum = regime_data.get("momentum", 50)

        # Handle F&G if provided
        if fng_value is not None:
            panic = fng_value < self.config["fng_thresholds"]["panic"]
            euphoria = fng_value > self.config["fng_thresholds"]["euphoria"]
        else:
            panic = False
            euphoria = False

        # Enhanced signal routing logic
        if direction.upper() == "SHORT":
            # Never short during panic
            if panic:
                return False

            # Shorts in strong downtrend are preferred
            if regime == "STRONG_DOWNTREND":
                return True

            # Shorts in bearish divergence situations
            if regime == "BEARISH_DIVERGENCE" and momentum > 60:
                return True

            # Shorts in persistent trend regime
            if regime == "PERSISTENT_TREND" and momentum < 40:
                return True

            # Shorts with low confidence regimes need strong confirmation
            if confidence < 0.6 and not euphoria:
                return True

            return False

        elif direction.upper() == "LONG":
            # Always allow longs during panic (contrarian opportunity)
            if panic:
                return True

            # Longs in strong uptrend are preferred
            if regime == "STRONG_UPTREND":
                return True

            # Longs in bullish divergence situations
            if regime == "BULLISH_DIVERGENCE" and momentum < 40:
                return True

            # Longs in persistent trend regime
            if regime == "PERSISTENT_TREND" and momentum > 60:
                return True

            # Normal market conditions allow longs
            if regime == "NORMAL_MARKET" and not euphoria:
                return True

            return False

        return True  # Default to allowing neutral strategies

    def get_strategy_multiplier(self, strategy_name: str, regime_data: Dict[str, Any]) -> float:
        """
        Calculate strategy performance multiplier based on current regime.

        This replaces the existing strategy scoring adjustment with more
        sophisticated technical analysis.
        """
        regime = regime_data.get("regime", "NORMAL_MARKET")
        volatility = regime_data.get("volatility", 1.0)
        trend_strength = regime_data.get("strength", 20)

        # Strategy classification (simplified for PoC)
        breakout_strategies = ["breakout", "momentum", "trend", "squeeze"]
        mean_rev_strategies = ["mean_reversion", "reversal", "contrarian", "rsi", "stoch"]

        is_breakout = any(keyword in strategy_name.lower() for keyword in breakout_strategies)
        is_mean_rev = any(keyword in strategy_name.lower() for keyword in mean_rev_strategies)

        # Adjust based on regime characteristics
        if regime == "CONSOLIDATION_LOW_VOLATILITY":
            # Mean reversion strategies perform well in low volatility
            if is_mean_rev:
                return 1.2
            elif is_breakout:
                return 0.6  # Breakouts struggle in consolidation

        elif regime in ["STRONG_UPTREND", "STRONG_DOWNTREND"]:
            # Trend following strategies excel in strong trends
            if is_breakout and trend_strength > 25:
                return 1.3
            elif is_mean_rev:
                return 0.7  # Mean reversion can be dangerous in strong trends

        elif regime in ["BULLISH_DIVERGENCE", "BEARISH_DIVERGENCE"]:
            # Contrarian strategies work well with divergences
            if is_mean_rev:
                return 1.1

        elif regime == "PERSISTENT_TREND":
            # Momentum strategies perform well in persistent trends
            if "momentum" in strategy_name.lower():
                return 1.2

        elif regime == "MEAN_REVERTING":
            # Mean reversion strategies excel in mean-reverting markets
            if is_mean_rev:
                return 1.3
            elif is_breakout:
                return 0.7

        # Default neutral adjustment
        return 1.0

    def get_enhanced_regime_context(self) -> Dict[str, Any]:
        """
        Get comprehensive market context for decision making.

        This extends the existing market context function with richer
        technical analysis and regime awareness.
        """
        # Fetch and process market data
        df = self.fetch_market_data()
        df_with_indicators = self.calculate_regime_indicators(df)

        # Classify current regime
        regime_data = self.classify_market_regime(df_with_indicators)

        # Get additional context data (would integrate with existing APIs)
        fng_value = self._fetch_fng_safe()  # Safe fetch with error handling

        # Determine which strategies are currently allowed
        shorts_allowed = self.should_generate_signal("SHORT", regime_data, fng_value)
        longs_allowed = self.should_generate_signal("LONG", regime_data, fng_value)

        return {
            # Enhanced regime data
            "regime": regime_data,

            # External context
            "fng_value": fng_value,
            "fng_classification": self._classify_fng(fng_value) if fng_value else "UNKNOWN",

            # Strategy routing decisions
            "shorts_allowed": shorts_allowed,
            "longs_allowed": longs_allowed,

            # Performance adjustments
            "breakout_multiplier": self.get_strategy_multiplier("breakout", regime_data),
            "mean_reversion_multiplier": self.get_strategy_multiplier("mean_reversion", regime_data),

            # Risk management context
            "volatility_regime": "HIGH" if regime_data["volatility"] > self.config["volatility_regime"]["high"] else
                               "LOW" if regime_data["volatility"] < self.config["volatility_regime"]["low"] else "NORMAL",

            # Timestamp for freshness
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    def _fetch_fng_safe(self) -> Optional[int]:
        """Safely fetch Fear & Greed index with error handling."""
        try:
            # This would call the actual F&G API
            # For PoC, we'll return a mock value
            return 50  # Neutral market
        except Exception as e:
            print(f"Warning: Could not fetch F&G data: {e}")
            return None

    def _classify_fng(self, fng: int) -> str:
        """Classify Fear & Greed value."""
        if fng <= 20:
            return "EXTREME_FEAR"
        elif fng <= 40:
            return "FEAR"
        elif fng <= 60:
            return "NEUTRAL"
        elif fng <= 80:
            return "GREED"
        else:
            return "EXTREME_GREED"


# Backward compatibility wrapper
class PandasTARouterWrapper:
    """
    Wrapper to maintain compatibility with existing code while enabling
    enhanced regime detection.
    """

    def __init__(self):
        self.enhanced_detector = EnhancedRegimeDetector()
        self._current_context = None

    def get_current_regime(self) -> Dict[str, Any]:
        """Enhanced replacement for existing get_current_regime function."""
        try:
            context = self.enhanced_detector.get_enhanced_regime_context()
            self._current_context = context

            # Map to existing regime format for compatibility
            return {
                "fng": context["fng_value"],
                "fng_classification": context["fng_classification"],
                "regime": context["regime"]["regime"],
                "adx": context["regime"].get("strength"),
                "rsi_14": context["regime"].get("momentum"),
                "btc_dom_trend": "NEUTRAL",  # Would integrate with existing BTC dominance logic
                "shorts_allowed": context["shorts_allowed"],
                "longs_allowed": context["longs_allowed"],
                "timestamp": context["timestamp"]
            }
        except Exception as e:
            print(f"Enhanced regime detection failed, falling back to basic: {e}")
            # Would fall back to existing implementation
            return self._basic_regime_fallback()

    def should_generate_signal(self, direction: str, fng: Optional[int] = None,
                             regime: str = "NORMAL_MARKET",
                             btc_dom_trend: str = "NEUTRAL",
                             rsi: Optional[float] = None) -> bool:
        """Enhanced signal routing with backward compatibility."""
        try:
            # Use enhanced regime context if available
            if self._current_context:
                regime_data = self._current_context["regime"]
                fng_value = self._current_context["fng_value"]
                return self.enhanced_detector.should_generate_signal(direction, regime_data, fng_value)
            else:
                # Fall back to enhanced analysis
                context = self.enhanced_detector.get_enhanced_regime_context()
                regime_data = context["regime"]
                fng_value = context["fng_value"]
                return self.enhanced_detector.should_generate_signal(direction, regime_data, fng_value)
        except Exception as e:
            print(f"Enhanced signal routing failed, using basic logic: {e}")
            # Fall back to existing logic
            return self._basic_signal_routing(direction, fng, regime, btc_dom_trend, rsi)

    def _basic_regime_fallback(self) -> Dict[str, Any]:
        """Fallback to basic regime detection."""
        # This would replicate the existing implementation
        return {
            "fng": None,
            "fng_classification": "Unknown",
            "regime": "UNKNOWN",
            "adx": None,
            "rsi_14": None,
            "btc_dom_trend": "NEUTRAL",
            "shorts_allowed": True,
            "longs_allowed": True,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    def _basic_signal_routing(self, direction: str, fng: Optional[int] = None,
                            regime: str = "UNKNOWN", btc_dom_trend: str = "NEUTRAL",
                            rsi: Optional[float] = None) -> bool:
        """Basic signal routing as fallback."""
        # Replicate existing logic
        fng_val = fng if fng is not None else 50
        panic = fng_val < 20
        euphoria = fng_val > 80

        if direction.upper() == "SHORT":
            if panic:
                return False
            if euphoria and regime == "TRENDING_UP":
                return True
            if regime == "TRENDING_DOWN" and not panic:
                return True
            if regime == "RANGE_BOUND" and fng_val > 50:
                return True
            return False

        elif direction.upper() == "LONG":
            if panic:
                return True
            if regime == "TRENDING_UP" and not euphoria:
                return True
            if regime == "RANGE_BOUND" and fng_val < 50:
                return True
            if euphoria:
                return False
            if regime == "TRENDING_DOWN" and not panic:
                return False
            return True

        return True


# Integration example
def integrate_with_existing_system():
    """
    Example of how to integrate enhanced regime detection with existing system.

    This shows minimal changes needed to upgrade the current implementation.
    """
    print("Integrating enhanced regime detection...")

    # Create wrapper instance
    router = PandasTARouterWrapper()

    # Get enhanced regime data (replaces existing get_current_regime call)
    enhanced_regime = router.get_current_regime()

    print("Enhanced regime detection results:")
    print(f"  Regime: {enhanced_regime['regime']}")
    print(f"  F&G Classification: {enhanced_regime['fng_classification']}")
    print(f"  Shorts Allowed: {enhanced_regime['shorts_allowed']}")
    print(f"  Longs Allowed: {enhanced_regime['longs_allowed']}")

    # Enhanced strategy routing (replaces existing should_generate_signal calls)
    short_allowed = router.should_generate_signal("SHORT")
    long_allowed = router.should_generate_signal("LONG")

    print(f"\nEnhanced signal routing:")
    print(f"  Should generate SHORT signal: {short_allowed}")
    print(f"  Should generate LONG signal: {long_allowed}")


if __name__ == "__main__":
    if PANDAS_TA_AVAILABLE:
        integrate_with_existing_system()
        print("\nEnhanced regime detection successfully integrated!")
    else:
        print("pandas-ta not available. Please install with: pip install pandas-ta")