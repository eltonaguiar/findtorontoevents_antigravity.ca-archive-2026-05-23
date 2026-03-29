import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Paths
_THIS_DIR = Path(__file__).resolve().parent
_DATA_DIR = _THIS_DIR / "data"
sys.path.append(str(_THIS_DIR))

# Import the core reviver to use its functions
try:
    import ml_strategy_reviver as rev
except ImportError:
    # Handle if not in path
    import imp
    rev = imp.load_source('ml_strategy_reviver', str(_THIS_DIR / 'ml_strategy_reviver.py'))

def generate_dna_variants():
    print("--- [DNA] ML Reviver Variant Generator ---")
    proven = rev.PROVEN_STRATEGIES
    variants = {}
    
    # Define DNA mutation types
    # 1. Aggressive: Relaxed RSI (10-90), no EMA trend check
    # 2. Reversal: Trigger at RSI < 25 (oversold) even if trend is bearish
    # 3. Tighter: Same filters but 50% tighter TP/SL for high-volatility capture
    
    all_dna_picks = []
    
    for name, config in proven.items():
        symbol = config['symbol']
        timeframe = config['timeframe']
        
        # DNA 1: AGGRESSIVE (Relaxed RSI, ignores trend)
        print(f"  Generating AGGRESSIVE variant for {name}...")
        price = rev.fetch_price(symbol)
        if price:
            # We bypass _basic_entry_check and use a relaxed one
            klines = rev.fetch_klines(symbol, timeframe, limit=30)
            if len(klines) >= 14:
                closes = [k['close'] for k in klines]
                rsi = rev.compute_rsi(closes, 14)
                
                # DNA AGGRESSIVE Condition: RSI 15-85 (very broad)
                if 15 <= rsi <= 85:
                    p = rev._generate_standalone_pick(name + "_dna_agg", config)
                    if p:
                        p['strategy'] = name + "_dna_agg"
                        p['reasoning'].append("DNA Mutation: Aggressive (Relaxed RSI 15-85)")
                        all_dna_picks.append(p)
                        print(f"    [SUCCESS] Aggressive pick for {symbol}")

        # DNA 2: REVERSAL (Oversold capture)
        print(f"  Generating REVERSAL variant for {name}...")
        if price:
            if rsi < 30:
                p = rev._generate_standalone_pick(name + "_dna_rev", config)
                if p:
                    p['strategy'] = name + "_dna_rev"
                    p['direction'] = "BUY"
                    p['reasoning'].append(f"DNA Mutation: Reversal (Oversold RSI {rsi:.1f})")
                    all_dna_picks.append(p)
                    print(f"    [SUCCESS] Reversal pick for {symbol}")

    # Save to dedicated file
    output_path = _DATA_DIR / "dna_reviver_picks.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_dna_picks, f, indent=2, default=str)
    
    print(f"\n--- [DNA] Finished. Total DNA variations generated: {len(all_dna_picks)}")
    print(f"Saved to {output_path}")

if __name__ == "__main__":
    generate_dna_variants()
