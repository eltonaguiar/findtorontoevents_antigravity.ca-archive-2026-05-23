#!/usr/bin/env python3
"""
Volatility Models Integration (ARCH + Prophet)

This module provides volatility forecasting using ARCH/GARCH models
and trend/seasonality decomposition using Prophet.
"""

import logging
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VolatilityForecaster:
    """
    Volatility forecasting using ARCH/GARCH models.
    
    Provides volatility predictions for risk management and
    position sizing in trading strategies.
    """
    
    def __init__(self, model_type: str = "GARCH"):
        """
        Initialize volatility forecaster.
        
        Args:
            model_type: Type of model ("GARCH", "EGARCH", "HARCH")
        """
        try:
            from arch import arch_model
            self.arch_model = arch_model
            self.model_type = model_type
            self.model = None
            self.results = None
            logger.info(f"Volatility forecaster initialized: {model_type}")
        except ImportError:
            logger.error("ARCH not installed. Run: pip install arch")
            raise
    
    def fit(self, returns: pd.Series, p: int = 1, q: int = 1) -> None:
        """
        Fit ARCH/GARCH model to returns data.
        
        Args:
            returns: Time series of returns
            p: GARCH order
            q: ARCH order
        """
        try:
            # Create model
            self.model = self.arch_model(
                returns,
                vol=self.model_type,
                p=p,
                q=q,
                rescale=False
            )
            
            # Fit model
            self.results = self.model.fit(disp="off")
            
            logger.info(f"{self.model_type} model fitted successfully")
            
        except Exception as e:
            logger.error(f"Error fitting {self.model_type} model: {e}")
            raise
    
    def forecast_volatility(
        self,
        horizon: int = 5,
        method: str = "analytic"
    ) -> pd.DataFrame:
        """
        Forecast future volatility.
        
        Args:
            horizon: Forecast horizon (days)
            method: Forecast method ("analytic" or "simulation")
            
        Returns:
            DataFrame with volatility forecasts
        """
        if self.results is None:
            raise ValueError("Model not fitted. Call fit() first.")
        
        try:
            # Generate forecast
            forecasts = self.results.forecast(horizon=horizon, method=method)
            
            # Extract volatility forecasts
            variance_forecast = forecasts.variance.values[-1]
            volatility_forecast = np.sqrt(variance_forecast)
            
            # Create forecast DataFrame
            forecast_dates = pd.date_range(
                start=pd.Timestamp.now(),
                periods=horizon,
                freq="D"
            )
            
            forecast_df = pd.DataFrame({
                "date": forecast_dates,
                "forecasted_variance": variance_forecast,
                "forecasted_volatility": volatility_forecast,
                "annualized_volatility": volatility_forecast * np.sqrt(252)
            })
            
            return forecast_df
            
        except Exception as e:
            logger.error(f"Error forecasting volatility: {e}")
            return pd.DataFrame()
    
    def get_model_summary(self) -> str:
        """Get model summary as string."""
        if self.results is None:
            return "Model not fitted yet."
        return str(self.results.summary())
    
    def calculate_value_at_risk(
        self,
        returns: pd.Series,
        confidence_level: float = 0.95
    ) -> float:
        """
        Calculate Value at Risk using GARCH volatility.
        
        Args:
            returns: Historical returns
            confidence_level: VaR confidence level
            
        Returns:
            VaR value
        """
        if self.results is None:
            self.fit(returns)
        
        # Get conditional volatility
        conditional_vol = self.results.conditional_volatility
        
        # Calculate VaR
        z_score = np.percentile(returns, (1 - confidence_level) * 100)
        var = z_score * conditional_vol.iloc[-1]
        
        return var


class TrendForecaster:
    """
    Trend and seasonality forecasting using Prophet.
    
    Provides trend decomposition and forecasting for time series
    with strong seasonal patterns (useful for commodities, FX).
    """
    
    def __init__(self):
        """Initialize Prophet forecaster."""
        try:
            from prophet import Prophet
            self.Prophet = Prophet
            self.model = None
            logger.info("Prophet forecaster initialized")
        except ImportError:
            logger.error("Prophet not installed. Run: pip install prophet")
            raise
    
    def fit(self, df: pd.DataFrame, changepoint_prior_scale: float = 0.05) -> None:
        """
        Fit Prophet model.
        
        Args:
            df: DataFrame with 'ds' (datetime) and 'y' (value) columns
            changepoint_prior_scale: Flexibility of trend
        """
        try:
            # Create and fit model
            self.model = self.Prophet(
                changepoint_prior_scale=changepoint_prior_scale,
                yearly_seasonality=True,
                weekly_seasonality=True,
                daily_seasonality=False
            )
            
            self.model.fit(df)
            logger.info("Prophet model fitted successfully")
            
        except Exception as e:
            logger.error(f"Error fitting Prophet model: {e}")
            raise
    
    def forecast(
        self,
        periods: int = 30,
        freq: str = "D"
    ) -> pd.DataFrame:
        """
        Generate forecast.
        
        Args:
            periods: Number of periods to forecast
            freq: Frequency of forecast
            
        Returns:
            DataFrame with forecast
        """
        if self.model is None:
            raise ValueError("Model not fitted. Call fit() first.")
        
        try:
            # Create future dataframe
            future = self.model.make_future_dataframe(periods=periods, freq=freq)
            
            # Generate forecast
            forecast = self.model.predict(future)
            
            # Return relevant columns
            return forecast[["ds", "yhat", "yhat_lower", "yhat_upper", "trend"]]
            
        except Exception as e:
            logger.error(f"Error generating forecast: {e}")
            return pd.DataFrame()
    
    def decompose_components(self, forecast: pd.DataFrame) -> Dict:
        """
        Decompose forecast into trend and seasonal components.
        
        Args:
            forecast: Forecast DataFrame from Prophet
            
        Returns:
            Dictionary with components
        """
        components = {
            "trend": forecast["trend"].values,
            "forecast": forecast["yhat"].values,
            "lower_bound": forecast["yhat_lower"].values,
            "upper_bound": forecast["yhat_upper"].values
        }
        
        # Add seasonal components if present
        if "yearly" in forecast.columns:
            components["yearly_seasonality"] = forecast["yearly"].values
        if "weekly" in forecast.columns:
            components["weekly_seasonality"] = forecast["weekly"].values
        
        return components
    
    def detect_changepoints(self) -> List:
        """
        Detect significant trend changepoints.
        
        Returns:
            List of changepoint dates
        """
        if self.model is None:
            return []
        
        # Get changepoints
        changepoints = self.model.changepoints
        
        return changepoints.tolist()


