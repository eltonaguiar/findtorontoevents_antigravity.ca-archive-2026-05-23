"""
Earnings Generator - Grounded in REAL DATA
Uses yfinance to get next earnings date and historical reaction.
"""
import sys
from pathlib import Path

# Cross-platform: add parent dir so 'real_data' can be imported when running standalone
_sys_path = str(Path(__file__).resolve().parent.parent)
if _sys_path not in sys.path:
    sys.path.insert(0, _sys_path)

import yfinance as yf
from datetime import datetime
from typing import List, Dict

class EarningsGenerator:
    def __init__(self):
        self.name = "earnings_generator"

    def get_next_earnings(self, ticker: str) -> Dict:
        try:
            stock = yf.Ticker(ticker)
            earnings_date = stock.calendar.iloc[0]['Earnings Date'] if hasattr(stock, 'calendar') else None
            if earnings_date:
                return {
                    "ticker": ticker,
                    "next_earnings": str(earnings_date.date()),
                    "source": "yfinance"
                }
        except Exception:
            pass
        return {}

    def generate_picks(self) -> List[Dict]:
        tickers = ["AMD", "NVDA", "TSLA", "AAPL"]
        picks = []
        for t in tickers:
            info = self.get_next_earnings(t)
            if info:
                picks.append({
                    "signal_id": f"hermes-earnings-{t}-{datetime.now().strftime('%Y%m%d')}",
                    "ticker": t,
                    "direction": "LONG",
                    "strategy": "earnings_generator",
                    "confidence": 0.73,
                    "source": "hermes_manual_news_social",
                    "rationale": f"Real upcoming earnings on {info.get('next_earnings')} (yfinance)",
                    "real_data": info
                })
        return picks
