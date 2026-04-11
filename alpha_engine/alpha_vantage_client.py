"""
Alpha Vantage API Client for EQUITY Signals

Provides:
- Real-time and historical stock data
- Technical indicators (SMA, EMA, RSI, MACD, BBANDS)
- Signal generation based on indicator crossovers
- Sector performance data

API: https://www.alphavantage.co/documentation/
Free tier: 25 requests/day, 500 requests/day for premium

Usage:
    client = AlphaVantageClient(api_key="YOUR_KEY")
    signals = client.get_signals(["AAPL", "MSFT", "GOOGL"])
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Optional, Any
import os
import time
import logging
from datetime import datetime, timezone
from enum import Enum
import requests

# Try to import from existing infrastructure
try:
    from alpha_engine.config import EQUITY_SYMBOLS
except ImportError:
    EQUITY_SYMBOLS = {}

logger = logging.getLogger(__name__)


class SignalDirection(Enum):
    """Trading signal direction."""
    LONG = "LONG"
    SHORT = "SHORT"
    NEUTRAL = "NEUTRAL"


@dataclass
class EquitySignal:
    """A single equity trading signal."""
    symbol: str
    direction: SignalDirection
    confidence: float
    entry_price: float
    take_profit: float
    stop_loss: float
    strategy: str
    source: str = "alpha_vantage"
    metadata: Dict[str, Any] = None
    
    def to_dict(self) -> Dict:
        """Convert to pick dictionary format."""
        return {
            "symbol": self.symbol,
            "direction": self.direction.value,
            "confidence": self.confidence,
            "entry_price": self.entry_price,
            "take_profit": self.take_profit,
            "stop_loss": self.stop_loss,
            "strategy": self.strategy,
            "source_system": self.source,
            "asset_class": "EQUITY",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "metadata": self.metadata or {}
        }


class AlphaVantageClient:
    """
    Alpha Vantage API client for equity signals.
    
    Generates signals based on:
    - RSI overbought/oversold conditions
    - MACD crossovers
    - Price vs Moving Averages
    - Bollinger Band breakouts
    """
    
    BASE_URL = "https://www.alphavantage.co/query"
    
    # Rate limiting for free tier (5 requests/minute)
    RATE_LIMIT_DELAY = 12.0  # seconds between requests
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the Alpha Vantage client.
        
        Args:
            api_key: Alpha Vantage API key. Falls back to ALPHA_VANTAGE_API_KEY env var.
        """
        self.api_key = api_key or os.environ.get("ALPHA_VANTAGE_API_KEY", "demo")
        self._last_request_time = 0.0
        self._request_count = 0
        
        # Signal configuration
        self.rsi_oversold = 30
        self.rsi_overbought = 70
        self.rsi_neutral = 50
        self.atr_mult_sl = 2.0
        self.atr_mult_tp = 3.0
    
    def _rate_limit(self):
        """Apply rate limiting to respect API limits."""
        now = time.time()
        elapsed = now - self._last_request_time
        if elapsed < self.RATE_LIMIT_DELAY:
            time.sleep(self.RATE_LIMIT_DELAY - elapsed)
        self._last_request_time = time.time()
        self._request_count += 1
    
    def _make_request(self, params: Dict) -> Optional[Dict]:
        """Make an API request with rate limiting."""
        self._rate_limit()
        try:
            response = requests.get(self.BASE_URL, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Check for API limit message
            if "Note" in data or "Information" in data:
                logger.warning(f"Alpha Vantage rate limit: {data.get('Note') or data.get('Information')}")
                return None
            
            return data
        except Exception as e:
            logger.error(f"Alpha Vantage API error: {e}")
            return None
    
    def get_quote(self, symbol: str) -> Optional[Dict]:
        """
        Get real-time quote for a symbol.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL", "MSFT")
            
        Returns:
            Quote data dict or None on error
        """
        params = {
            "function": "GLOBAL_QUOTE",
            "symbol": symbol,
            "apikey": self.api_key
        }
        data = self._make_request(params)
        if data and "Global Quote" in data:
            return data["Global Quote"]
        return None
    
    def get_technical_indicators(self, symbol: str, indicator: str = "SMA", 
                                  interval: str = "daily", period: int = 20) -> Optional[Dict]:
        """
        Get technical indicator data.
        
        Args:
            symbol: Stock symbol
            indicator: Indicator name (SMA, EMA, RSI, MACD, BBANDS)
            interval: Time interval (1min, 5min, 15min, 30min, 60min, daily, weekly, monthly)
            period: Number of data points for the indicator
            
        Returns:
            Indicator data dict or None on error
        """
        # Map indicator names to API function names
        indicator_functions = {
            "SMA": "SMA",
            "EMA": "EMA", 
            "RSI": "RSI",
            "MACD": "MACD",
            "BBANDS": "BBANDS"
        }
        
        func = indicator_functions.get(indicator, "SMA")
        params = {
            "function": func,
            "symbol": symbol,
            "interval": interval,
            "time_period": period,
            "series_type": "close",
            "apikey": self.api_key
        }
        
        data = self._make_request(params)
        if data and func in data:
            return data[func]
        return None
    
    def get_intraday(self, symbol: str, interval: str = "5min") -> Optional[Dict]:
        """Get intraday time series data."""
        params = {
            "function": "TIME_SERIES_INTRADAY",
            "symbol": symbol,
            "interval": interval,
            "outputsize": "compact",
            "apikey": self.api_key
        }
        data = self._make_request(params)
        if data and f"Time Series ({interval})" in data:
            return data[f"Time Series ({interval})"]
        return None
    
    def get_daily(self, symbol: str, output_size: str = "compact") -> Optional[Dict]:
        """Get daily time series data."""
        params = {
            "function": "TIME_SERIES_DAILY",
            "symbol": symbol,
            "outputsize": output_size,
            "apikey": self.api_key
        }
        data = self._make_request(params)
        if data and "Time Series (Daily)" in data:
            return data["Time Series (Daily)"]
        return None
    
    def _parse_technical_indicator(self, indicator_data: Dict, indicator_type: str) -> Optional[float]:
        """Parse the latest value from technical indicator data."""
        if not indicator_data or "data" not in indicator_data:
            return None
        data = indicator_data["data"]
        if data and len(data) > 0:
            try:
                return float(data[0].get(indicator_type.lower(), 0))
            except (ValueError, TypeError):
                return None
        return None
    
    def analyze_symbol(self, symbol: str) -> Optional[EquitySignal]:
        """
        Analyze a symbol and generate a trading signal.
        
        Uses multiple indicators to build a composite signal:
        - RSI: Overbought (>70) = short, Oversold (<30) = long
        - MACD: Golden cross = long, Death cross = short
        - Price vs SMA: Price above = long, below = short
        
        Args:
            symbol: Stock symbol to analyze
            
        Returns:
            EquitySignal if signal generated, None if no clear signal
        """
        signals = []
        weights = []
        
        # Get daily data
        daily = self.get_daily(symbol)
        if not daily:
            logger.warning(f"No daily data for {symbol}")
            return None
        
        # Get latest price
        dates = sorted(daily.keys(), reverse=True)
        if not dates:
            return None
        
        latest_date = dates[0]
        latest = daily[latest_date]
        current_price = float(latest.get("4. close", 0))
        
        if current_price <= 0:
            return None
        
        # 1. RSI Analysis
        rsi_data = self.get_technical_indicators(symbol, "RSI", "daily", 14)
        if rsi_data and "data" in rsi_data:
            try:
                rsi = float(rsi_data["data"][0].get("RSI", 50))
                if rsi < self.rsi_oversold:
                    signals.append(SignalDirection.LONG)
                    weights.append(2.0)
                    logger.info(f"{symbol} RSI={rsi:.1f} -> Oversold (LONG)")
                elif rsi > self.rsi_overbought:
                    signals.append(SignalDirection.SHORT)
                    weights.append(2.0)
                    logger.info(f"{symbol} RSI={rsi:.1f} -> Overbought (SHORT)")
                elif rsi < self.rsi_neutral:
                    signals.append(SignalDirection.LONG)
                    weights.append(0.5)
                elif rsi > self.rsi_neutral:
                    signals.append(SignalDirection.SHORT)
                    weights.append(0.5)
            except (ValueError, TypeError, KeyError):
                pass
        
        # 2. SMA Analysis (20-day and 50-day)
        for period in [20, 50]:
            sma_data = self.get_technical_indicators(symbol, "SMA", "daily", period)
            if sma_data and "data" in sma_data:
                try:
                    sma = float(sma_data["data"][0].get("SMA", 0))
                    if sma > 0:
                        if current_price > sma:
                            signals.append(SignalDirection.LONG)
                            weights.append(1.0 if period == 20 else 1.5)
                        else:
                            signals.append(SignalDirection.SHORT)
                            weights.append(1.0 if period == 20 else 1.5)
                except (ValueError, TypeError, KeyError):
                    pass
        
        # 3. MACD Analysis
        macd_data = self.get_technical_indicators(symbol, "MACD", "daily", 12)
        if macd_data and "data" in macd_data:
            try:
                macd = float(macd_data["data"][0].get("MACD", 0))
                signal = float(macd_data["data"][0].get("MACD_Signal", 0))
                if macd > signal:
                    signals.append(SignalDirection.LONG)
                    weights.append(2.0)
                elif macd < signal:
                    signals.append(SignalDirection.SHORT)
                    weights.append(2.0)
            except (ValueError, TypeError, KeyError):
                pass
        
        # 4. Bollinger Bands Analysis
        bb_data = self.get_technical_indicators(symbol, "BBANDS", "daily", 20)
        if bb_data and "data" in bb_data:
            try:
                bb_upper = float(bb_data["data"][0].get("BB Upper", 0))
                bb_lower = float(bb_data["data"][0].get("BB Lower", 0))
                if bb_upper > 0 and bb_lower > 0:
                    if current_price <= bb_lower:
                        signals.append(SignalDirection.LONG)
                        weights.append(1.5)
                    elif current_price >= bb_upper:
                        signals.append(SignalDirection.SHORT)
                        weights.append(1.5)
            except (ValueError, TypeError, KeyError):
                pass
        
        # Aggregate signals
        if not signals:
            return None
        
        # Calculate weighted direction
        long_count = sum(1 for s in signals if s == SignalDirection.LONG)
        short_count = sum(1 for s in signals if s == SignalDirection.SHORT)
        
        total_weight = sum(weights)
        long_weight = sum(w for s, w in zip(signals, weights) if s == SignalDirection.LONG)
        short_weight = sum(w for s, w in zip(signals, weights) if s == SignalDirection.SHORT)
        
        # Determine final direction based on weighted vote
        if long_weight > short_weight * 1.2:  # Require 20% margin
            direction = SignalDirection.LONG
            confidence = min(0.95, long_weight / total_weight * 1.5)
        elif short_weight > long_weight * 1.2:
            direction = SignalDirection.SHORT
            confidence = min(0.95, short_weight / total_weight * 1.5)
        else:
            direction = SignalDirection.NEUTRAL
            confidence = 0.3
        
        if direction == SignalDirection.NEUTRAL:
            return None
        
        # Calculate ATR for stop loss (approximate using daily range)
        try:
            high = float(latest.get("2. high", current_price))
            low = float(latest.get("3. low", current_price))
            atr = (high - low) / current_price  # Normalized ATR
        except:
            atr = 0.02  # Default 2%
        
        # Calculate TP/SL
        if direction == SignalDirection.LONG:
            stop_loss = current_price * (1 - self.atr_mult_sl * atr)
            take_profit = current_price * (1 + self.atr_mult_tp * atr)
        else:
            stop_loss = current_price * (1 + self.atr_mult_sl * atr)
            take_profit = current_price * (1 - self.atr_mult_tp * atr)
        
        return EquitySignal(
            symbol=symbol,
            direction=direction,
            confidence=confidence,
            entry_price=current_price,
            take_profit=take_profit,
            stop_loss=stop_loss,
            strategy="alpha_vantage_technical",
            metadata={
                "signals_count": len(signals),
                "long_weight": long_weight,
                "short_weight": short_weight,
                "latest_date": latest_date
            }
        )
    
    def get_signals(self, symbols: Optional[List[str]] = None) -> List[EquitySignal]:
        """
        Get trading signals for a list of symbols.
        
        Args:
            symbols: List of stock symbols. If None, uses EQUITY_SYMBOLS from config.
            
        Returns:
            List of EquitySignal objects
        """
        if symbols is None:
            # Get default symbols from config
            if EQUITY_SYMBOLS:
                symbols = list(EQUITY_SYMBOLS.keys())[:20]  # Limit to avoid rate limits
            else:
                # Default major stocks
                symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "JPM", "V", "JNJ"]
        
        signals = []
        for symbol in symbols:
            try:
                signal = self.analyze_symbol(symbol)
                if signal and signal.direction != SignalDirection.NEUTRAL:
                    signals.append(signal)
                    logger.info(f"Generated signal: {signal.symbol} {signal.direction.value} {signal.confidence:.2f}")
            except Exception as e:
                logger.error(f"Error analyzing {symbol}: {e}")
                continue
            
            # Stop if we've generated enough signals
            if len(signals) >= 10:
                break
        
        return signals
    
    def get_signals_as_picks(self, symbols: Optional[List[str]] = None) -> List[Dict]:
        """
        Get signals formatted as pick dictionaries for the pipeline.
        
        Args:
            symbols: List of stock symbols
            
        Returns:
            List of pick dictionaries
        """
        signals = self.get_signals(symbols)
        return [s.to_dict() for s in signals]


def run_alpha_vantage_scan() -> List[Dict]:
    """
    Run a scan and return picks in standard format.
    
    Usage in scanner/pipeline:
        picks = run_alpha_vantage_scan()
    """
    api_key = os.environ.get("ALPHA_VANTAGE_API_KEY")
    client = AlphaVantageClient(api_key=api_key)
    return client.get_signals_as_picks()


if __name__ == "__main__":
    # Demo run
    logging.basicConfig(level=logging.INFO)
    
    client = AlphaVantageClient()
    signals = client.get_signals(["AAPL", "MSFT", "GOOGL", "NVDA", "TSLA"])
    
    print(f"\nGenerated {len(signals)} signals:")
    for s in signals:
        print(f"  {s.symbol}: {s.direction.value} @ ${s.entry_price:.2f} "
              f"(TP: ${s.take_profit:.2f}, SL: ${s.stop_loss:.2f}) "
              f"Conf: {s.confidence:.2f}")