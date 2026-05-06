"""
Polymarket Sentiment Strategy - Grounded in REAL DATA
Uses live Polymarket API for prediction market sentiment.
"""
import sys
from datetime import datetime
from typing import List, Dict

from real_data import get_polymarket_markets, get_price_data

class PolymarketSentiment:
    def __init__(self):
        self.name = "polymarket_sentiment"

    def generate_picks(self) -> List[Dict]:
        markets = get_polymarket_markets(limit=8)
        price_btc = get_price_data("BTC")
        picks = []

        for m in markets:
            if m.get("volume", 0) > 5_000_000:  # High volume markets only
                confidence = 0.68 + min(m["volume"] / 50_000_000, 0.15)
                picks.append({
                    "signal_id": f"hermes-polymarket-{datetime.now().strftime('%Y%m%d%H%M')}",
                    "ticker": "BTC",
                    "direction": "LONG" if m["yes_price"] > 0.55 else "SHORT",
                    "strategy": "polymarket_sentiment",
                    "confidence": round(min(confidence, 0.88), 2),
                    "source": "hermes_manual_news_social",
                    "rationale": f"Real Polymarket: {m['question'][:60]}... Volume=${m['volume']:,.0f}",
                    "real_data": m
                })
        return picks[:3]  # Limit to top 3
