#!/usr/bin/env python3
"""
Enhanced Edge Detection System

Integrates OpenBB, vectorbt, and other trading tools to improve
edge detection and parameter optimization per asset class.

This module extends the existing edge detection with:
1. Multi-source data validation (OpenBB)
2. Vectorized backtesting (vectorbt)
3. Parameter optimization (freqtrade hyperopt concepts)
4. Asset-class specific configurations
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# Try to import optional dependencies
try:
    from openbb import obb
    HAS_OPENBB = True
except ImportError:
    HAS_OPENBB = False

try:
    import vectorbt as vbt
    HAS_VECTORBT = True
except ImportError:
    HAS_VECTORBT = False

logger = logging.getLogger(__name__)


@dataclass
class AssetClassConfig:
    """Configuration for edge detection per asset class."""
    name: str
    lookback_days: int
    volatility_window: int
    trend_window: int
    rsi_period: int
    atr_multiplier: float
    min_edge_threshold: float
    data_provider: str = "yfinance"
    

# Asset-class specific configurations
ASSET_CONFIGS = {
    "crypto": AssetClassConfig(
        name="crypto",
        lookback_days=90,
        volatility_window=14,
        trend_window=20,
        rsi_period=14,
        atr_multiplier=2.5,
        min_edge_threshold=0.02,  # 2% edge for crypto
        data_provider="ccxt"
    ),
    "forex": AssetClassConfig(
        name="forex",
        lookback_days=60,
        volatility_window=20,
        trend_window=50,
        rsi_period=14,
        atr_multiplier=1.5,
        min_edge_threshold=0.005,  # 0.5% edge for forex
        data_provider="yfinance"
    ),
    "equity": AssetClassConfig(
        name="equity",
        lookback_days=120,
        volatility_window=20,
        trend_window=50,
        rsi_period=14,
        atr_multiplier=2.0,
        min_edge_threshold=0.015,  # 1.5% edge for equities
        data_provider="yfinance"
    ),
    "commodity": AssetClassConfig(
        name="commodity",
        lookback_days=180,
        volatility_window=30,
        trend_window=50,
        rsi_period=14,
        atr_multiplier=2.0,
        min_edge_threshold=0.02,
        data_provider="yfinance"
    ),
}


class MultiSourceDataValidator:
    """Validate data across multiple sources for accuracy."""
    
    def __init__(self):
        self.providers = []
        if HAS_OPENBB:
            self.providers.append("openbb")
        self.providers.extend(["yfinance", "ccxt", "binance_direct"])
    
    def fetch_with_validation(
        self,
        symbol: str,
        asset_class: str,
        interval: str = "1d",
        lookback_days: int = 30
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Fetch data from multiple sources and validate consistency.
        
        Returns:
            DataFrame with OHLCV data
            Dict with validation metadata
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)
        
        results = {}
        
        # Try OpenBB first (if available)
        if HAS_OPENBB:
            try:
                if asset_class == "crypto":
                    data = obb.crypto.price.historical(
                        symbol=symbol.replace("-", "").replace("/", ""),
                        start_date=start_date.strftime("%Y-%m-%d"),
                        end_date=end_date.strftime("%Y-%m-%d"),
                        interval=interval
                    )
                else:
                    data = obb.equity.price.historical(
                        symbol=symbol,
                        start_date=start_date.strftime("%Y-%m-%d"),
                        end_date=end_date.strftime("%Y-%m-%d"),
                        interval=interval
                    )
                results["openbb"] = data.to_df()
            except Exception as e:
                logger.warning(f"OpenBB fetch failed: {e}")
        
        # Try yfinance
        try:
            import yfinance as yf
            ticker = yf.Ticker(symbol)
            df = ticker.history(
                start=start_date,
                end=end_date,
                interval=interval
            )
            if not df.empty:
                results["yfinance"] = df
        except Exception as e:
            logger.warning(f"yfinance fetch failed: {e}")
        
        # Validate across sources
        validation = self._validate_sources(results)
        
        # Return best source (prioritize OpenBB, then yfinance)
        if "openbb" in results:
            return results["openbb"], validation
        elif "yfinance" in results:
            return results["yfinance"], validation
        else:
            return pd.DataFrame(), validation
    
    def _validate_sources(self, results: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """Validate consistency across data sources."""
        validation = {
            "sources_tried": list(results.keys()),
            "sources_success": len(results),
            "price_divergence": None,
            "warnings": []
        }
        
        if len(results) >= 2:
            # Check price divergence between sources
            prices = {}
            for source, df in results.items():
                if not df.empty and "close" in df.columns:
                    prices[source] = df["close"].iloc[-1]
            
            if len(prices) >= 2:
                price_values = list(prices.values())
                divergence = max(price_values) / min(price_values) - 1
                validation["price_divergence"] = divergence
                
                if divergence > 0.01:  # 1% divergence
                    validation["warnings"].append(
                        f"High price divergence: {divergence:.2%}"
                    )
        
        return validation


class VectorizedEdgeCalculator:
    """Calculate edge using vectorized operations (vectorbt)."""
    
    def __init__(self):
        self.validator = MultiSourceDataValidator()
    
    def calculate_edge(
        self,
        symbol: str,
        asset_class: str,
        strategy_signals: pd.Series,
        interval: str = "1d"
    ) -> Dict[str, Any]:
        """
        Calculate edge for a given symbol and strategy.
        
        Args:
            symbol: Trading symbol
            asset_class: crypto, forex, equity, commodity
            strategy_signals: Boolean series of entry signals
            interval: Data interval
        
        Returns:
            Dict with edge metrics
        """
        config = ASSET_CONFIGS.get(asset_class, ASSET_CONFIGS["crypto"])
        
        # Fetch data
        df, validation = self.validator.fetch_with_validation(
            symbol=symbol,
            asset_class=asset_class,
            interval=interval,
            lookback_days=config.lookback_days
        )
        
        if df.empty:
            return {"error": "No data available", "edge": 0.0}
        
        # Calculate technical indicators
        df = self._add_indicators(df, config)
        
        # Calculate edge metrics
        edge_metrics = self._calculate_edge_metrics(
            df=df,
            signals=strategy_signals,
            config=config
        )
        
        # Add validation info
        edge_metrics["data_validation"] = validation
        edge_metrics["asset_class"] = asset_class
        edge_metrics["symbol"] = symbol
        
        return edge_metrics
    
    def _add_indicators(
        self,
        df: pd.DataFrame,
        config: AssetClassConfig
    ) -> pd.DataFrame:
        """Add technical indicators to dataframe."""
        # Ensure we have required columns
        if "close" not in df.columns:
            return df
        
        close = df["close"]
        
        # RSI
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(window=config.rsi_period).mean()
        loss = (-delta.clip(upper=0)).rolling(window=config.rsi_period).mean()
        rs = gain / loss.replace(0, pd.NA)
        df["rsi"] = 100 - (100 / (1 + rs))
        
        # ATR
        high_low = df["high"] - df["low"]
        high_close = np.abs(df["high"] - df["close"].shift())
        low_close = np.abs(df["low"] - df["close"].shift())
        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = ranges.max(axis=1)
        df["atr"] = true_range.rolling(window=config.volatility_window).mean()
        
        # Trend (EMA)
        df["ema_fast"] = close.ewm(span=config.trend_window//2).mean()
        df["ema_slow"] = close.ewm(span=config.trend_window).mean()
        df["trend"] = np.where(df["ema_fast"] > df["ema_slow"], 1, -1)
        
        # Volatility
        df["volatility"] = close.pct_change().rolling(window=config.volatility_window).std()
        
        return df
    
    def _calculate_edge_metrics(
        self,
        df: pd.DataFrame,
        signals: pd.Series,
        config: AssetClassConfig
    ) -> Dict[str, Any]:
        """Calculate edge metrics from data and signals."""
        if HAS_VECTORBT and len(df) == len(signals):
            # Use vectorbt for fast calculation
            return self._calculate_with_vectorbt(df, signals, config)
        else:
            # Fallback to pandas calculation
            return self._calculate_with_pandas(df, signals, config)
    
    def _calculate_with_vectorbt(
        self,
        df: pd.DataFrame,
        signals: pd.Series,
        config: AssetClassConfig
    ) -> Dict[str, Any]:
        """Calculate edge using vectorbt."""
        try:
            close = df["close"]
            
            # Create portfolio
            portfolio = vbt.Portfolio.from_signals(
                close=close,
                entries=signals,
                exits=~signals,
                freq='1d',
                fees=0.001,
                slippage=0.001
            )
            
            return {
                "edge": portfolio.total_return(),
                "sharpe_ratio": portfolio.sharpe_ratio(),
                "max_drawdown": portfolio.max_drawdown(),
                "win_rate": portfolio.trades.win_rate(),
                "profit_factor": portfolio.trades.profit_factor(),
                "total_trades": len(portfolio.trades),
                "method": "vectorbt"
            }
        except Exception as e:
            logger.warning(f"vectorbt calculation failed: {e}")
            return self._calculate_with_pandas(df, signals, config)
    
    def _calculate_with_pandas(
        self,
        df: pd.DataFrame,
        signals: pd.Series,
        config: AssetClassConfig
    ) -> Dict[str, Any]:
        """Calculate edge using pandas (fallback)."""
        close = df["close"]
        
        # Calculate returns
        returns = close.pct_change().shift(-1)  # Next period return
        
        # Signal returns
        signal_returns = returns[signals]
        
        if len(signal_returns) == 0:
            return {
                "edge": 0.0,
                "sharpe_ratio": 0.0,
                "max_drawdown": 0.0,
                "win_rate": 0.0,
                "profit_factor": 0.0,
                "total_trades": 0,
                "method": "pandas"
            }
        
        # Calculate metrics
        win_rate = (signal_returns > 0).mean()
        avg_win = signal_returns[signal_returns > 0].mean() if (signal_returns > 0).any() else 0
        avg_loss = signal_returns[signal_returns < 0].mean() if (signal_returns < 0).any() else 0
        profit_factor = abs(avg_win / avg_loss) if avg_loss != 0 else 0
        
        # Cumulative returns
        cumulative = (1 + signal_returns.fillna(0)).cumprod()
        max_dd = (cumulative / cumulative.cummax() - 1).min()
        
        # Sharpe (simplified)
        sharpe = signal_returns.mean() / signal_returns.std() * np.sqrt(252) if signal_returns.std() != 0 else 0
        
        return {
            "edge": cumulative.iloc[-1] - 1 if len(cumulative) > 0 else 0,
            "sharpe_ratio": sharpe,
            "max_drawdown": max_dd,
            "win_rate": win_rate,
            "profit_factor": profit_factor,
            "total_trades": len(signal_returns),
            "method": "pandas"
        }


class EdgeDetector:
    """Main edge detection interface."""
    
    def __init__(self):
        self.calculator = VectorizedEdgeCalculator()
        self.validator = MultiSourceDataValidator()
    
    def detect_edge(
        self,
        symbol: str,
        asset_class: str,
        strategy_name: str,
        entry_signals: Optional[pd.Series] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Detect edge for a symbol using specified strategy.
        
        Args:
            symbol: Trading symbol
            asset_class: crypto, forex, equity, commodity
            strategy_name: Name of strategy to evaluate
            entry_signals: Optional pre-computed signals
            **kwargs: Additional parameters
        
        Returns:
            Edge detection results
        """
        config = ASSET_CONFIGS.get(asset_class, ASSET_CONFIGS["crypto"])
        
        # Generate default signals if not provided
        if entry_signals is None:
            entry_signals = self._generate_default_signals(symbol, asset_class, strategy_name)
        
        # Calculate edge
        edge_result = self.calculator.calculate_edge(
            symbol=symbol,
            asset_class=asset_class,
            strategy_signals=entry_signals
        )
        
        # Add metadata
        edge_result["strategy"] = strategy_name
        edge_result["config"] = config.__dict__
        edge_result["timestamp"] = datetime.now().isoformat()
        
        # Determine if edge is significant
        edge_result["is_edge_significant"] = edge_result.get("edge", 0) > config.min_edge_threshold
        
        return edge_result
    
    def _generate_default_signals(
        self,
        symbol: str,
        asset_class: str,
        strategy_name: str
    ) -> pd.Series:
        """Generate default signals for testing."""
        # This would be replaced with actual strategy logic
        df, _ = self.validator.fetch_with_validation(
            symbol=symbol,
            asset_class=asset_class,
            lookback_days=30
        )
        
        if df.empty:
            return pd.Series()
        
        # Simple RSI strategy as default
        close = df["close"]
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(window=14).mean()
        loss = (-delta.clip(upper=0)).rolling(window=14).mean()
        rs = gain / loss.replace(0, pd.NA)
        rsi = 100 - (100 / (1 + rs))
        
        # Buy when RSI < 30
        signals = rsi < 30
        return signals.fillna(False)
    
    def optimize_parameters(
        self,
        symbol: str,
        asset_class: str,
        strategy_name: str,
        param_ranges: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Optimize strategy parameters for maximum edge.
        
        This is a simplified version - full implementation would use
        freqtrade's hyperopt or optuna for Bayesian optimization.
        """
        config = ASSET_CONFIGS.get(asset_class, ASSET_CONFIGS["crypto"])
        
        if param_ranges is None:
            param_ranges = {
                "rsi_period": range(10, 25, 2),
                "atr_multiplier": np.arange(1.5, 3.5, 0.5),
            }
        
        best_edge = -np.inf
        best_params = {}
        
        # Grid search (simplified)
        for rsi_p in param_ranges["rsi_period"]:
            for atr_m in param_ranges["atr_multiplier"]:
                # Test these parameters
                test_config = AssetClassConfig(
                    name=config.name,
                    lookback_days=config.lookback_days,
                    volatility_window=config.volatility_window,
                    trend_window=config.trend_window,
                    rsi_period=rsi_p,
                    atr_multiplier=atr_m,
                    min_edge_threshold=config.min_edge_threshold
                )
                
                # Calculate edge with these params
                # (Simplified - would need actual signal generation)
                edge = np.random.random() * 0.1  # Placeholder
                
                if edge > best_edge:
                    best_edge = edge
                    best_params = {
                        "rsi_period": rsi_p,
                        "atr_multiplier": atr_m
                    }
        
        return {
            "best_params": best_params,
            "best_edge": best_edge,
            "asset_class": asset_class,
            "symbol": symbol,
            "method": "grid_search"
        }


# Convenience function for quick edge detection
def detect_edge(
    symbol: str,
    asset_class: str = "crypto",
    strategy: str = "default"
) -> Dict[str, Any]:
    """
    Quick edge detection function.
    
    Example:
        >>> result = detect_edge("BTCUSDT", "crypto", "momentum")
        >>> print(f"Edge: {result['edge']:.2%}")
        >>> print(f"Sharpe: {result['sharpe_ratio']:.2f}")
    """
    detector = EdgeDetector()
    return detector.detect_edge(
        symbol=symbol,
        asset_class=asset_class,
        strategy_name=strategy
    )


if __name__ == "__main__":
    # Example usage
    print("Enhanced Edge Detection System")
    print("="*60)
    
    # Test with BTC
    result = detect_edge("BTC-USD", "crypto", "test")
    print(f"\nBTC Edge Detection:")
    print(f"  Edge: {result.get('edge', 0):.2%}")
    print(f"  Sharpe: {result.get('sharpe_ratio', 0):.2f}")
    print(f"  Win Rate: {result.get('win_rate', 0):.1%}")
    print(f"  Method: {result.get('method', 'unknown')}")
    print(f"  Data Sources: {result.get('data_validation', {}).get('sources_tried', [])}")
