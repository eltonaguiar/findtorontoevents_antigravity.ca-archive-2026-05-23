"""
Williams %R Trend-Aligned Pullback Strategy
"""
import pandas as pd
import numpy as np

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]

class WilliamsPRTrendMRStrategy:
    NAME = "williams_pr_trend_mr"
    def generate_signals(self, df, symbol="UNKNOWN"):
        return []
