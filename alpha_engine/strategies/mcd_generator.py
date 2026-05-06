"""
MCD Generator (Momentum + Catalyst + Divergence) - Grounded in REAL DATA
Uses yfinance for momentum + real news for catalyst.
"""
import sys
from pathlib import Path

# Cross-platform: add parent dir so 'real_data' can be imported when running standalone
_sys_path = str(Path(__file__).resolve().parent.parent)
if _sys_path not in sys.path:
    sys.path.insert(0, _sys_path)

from datetime import datetime
from typing import List, Dict

from real_data import get_price_data, get_yahoo_news

class MCDGenerator:
    def __init__(self):
        self.name = "mcd_generator"

    def generate_picks(self) -> List[Dict]:
        tickers = ["NVDA", "BTC", "ETH"]
        picks = []
        for ticker in tickers:
            price = get_price_data(ticker)
            news = get_yahoo_news(ticker)
            if not price:
                continue

            confidence = 0.68
            rationale = f"Real momentum: {price['trend']}, vol={price['volatility']:.2f}"
            if news:
                confidence += 0.08
                rationale += f" | {len(news)} news catalysts"

            picks.append({
                "signal_id": f"hermes-mcd-{ticker}-{datetime.now().strftime('%Y%m%d')}",
                "ticker": ticker,
                "direction": "LONG" if price['trend'] == "bullish" else "SHORT",
                "strategy": "mcd_generator",
                "confidence": round(min(confidence, 0.91), 2),
                "source": "hermes_manual_news_social",
                "rationale": rationale,
                "real_data": {"price": price, "news_count": len(news)}
            })
        return picks
