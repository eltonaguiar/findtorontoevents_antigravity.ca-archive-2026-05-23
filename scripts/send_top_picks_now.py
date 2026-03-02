#!/usr/bin/env python3
"""
Send top picks to Discord channels immediately.
Run this to manually trigger picks sending.
"""

import os
import sys
import json
import asyncio
sys.path.insert(0, '.')

from signal_aggregator.picks_router import PicksRouter


def load_consensus_signals():
    """Load signals from consensus output."""
    try:
        with open('signal_aggregator/data/consensus_output.json') as f:
            data = json.load(f)
        
        signals = []
        for symbol, consensus in data.get('signals', {}).items():
            # Get the best individual signal for this symbol
            for sig in consensus.get('signals', []):
                signals.append({
                    'symbol': sig.get('symbol', symbol),
                    'direction': sig.get('direction'),
                    'confidence': sig.get('confidence', 0.5),
                    'system': sig.get('system', 'unknown'),
                    'entry_price': sig.get('entry_price'),
                    'tp_price': sig.get('tp_price'),
                    'sl_price': sig.get('sl_price'),
                    'timeframe': sig.get('timeframe', '1h'),
                    'quality_score': sig.get('quality_score', 0)
                })
        
        # Sort by confidence
        signals.sort(key=lambda x: x['confidence'], reverse=True)
        return signals
    except Exception as e:
        print(f"Error loading consensus: {e}")
        return []


def send_top_picks():
    """Send top picks to Discord."""
    router = PicksRouter()
    
    signals = load_consensus_signals()
    if not signals:
        print("No signals found!")
        return
    
    print(f"Loaded {len(signals)} signals")
    
    # Show top 10
    print("\n=== TOP 10 SIGNALS ===")
    for i, sig in enumerate(signals[:10], 1):
        channel = router.route_signal(sig)
        print(f"{i}. {sig['symbol']} {sig['direction']} "
              f"(conf: {sig['confidence']:.1%}) -> #{channel}")
    
    # Send top 3 to master-picks (force override if needed)
    master_picks = [s for s in signals if s['confidence'] >= 0.80]
    fresh_picks = [s for s in signals if 0.60 <= s['confidence'] < 0.80]
    
    print(f"\n=== SENDING TO DISCORD ===")
    print(f"Master picks (>=80%): {len(master_picks)}")
    print(f"Fresh picks (60-79%): {len(fresh_picks)}")
    
    # Send master picks
    for sig in master_picks[:5]:  # Top 5
        success = router.send_signal(sig, 'master_picks')
        status = "OK" if success else "FAIL"
        print(f"  [{status}] {sig['symbol']} to #master-picks")
    
    # Send fresh picks
    for sig in fresh_picks[:10]:  # Top 10
        success = router.send_signal(sig, 'freshpicks')
        status = "OK" if success else "FAIL"
        print(f"  [{status}] {sig['symbol']} to #freshpicks")
    
    print("\nDone!")


if __name__ == '__main__':
    send_top_picks()
