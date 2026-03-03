#!/usr/bin/env python3
"""
Send top picks to Discord channels immediately.
Run this to manually trigger picks sending.

Hardened behavior:
- Uses symbol-level consensus (one pick per symbol)
- Preserves consensus metadata (agreeing systems, consensus score)
- Never force-sends to #master-picks; routing gates decide
"""

import sys
import json
sys.path.insert(0, '.')

from signal_aggregator.picks_router import PicksRouter


def load_consensus_signals():
    """Load signals from consensus output."""
    try:
        with open('signal_aggregator/data/consensus_output.json') as f:
            data = json.load(f)

        signals = []
        for symbol, consensus in data.get('signals', {}).items():
            raw_signals = consensus.get('signals', [])
            if not raw_signals:
                continue

            direction = str(consensus.get('direction', 'NEUTRAL')).upper()
            directional = [
                s for s in raw_signals
                if str(s.get('direction', '')).upper() == direction
            ]
            pool = directional or raw_signals
            best = max(pool, key=lambda x: x.get('confidence', 0))

            agreeing_systems = consensus.get('agreeing_systems', [])
            if not isinstance(agreeing_systems, list):
                agreeing_systems = []
            unique_systems = sorted(
                {str(s).strip() for s in agreeing_systems if s}
                or {str(s.get('system', 'unknown')).strip() for s in pool}
            )

            total_systems = consensus.get('total_systems', len(unique_systems))
            try:
                total_systems = max(1, int(total_systems))
            except Exception:
                total_systems = max(1, len(unique_systems))

            consensus_score = consensus.get('consensus_score')
            if consensus_score is None:
                conf = float(best.get('confidence', 0))
                consensus_score = (len(unique_systems) / total_systems) * conf

            signals.append({
                'symbol': best.get('symbol', symbol),
                'direction': direction,
                'confidence': best.get('confidence', 0.5),
                'system': best.get('system', 'consensus'),
                'entry_price': best.get('entry_price'),
                'tp_price': best.get('tp_price'),
                'sl_price': best.get('sl_price'),
                'timeframe': best.get('timeframe', '1h'),
                'quality_score': best.get('quality_score', 0),
                'consensus_score': consensus_score,
                'consensus_count': len(unique_systems),
                'total_systems': total_systems,
                'agreeing_systems': unique_systems,
                'systems': unique_systems,
            })

        # Sort by joint confidence (consensus quality first, then confidence)
        signals.sort(
            key=lambda x: (x.get('consensus_score', 0), x.get('confidence', 0)),
            reverse=True,
        )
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
        print(
            f"{i}. {sig['symbol']} {sig['direction']} "
            f"(conf: {sig['confidence']:.1%}, "
            f"consensus: {sig.get('consensus_count', 1)}/{sig.get('total_systems', 1)})"
            f" -> #{channel}"
        )

    print(f"\n=== SENDING TO DISCORD ===")
    max_master = 5
    max_fresh = 10
    sent = {"master_picks": 0, "freshpicks": 0, "sandbox": 0, "failed": 0}

    for sig in signals:
        channel = router.route_signal(sig)
        if channel == "sandbox":
            sent["sandbox"] += 1
            continue
        if channel == "master_picks" and sent["master_picks"] >= max_master:
            continue
        if channel == "freshpicks" and sent["freshpicks"] >= max_fresh:
            continue

        success = router.send_signal(sig, channel)
        if success:
            sent[channel] += 1
            print(f"  [OK] {sig['symbol']} to #{channel}")
        else:
            sent["failed"] += 1
            print(f"  [FAIL] {sig['symbol']} to #{channel}")

    print("\nSummary:")
    print(f"  master_picks sent: {sent['master_picks']}")
    print(f"  freshpicks sent:   {sent['freshpicks']}")
    print(f"  sandbox skipped:   {sent['sandbox']}")
    print(f"  failed sends:      {sent['failed']}")

    print("\nDone!")


if __name__ == '__main__':
    send_top_picks()
