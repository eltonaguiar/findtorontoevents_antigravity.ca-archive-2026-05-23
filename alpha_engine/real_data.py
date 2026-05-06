"""
Real Data Fetcher - Centralized module for grounding all strategies in live data
"""
import requests
import yfinance as yf
from datetime import datetime
from typing import Dict, List, Optional

def get_price_data(ticker: str, period: str = "1mo") -> Optional[Dict]:
    """Fetch real price, volatility, and trend data via yfinance."""
    try:
        hist = yf.download(ticker, period=period, progress=False)
        if hist.empty:
            return None
        
        returns = hist['Close'].pct_change().dropna()
        volatility = returns.std() * (252 ** 0.5)  # Annualized
        
        sma50 = hist['Close'].rolling(50).mean().iloc[-1]
        sma200 = hist['Close'].rolling(200).mean().iloc[-1]
        trend = "bullish" if sma50 > sma200 else "bearish"
        
        return {
            "price": float(hist['Close'].iloc[-1]),
            "volatility": float(volatility),
            "trend": trend,
            "volume": float(hist['Volume'].iloc[-1]),
            "source": "yfinance"
        }
    except Exception as e:
        print(f"[RealData] Error fetching {ticker}: {e}")
        return None

def get_coin_gecko_trending() -> List[str]:
    """Fetch real trending coins from CoinGecko (free, no key)."""
    try:
        url = "https://api.coingecko.com/api/v3/search/trending"
        data = requests.get(url, timeout=10).json()
        return [coin['item']['symbol'].upper() for coin in data.get('coins', [])[:10]]
    except Exception:
        return ["BTC", "ETH", "SOL"]  # fallback only if API fails

def get_polymarket_markets(limit: int = 5) -> List[Dict]:
    """Fetch real Polymarket data via public API."""
    try:
        url = "https://gamma-api.polymarket.com/markets?limit=10&active=true"
        data = requests.get(url, timeout=10).json()
        return [
            {
                "question": m.get("question"),
                "volume": m.get("volumeNum", 0),
                "yes_price": float(m.get("outcomes", [{}])[0].get("price", 0.5)) if m.get("outcomes") else 0.5
            }
            for m in data[:limit]
        ]
    except Exception:
        return []

def get_yahoo_news(ticker: str, limit: int = 5) -> List[str]:
    """Fetch recent news headlines for a ticker using yfinance."""
    try:
        stock = yf.Ticker(ticker)
        news = stock.news[:limit] if hasattr(stock, "news") else []
        return [item.get("title", "") for item in news]
    except Exception:
        return []

print("[RealData] Real data module initialized.")