#!/usr/bin/env python3
"""
polymarket_swarm_integration.py - Wires Polymarket signals to swarm context
=============================================================================
This module provides Polymarket prediction market data as swarm context,
enabling trading agents to incorporate crowd-sourced probability signals.

Usage:
    from polymarket_swarm_integration import get_swarm_context
    context = get_swarm_context(symbol="BTC")
    # Returns dict with relevant Polymarket markets for that symbol

"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional

# Paths
DATA_DIR = Path(__file__).resolve().parent / "data"
POLYMARKET_SIGNALS_PATH = DATA_DIR / "polymarket_signals.json"
PMXT_PATH = DATA_DIR / "pmxt_signals.json"


def load_polymarket_signals() -> List[Dict]:
    """Load raw Polymarket signals from JSON."""
    if POLYMARKET_SIGNALS_PATH.exists():
        with open(POLYMARKET_SIGNALS_PATH) as f:
            return json.load(f)
    return []


def search_crypto_markets(query: str = None, min_volume: float = 10000) -> List[Dict]:
    """Search Polymarket for crypto-related markets.
    
    Args:
        query: Optional search term (e.g., "Bitcoin", "Fed rate")
        min_volume: Minimum volume threshold to filter low-liquidity markets
        
    Returns:
        List of matching market data dicts
    """
    signals = load_polymarket_signals()
    results = []
    
    crypto_keywords = ['bitcoin', 'btc', 'ethereum', 'eth', 'crypto', 'fed', 'rate', 'inflation']
    
    for signal in signals:
        question = signal.get('question', '').lower()
        volume = signal.get('volume', 0)
        
        if volume < min_volume:
            continue
            
        if query:
            if query.lower() in question:
                results.append(signal)
        else:
            if any(kw in question for kw in crypto_keywords):
                results.append(signal)
    
    return sorted(results, key=lambda x: x.get('volume', 0), reverse=True)


def get_swarm_context(symbol: str = None, asset_class: str = None) -> Dict:
    """Generate swarm context from Polymarket data.
    
    This function retrieves relevant Polymarket prediction markets
    to provide "crowd alpha" signals to agent swarms.
    
    Args:
        symbol: Trading symbol (e.g., "BTC", "ETH")
        asset_class: Asset class for broader context
        
    Returns:
        Context dict for swarm consumption:
        {
            "source": "polymarket",
            "relevant_markets": [...],
            "alpha_indicators": {...},
            "macro_tone": "bullish|bearish|neutral"
        }
    """
    context = {
        "source": "polymarket",
        "timestamp": None,
        "relevant_markets": [],
        "alpha_indicators": {},
        "macro_tone": "neutral"
    }
    
    # Search for relevant markets
    if symbol:
        search_term = symbol.replace("USDT", "").replace("-USD", "").replace("=X", "")
        markets = search_crypto_markets(query=search_term)
        if not markets:
            # Fall back to broad crypto search
            markets = search_crypto_markets()
    else:
        markets = search_crypto_markets()
    
    # Format markets for swarm
    formatted_markets = []
    bullish_count = 0
    bearish_count = 0
    
    for m in markets[:5]:  # Top 5 by volume
        prob = m.get('probability', 0.5)
        formatted = {
            "question": m.get('question', ''),
            "probability": prob,
            "volume": m.get('volume', 0),
            "directional_bias": "bullish" if prob > 0.6 else "bearish" if prob < 0.4 else "neutral",
            "signal_strength": abs(prob - 0.5) * 2  # 0-1 scale
        }
        formatted_markets.append(formatted)
        
        if prob > 0.6:
            bullish_count += 1
        elif prob < 0.4:
            bearish_count += 1
    
    context["relevant_markets"] = formatted_markets
    context["alpha_indicators"] = {
        "total_crypto_markets_tracked": len(markets),
        "high_confidence_signals": sum(1 for m in formatted_markets if m['signal_strength'] > 0.3),
        "avg_probability": sum(m['probability'] for m in formatted_markets) / len(formatted_markets) if formatted_markets else 0.5
    }
    
    # Determine macro tone
    if bullish_count > bearish_count + 1:
        context["macro_tone"] = "bullish"
    elif bearish_count > bullish_count + 1:
        context["macro_tone"] = "bearish"
    else:
        context["macro_tone"] = "neutral"
    
    return context


def format_for_swarm_prompt(context: Dict) -> str:
    """Format Polymarket context as a string for swarm prompt injection."""
    if not context.get('relevant_markets'):
        return ""
    
    lines = [
        "\n📊 POLYMARKET CROWD ALPHA SIGNALS:",
        f"Macro Tone: {context['macro_tone'].upper()}",
        ""
    ]
    
    for m in context['relevant_markets'][:3]:
        lines.append(f"  • {m['question']}")
        lines.append(f"    Probability: {m['probability']:.1%} | Direction: {m['directional_bias'].upper()}")
        lines.append(f"    Volume: ${m['volume']:,.0f} | Signal Strength: {m['signal_strength']:.2f}")
        lines.append("")
    
    return "\n".join(lines)


if __name__ == "__main__":
    # Test
    print("Testing Polymarket swarm integration...")
    print()
    
    # Try to load existing signals
    signals = load_polymarket_signals()
    print(f"Loaded {len(signals)} Polymarket signals")
    print()
    
    # Get context for BTC
    ctx = get_swarm_context(symbol="BTC")
    print(json.dumps(ctx, indent=2))
    print()
    print("Formatted for swarm:")
    print(format_for_swarm_prompt(ctx))
