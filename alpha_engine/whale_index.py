import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional

try:
    from whale_alert_scanner import get_whale_signal
    from etherscan_whale_tracker import get_whale_wallet_signal
    from arkham_smart_money import get_smart_money_signal
    from prediction_market_whales import generate_prediction_market_picks
except ImportError:
    # Fallback/mock if not in same directory or missing
    def get_whale_signal(symbol): return None
    def get_whale_wallet_signal(symbol): return None
    def get_smart_money_signal(symbol): return None
    def generate_prediction_market_picks(): return []

logger = logging.getLogger(__name__)

class WhaleIndex:
    """
    Aggregates whale intelligence from Whale Alert, Etherscan, Arkham, and Prediction Markets.
    Provides a unified Whale Concentration Index (0-100).
    """
    
    @staticmethod
    def get_symbol_index(symbol: str) -> Dict[str, Any]:
        """
        Compute composite whale index for a symbol.
        Returns details on direction, strength, and source signals.
        """
        sym = symbol.upper().replace("USDT", "").replace("-USD", "").replace("USD", "")
        
        wa_signal = get_whale_signal(symbol)
        ew_signal = get_whale_wallet_signal(symbol)
        as_signal = get_smart_money_signal(symbol)
        pm_picks = generate_prediction_market_picks()
        
        # Extract PM signals for this symbol
        pm_signal = None
        relevant_pm = [p for p in pm_picks if p.get("symbol", "").replace("USDT", "").startswith(sym)]
        if relevant_pm:
            # Take the highest confidence pick
            best_pm = max(relevant_pm, key=lambda x: x.get("confidence", 0))
            pm_signal = {
                "direction": "bullish" if best_pm.get("direction") in ("LONG", "BUY") else "bearish",
                "strength": best_pm.get("confidence", 0.5) * 100,
                "reason": best_pm.get("question", "Prediction market conviction")
            }
        
        signals = []
        if wa_signal: signals.append(wa_signal)
        if ew_signal: signals.append(ew_signal)
        if as_signal: signals.append(as_signal)
        if pm_signal: signals.append(pm_signal)
        
        if not signals:
            return {
                "index": 50,
                "direction": "neutral",
                "confidence": 0,
                "sources": 0,
                "reason": "No whale or prediction signals detected"
            }
            
        # Compute weighted average direction
        # Bullish = +1, Bearish = -1, Neutral = 0
        score = 0
        total_strength = 0
        
        sources = {
            "whale_alert": wa_signal,
            "etherscan": ew_signal,
            "arkham": as_signal,
            "prediction_market": pm_signal
        }
        
        for name, sig in sources.items():
            if not sig: continue
            
            direction = sig.get("direction", "neutral")
            strength = float(sig.get("strength", 50))
            
            # Institutional weightings
            weight = 1.0
            if name == "arkham": weight = 1.5 # Smart money entities
            if name == "prediction_market": weight = 1.3 # Prediction market aggregation
            if name == "etherscan": weight = 1.1 # Direct whale wallets
            
            if direction == "bullish":
                score += strength * weight
            elif direction == "bearish":
                score -= strength * weight
            
            total_strength += strength * weight
            
        normalized_score = 50 + (score / max(total_strength, 1)) * 50
        normalized_score = max(0, min(100, normalized_score))
        
        direction = "neutral"
        if normalized_score > 60: direction = "bullish"
        elif normalized_score < 40: direction = "bearish"
        
        reasons = [sig.get("reason", "") for sig in signals if sig.get("reason")]
        
        return {
            "index": round(normalized_score, 1),
            "direction": direction,
            "confidence": round(len(signals) / 4.0, 2),
            "sources": len(signals),
            "reason": "; ".join(reasons[:2]),
            "details": {k: v for k, v in sources.items() if v},
            "institutional_grade": "SAFE" if normalized_score >= 80 and len(signals) >= 2 else "SPECULATIVE"
        }

    @staticmethod
    def get_institutional_rationale(symbol: str) -> str:
        """Returns detailed institutional rationale for include in tooltips."""
        idx = WhaleIndex.get_symbol_index(symbol)
        if idx["sources"] == 0:
            return "Institutional Shadow: No significant whale or prediction market activity detected for this symbol. No active institutional floor."
        
        sources_str = ", ".join([f"{k.replace('_', ' ').title()} ({v['direction']})" for k, v in idx["details"].items()])
        grade = idx["institutional_grade"]
        return (f"Institutional Consensus: {grade}. "
                f"Whale Concentration Index is {idx['index']} ({idx['direction']}) "
                f"across {idx['sources']} verified sources: {sources_str}. "
                f"Primary thesis: {idx['reason']}")

def get_whale_concentration_index(symbol: str) -> Dict[str, Any]:
    """Institutional-grade alias for scanner integration."""
    return WhaleIndex.get_symbol_index(symbol)

def get_whale_rationale(symbol: str) -> str:
    """Detailed reasoning for tooltips."""
    return WhaleIndex.get_institutional_rationale(symbol)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_symbols = ["BTC", "ETH", "SOL", "TLT", "HYG"]
    
    print(f"\n{'='*70}")
    print(f"INSTITUTIONAL WHALE INTELLIGENCE HUB")
    print(f"{'='*70}")
    
    for sym in test_symbols:
        res = get_whale_concentration_index(sym)
        rat = get_whale_rationale(sym)
        direction_color = "\033[92m" if res["direction"] == "bullish" else ("\033[91m" if res["direction"] == "bearish" else "\033[90m")
        reset = "\033[0m"
        
        print(f"\n[{res['index']}] {sym:5} | {direction_color}{res['direction'].upper():8}{reset} | Sources: {res['sources']} | Grade: {res['institutional_grade']}")
        print(f"  Rationale: {rat}")
        if res["details"]:
            print(f"  Details: {json.dumps(res['details'], indent=2).replace('\\n', ' ')}")
    
    print(f"\n{'='*70}")