class VolatilityAnalyzer:
    """
    Combined volatility and trend analysis.
    
    Provides comprehensive analysis for trading decisions.
    """
    
    def __init__(self):
        """Initialize analyzer."""
        self.vol_forecaster = VolatilityForecaster()
        self.trend_forecaster = TrendForecaster()
    
    def analyze_asset(
        self,
        prices: pd.Series,
        forecast_horizon: int = 5
    ) -> Dict:
        """
        Comprehensive analysis of an asset.
        
        Args:
            prices: Price time series
            forecast_horizon: Forecast horizon in days
            
        Returns:
            Dictionary with analysis results
        """
        # Calculate returns
        returns = prices.pct_change().dropna()
        
        # Volatility analysis
        self.vol_forecaster.fit(returns)
        vol_forecast = self.vol_forecaster.forecast_volatility(horizon=forecast_horizon)
        
        # Trend analysis
        df = pd.DataFrame({
            "ds": prices.index,
            "y": prices.values
        })
        self.trend_forecaster.fit(df)
        trend_forecast = self.trend_forecaster.forecast(periods=forecast_horizon)
        
        # Calculate VaR
        var_95 = self.vol_forecaster.calculate_value_at_risk(returns, 0.95)
        var_99 = self.vol_forecaster.calculate_value_at_risk(returns, 0.99)
        
        # Compile results
        analysis = {
            "current_volatility": returns.std() * np.sqrt(252),
            "forecasted_volatility": vol_forecast["annualized_volatility"].iloc[0] if not vol_forecast.empty else None,
            "volatility_trend": "increasing" if vol_forecast["forecasted_volatility"].iloc[-1] > vol_forecast["forecasted_volatility"].iloc[0] else "decreasing" if not vol_forecast.empty else "unknown",
            "var_95": var_95,
            "var_99": var_99,
            "trend_direction": "up" if trend_forecast["trend"].iloc[-1] > trend_forecast["trend"].iloc[0] else "down" if not trend_forecast.empty else "unknown",
            "forecast_dates": trend_forecast["ds"].tolist()[-forecast_horizon:] if not trend_forecast.empty else [],
            "price_forecast": trend_forecast["yhat"].tolist()[-forecast_horizon:] if not trend_forecast.empty else []
        }
        
        return analysis


# Example usage
if __name__ == "__main__":
    print("Testing Volatility Models...")
    
    try:
        # Create sample price data
        np.random.seed(42)
        dates = pd.date_range('2024-01-01', periods=252, freq='D')
        returns = np.random.normal(0.001, 0.02, 252)
        prices = 100 * (1 + returns).cumprod()
        price_series = pd.Series(prices, index=dates)
        returns_series = pd.Series(returns, index=dates)
        
        print("\n1. Testing GARCH Volatility Model:")
        vol_forecaster = VolatilityForecaster(model_type="GARCH")
        vol_forecaster.fit(returns_series)
        
        # Forecast volatility
        vol_forecast = vol_forecaster.forecast_volatility(horizon=5)
        print(f"   Current volatility: {returns_series.std() * np.sqrt(252):.2%}")
        print(f"   Forecasted volatility (5 days): {vol_forecast['annualized_volatility'].iloc[-1]:.2%}" if not vol_forecast.empty else "   Forecast failed")
        
        # Calculate VaR
        var_95 = vol_forecaster.calculate_value_at_risk(returns_series, 0.95)
        print(f"   VaR (95%): {var_95:.2%}")
        
        print("\n2. Testing Prophet Trend Model:")
        trend_forecaster = TrendForecaster()
        
        # Prepare data for Prophet
        df = pd.DataFrame({
            "ds": dates,
            "y": prices
        })
        
        trend_forecaster.fit(df)
        forecast = trend_forecaster.forecast(periods=7)
        
        print(f"   Trend direction: {'Up' if forecast['trend'].iloc[-1] > forecast['trend'].iloc[0] else 'Down'}")
        print(f"   Forecasted price (7 days): {forecast['yhat'].iloc[-1]:.2f}")
        
        print("\n3. Testing Combined Analysis:")
        analyzer = VolatilityAnalyzer()
        analysis = analyzer.analyze_asset(price_series, forecast_horizon=5)
        
        print(f"   Current volatility: {analysis['current_volatility']:.2%}")
        print(f"   VaR (95%): {analysis['var_95']:.2%}")
        print(f"   Trend: {analysis['trend_direction']}")
        
        print("\nVolatility models test completed successfully!")
        
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()