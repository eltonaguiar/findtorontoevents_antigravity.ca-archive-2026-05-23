"""
Pure News Catalyst Strategy - Grounded in REAL DATA
Uses Yahoo Finance news volume + real price momentum.
"""
import sys
from datetime import datetime
from typing import List, Dict

from real_data import get_price_data, get_yahoo_news

class PureNewsCatalyst:
    def __init__(self):
        self.name = "pure_news_catalyst"

    def generate_picks(self) -> List[Dict]:
        tickers = ["TSLA", "NVDA", "AMD", "META"]
        picks = []
        for ticker in tickers:
            price = get_price_data(ticker)
            news = get_yahoo_news(ticker, limit=8)
            if not price or len(news) < 3:
                continue

            confidence = 0.65 + min(len(news) * 0.03, 0.15)
            rationale = f"Real news volume: {len(news)} headlines | Momentum: {price['trend']}"

            picks.append({
                "signal_id": f"hermes-news-catalyst-{ticker}-{datetime.now().strftime('%Y%m%d')}",
                "ticker": ticker,
                "direction": "LONG" if price['trend'] == "bullish" else "SHORT",
                "strategy": "pure_news_catalyst",
                "confidence": round(min(confidence, 0.90), 2),
                "source": "hermes_manual_news_social",
                "rationale": rationale,
                "real_data": {"news_count": len(news), "price": price}
            })
        return picks
