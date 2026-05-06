#!/usr/bin/env python3
"""
Manual Strategy Runner - Main orchestration script

Runs scheduled pattern detection and stores signals.
Called by cron or GitHub Actions.
"""

import os
import sys
import json
import argparse
from datetime import datetime
from pathlib import Path

# Add manual-strategies to path
sys.path.insert(0, '/mnt/c/findtorontoevents_antigravity.ca/manual-strategies')

from patterns.ai_consensus_breakout import AIConsensusBreakout
from patterns.social_velocity_spike import SocialVelocitySpike
from patterns.news_social_x_momentum import NewsSocialXMomentum

AVAILABLE_PATTERNS = {
    'ai-consensus-breakout': AIConsensusBreakout,
    'social-velocity-spike': SocialVelocitySpike,
    'news-social-x-momentum': NewsSocialXMomentum,
}

# Asset class tickers by pattern
PATTERN_UNIVERSES = {
    'ai-consensus-breakout': {
        'crypto': ['BTC', 'ETH', 'SOL', 'AVAX', 'LINK', 'AAVE', 'UNI', 'LDO'],
        'stocks': ['AAPL', 'TSLA', 'NVDA', 'META', 'AMZN', 'GOOGL', 'MSFT', 'NFLX'],
        'forex': ['EURUSD', 'GBPUSD', 'USDJPY', 'AUDUSD', 'USDCAD', 'USDCHF'],
    },
    'social-velocity-spike': {
        'crypto': ['BTC', 'ETH', 'SOL', 'DOGE', 'SHIB', 'FET', 'PEPE', 'LINK'],
        'meme': ['DOGE', 'SHIB', 'PEPE', 'FLOKI', 'BONK', 'WIF'],
    },
}


def run_pattern(pattern_name: str, asset_class: str = None, limit: int = None):
    """Run a specific pattern on specified assets."""
    print(f"\n{'='*70}")
    print(f"PATTERN: {pattern_name}")
    print(f"ASSET CLASS: {asset_class or 'all'}")
    print(f"{'='*70}\n")
    
    if pattern_name not in AVAILABLE_PATTERNS:
        print(f"ERROR: Unknown pattern '{pattern_name}'")
        print(f"Available: {list(AVAILABLE_PATTERNS.keys())}")
        return None
    
    PatternClass = AVAILABLE_PATTERNS[pattern_name]
    pattern = PatternClass()
    
    # Get tickers
    universes = PATTERN_UNIVERSES.get(pattern_name, {})
    
    results = []
    if asset_class:
        tickers = universes.get(asset_class, [])[:limit] if limit else universes.get(asset_class, [])
        if tickers:
            signals = pattern.run(tickers, asset_class=asset_class)
            results.extend(signals)
    else:
        for ac, tickers in universes.items():
            tickers = tickers[:limit] if limit else tickers
            if tickers:
                signals = pattern.run(tickers, asset_class=ac)
                results.extend(signals)
    
    return results


def run_all_daily():
    """Run daily pattern suite."""
    print(f"\n{'='*70}")
    print(f"DAILY MANUAL PATTERN SUITE")
    print(f"Started: {datetime.now()}")
    print(f"{'='*70}\n")
    
    all_signals = []
    
    # Pattern 1: AI Consensus (high confidence only)
    signals = run_pattern('ai-consensus-breakout', limit=3)
    if signals:
        all_signals.extend(signals)
    
    # Future patterns...
    # signals = run_pattern('social-velocity-spike', limit=5)
    # signals = run_pattern('trending-divergence', limit=5)
    
    # Summary
    print(f"\n{'='*70}")
    print(f"DAILY RUN COMPLETE")
    print(f"Total Signals Generated: {len(all_signals)}")
    print(f"{'='*70}\n")
    
    # Save summary
    summary = {
        'run_timestamp': datetime.now().isoformat(),
        'signals_generated': len(all_signals),
        'by_pattern': {}
    }
    
    for s in all_signals:
        pattern = s.pattern if hasattr(s, 'pattern') else 'ai-consensus-breakout'
        summary['by_pattern'][pattern] = summary['by_pattern'].get(pattern, 0) + 1
    
    # Output to file for GitHub Actions artifacts
    summary_path = '/mnt/c/findtorontoevents_antigravity.ca/manual-strategies/run_summary.json'
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)
    
    return all_signals


