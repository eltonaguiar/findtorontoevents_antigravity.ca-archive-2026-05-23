"""
Regime Flip Detector - Incomplete regime gate from previous swarms
Detects bull/bear/volatility regime changes and gates or adjusts picks accordingly.
Integrates with the audit system and hermes_manual_news_social strategy.
"""
import json
from datetime import datetime
from typing import Dict, List

class RegimeFlipDetector:
    def __init__(self):
        self.current_regime = "bull"  # bull, bear, volatile, range
        self.flip_threshold = 0.65    # confidence to flip regime

    def detect_regime(self, market_data: Dict) -> str:
        """Detect current market regime based on price action, volatility, volume."""
        # Simplified logic - in production use VIX, moving average cross, ATR, etc.
        volatility = market_data.get("volatility", 0.18)
        trend_strength = market_data.get("trend_strength", 0.7)
        
        if volatility > 0.25:
            return "volatile"
        elif trend_strength > 0.75:
            return "bull" if market_data.get("price_momentum", 0) > 0 else "bear"
        else:
            return "range"

    def should_gate_pick(self, pick: Dict) -> bool:
        """Gate picks that don't match current regime."""
        regime = self.detect_regime(pick.get("market_data", {}))
        direction = pick.get("direction", "LONG").lower()
        
        if regime == "bear" and direction == "long":
            return True  # Gate bullish picks in bear regime
        if regime == "bull" and direction == "short":
            return True
        return False

    def generate_regime_adjusted_picks(self, raw_picks: List[Dict]) -> List[Dict]:
        """Filter and adjust picks based on regime."""
        adjusted = []
        for pick in raw_picks:
            if not self.should_gate_pick(pick):
                pick["strategy"] = pick.get("strategy", "regime_flip_detector")
                pick["regime"] = self.current_regime
                adjusted.append(pick)
        return adjusted

# For standalone testing / integration with daily suite
if __name__ == "__main__":
    detector = RegimeFlipDetector()
    sample_pick = {"ticker": "BTC", "direction": "LONG", "market_data": {"volatility": 0.22, "trend_strength": 0.8}}
    print("Regime:", detector.detect_regime(sample_pick["market_data"]))
    print("Gated?", detector.should_gate_pick(sample_pick))
    print("Regime flip detector ready for audit integration.")