def generate_report():
    """Generate human-readable report of recent signals."""
    import mysql.connector
    
    try:
        conn = mysql.connector.connect(
            host='mysql.50webs.com',
            user=os.getenv('DB_USER', 'ejaguiar1_stocks'),
            password=os.getenv('DB_PASS', ''),
            database='ejaguiar1_stocks',
        )
        cursor = conn.cursor(dictionary=True)
        
        # Recent active signals
        cursor.execute("""
            SELECT * FROM manual_signals
            WHERE status = 'active'
            ORDER BY created_at DESC
            LIMIT 20
        """)
        active = cursor.fetchall()
        
        # Recent resolved
        cursor.execute("""
            SELECT * FROM manual_signals
            WHERE status = 'resolved'
            ORDER BY resolved_at DESC
            LIMIT 20
        """)
        resolved = cursor.fetchall()
        
        # Pattern performance
        cursor.execute("""
            SELECT pattern_name, 
                   COUNT(*) as total,
                   SUM(CASE WHEN outcome = 'win' THEN 1 ELSE 0 END) as wins,
                   AVG(CASE WHEN outcome = 'win' THEN pnl_percent ELSE NULL END) as avg_win,
                   AVG(CASE WHEN outcome = 'loss' THEN pnl_percent ELSE NULL END) as avg_loss
            FROM manual_signals
            WHERE status = 'resolved'
            GROUP BY pattern_name
        """)
        performance = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        # Generate report
        report = f"""# Manual Strategy Report

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}

## Active Signals

| Signal ID | Pattern | Ticker | Direction | Entry | Target | Stop | Confidence |
|-----------|---------|--------|-----------|-------|--------|------|------------|
"""
        for s in active:
            report += f"| {s['signal_id']} | {s['pattern_name']} | {s['ticker']} | {s['direction']} | {s['entry_price']} | {s['target_price']} | {s['stop_loss']} | {s['confidence_score']:.2f} |\n"
        
        report += f"""
## Recent Resolved ({len(resolved)} shown)

| Signal | Ticker | Outcome | P&L % | Days |
|--------|--------|---------|-------|------|
"""
        for s in resolved:
            report += f"| {s['signal_id']} | {s['ticker']} | {s['outcome']} | {s['pnl_percent']:.2f} | {s['holding_days']} |\n"
        
        report += f"""
## Pattern Performance

| Pattern | Total | Wins | Win Rate | Avg Win | Avg Loss |
|---------|-------|------|----------|---------|----------|
"""
        for p in performance:
            wr = (p['wins'] / p['total'] * 100) if p['total'] > 0 else 0
            report += f"| {p['pattern_name']} | {p['total']} | {p['wins']} | {wr:.1f}% | {p['avg_win']:.2f}% | {p['avg_loss']:.2f}% |\n"
        
        report += """
## AI Genius Rankings

(See database table ai_genius_tracker for model-specific accuracy)
        """
        
        report_path = '/mnt/c/findtorontoevents_antigravity.ca/manual-strategies/reports/latest.md'
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, 'w') as f:
            f.write(report)
        
        print(f"Report saved to: {report_path}")
        return report
        
    except Exception as e:
        print(f"Error generating report: {e}")
        return None


def main():
    parser = argparse.ArgumentParser(description='Manual Strategy Runner')
    parser.add_argument('action', choices=['run', 'report', 'resolve', 'daily'],
                       help='What to run')
    parser.add_argument('--pattern', '-p', help='Specific pattern to run')
    parser.add_argument('--asset-class', '-a', 
                       choices=['crypto', 'stocks', 'forex', 'futures', 'sports'],
                       help='Asset class filter')
    parser.add_argument('--limit', '-l', type=int, help='Limit tickers per asset')
    
    args = parser.parse_args()
    
    if args.action == 'run':
        if args.pattern:
            run_pattern(args.pattern, args.asset_class, args.limit)
        else:
            print("ERROR: --pattern required for 'run' action")
            sys.exit(1)
    
    elif args.action == 'daily':
        run_all_daily()
    
    elif args.action == 'report':
        generate_report()
    
    elif args.action == 'resolve':
        from resolution_engine import SignalResolutionEngine
        engine = SignalResolutionEngine()
        engine.run_resolution()


if __name__ == '__main__':
    main()
