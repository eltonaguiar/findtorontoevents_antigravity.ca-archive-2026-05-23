#!/usr/bin/env python3
"""
Swarm Entry Review Tool - For analyzing significant moves
Triggers multi-agent analysis for entry timing validation.

Usage:
    python scripts/swarm_entry_review.py --pick-id <ID> [--auto-trigger]
"""

import json
import os
import sys
import argparse
from datetime import datetime
from typing import Dict, Optional


class SwarmEntryReviewer:
    """Reviews pick entries with swarm analysis."""
    
    def __init__(self, closed_picks_path: str = 'alpha_engine/data/closed_picks.json',
                 strategy_perf_path: str = 'alpha_engine/data/strategy_performance.json'):
        self.closed_picks = []
        self.strategy_performance = []
        self.closed_picks_path = closed_picks_path
        self.load_data()
    
    def load_data(self):
        """Load pick and strategy data."""
        try:
            with open(self.closed_picks_path) as f:
                self.closed_picks = json.load(f)
        except Exception as e:
            print(f"Error loading closed picks: {e}")
        
        try:
            with open('alpha_engine/data/strategy_performance.json') as f:
                self.strategy_performance = json.load(f)
        except:
            pass
    
    def find_pick(self, pick_id: str) -> Optional[Dict]:
        """Find a pick by ID."""
        for pick in self.closed_picks:
            if pick.get('id') == pick_id:
                return pick
        return None
    
    def find_by_symbol(self, symbol: str, limit: int = 5) -> list:
        """Find picks by symbol."""
        matches = [p for p in self.closed_picks if p.get('symbol') == symbol]
        return matches[:limit]
    
    def get_strategy_info(self, strategy_name: str) -> Dict:
        """Get strategy performance info."""
        for perf in self.strategy_performance:
            if perf.get('strategy') == strategy_name:
                return {
                    'win_rate': perf.get('win_rate', 0),
                    'profit_factor': perf.get('pf', 0),
                    'total_trades': perf.get('n', 0),
                    'risk_reward': perf.get('risk_reward', 0)
                }
        return {}
    
    def generate_swarm_prompt(self, pick: Dict) -> str:
        """Generate analysis prompt for swarm."""
        
        # Parse extra_json for more context
        extra_data = {}
        try:
            extra_json = pick.get('extra_json', '{}')
            extra_data = json.loads(extra_json)
        except:
            pass
        
        strategy_info = self.get_strategy_info(pick.get('strategy', ''))
        
        prompt = f"""================================================================================
SWARM ANALYSIS REQUEST: Entry Timing Review
================================================================================

PICK DETAILS:
  ID: {pick.get('id', 'N/A')}
  Symbol: {pick.get('symbol', 'N/A')}
  Strategy: {pick.get('strategy', 'N/A')}
  Asset Class: {pick.get('asset_class', pick.get('category', 'N/A'))}
  Direction: {pick.get('signal_type', 'N/A')}
  Status: {pick.get('status', 'N/A')}

PRICE ANALYSIS:
  Entry Price: {pick.get('entry_price', 0):.6f}
  Exit Price: {pick.get('exit_price', 0):.6f}
  Take Profit: {pick.get('take_profit', 0):.6f}
  Stop Loss: {pick.get('stop_loss', 0):.6f}
  Actual PnL: {pick.get('pnl_pct', 0):+.4f}%
  
TIMING:
  Entry Date: {pick.get('entry_date', 'N/A')}
  Exit Date: {pick.get('exit_date', 'N/A')}
  Exit Reason: {pick.get('exit_reason', 'N/A')}

STRATEGY CONTEXT:
  Historical Win Rate: {strategy_info.get('win_rate', 0):.1%}
  Historical Profit Factor: {strategy_info.get('profit_factor', 0):.2f}
  Historical Sample Size: {strategy_info.get('total_trades', 0)} trades
  Strategy Risk/Reward: {strategy_info.get('risk_reward', 'N/A')}

ADDITIONAL DATA:
"""
        
        # Add extra fields
        if extra_data:
            for key, val in extra_data.items():
                if key not in ['direction', 'timestamp', 'risk_reward', 'reason', 'source_system', 'closed_at']:
                    prompt += f"  {key}: {val}\n"
        
        prompt += f"""
================================================================================
ANALYSIS QUESTIONS FOR SWARM:
================================================================================

1. ENTRY TIMING ASSESSMENT:
   - Was the entry timing optimal given market conditions on {pick.get('entry_date', 'N/A')}?
   - What was the prevailing trend/momentum at entry?
   - Were there any macro events, earnings, or catalysts affecting {pick.get('symbol', 'N/A')}?

2. STRATEGY ALIGNMENT:
   - Does this result (PnL: {pick.get('pnl_pct', 0):+.2f}%) align with the strategy's 
     historical performance (WR: {strategy_info.get('win_rate', 0):.1%})?
   - If deviation exists, what explains it?

3. BASE SYSTEM INVESTIGATION:
   - Investigate the base strategy "{pick.get('strategy', 'N/A')}" data pipeline:
     * Signal source data quality
     * Calculation methodology
     * Execution timing vs signal timestamp
   - Are there known issues with this strategy/market/asset class combination?

4. RISK MANAGEMENT REVIEW:
   - Were TP/SL levels ({pick.get('take_profit', 0):.6f} / {pick.get('stop_loss', 0):.6f}) appropriate?
   - Was position sizing appropriate?
   - Did the trade hit TP, SL, or manual exit?

5. ACTIONABLE RECOMMENDATIONS:
   - Should this pattern be blocked, modified, or replicated?
   - What threshold adjustments are suggested?
   - Any data quality issues to flag?

Please provide evidence-based recommendations with specific citations.
================================================================================
"""
        return prompt
    
    def save_for_swarm(self, prompt: str, pick_id: str) -> str:
        """Save prompt to file for swarm processing."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_dir = 'swarm_requests'
        os.makedirs(output_dir, exist_ok=True)
        
        safe_id = pick_id.replace('::', '_').replace('/', '_')[:50]
        filename = f"{output_dir}/entry_review_{safe_id}_{timestamp}.txt"
        
        with open(filename, 'w') as f:
            f.write(prompt)
        
        return filename
    
    def review_pick(self, pick_id: str, auto_trigger: bool = False) -> str:
        """Review a specific pick."""
        pick = self.find_pick(pick_id)
        
        if not pick:
            return f"Pick not found: {pick_id}"
        
        prompt = self.generate_swarm_prompt(pick)
        
        print(f"\n{'='*80}")
        print(f"ENTRY REVIEW FOR: {pick.get('symbol')} ({pick.get('strategy')})")
        print(f"{'='*80}")
        print(prompt)
        
        filename = self.save_for_swarm(prompt, pick_id)
        print(f"\n✓ Swarm request saved to: {filename}")
        
        if auto_trigger:
            print("Note: Auto-trigger requires .env configuration for swarm agents")
        
        return filename
    
    def review_significant_movers(self, threshold_pct: float = 5.0) -> list:
        """Review all picks with significant moves."""
        movers = []
        
        for pick in self.closed_picks:
            entry = pick.get('entry_price', 0)
            exit_p = pick.get('exit_price')
            
            if entry and exit_p:
                move = abs((exit_p - entry) / entry * 100)
                if move >= threshold_pct:
                    movers.append((pick, move))
        
        movers.sort(key=lambda x: x[1], reverse=True)
        print(f"Found {len(movers)} picks with moves >={threshold_pct}%")
        
        saved_files = []
        for pick, move in movers[:10]:  # Top 10
            prompt = self.generate_swarm_prompt(pick)
            filename = self.save_for_swarm(prompt, pick.get('id', 'unknown'))
            saved_files.append({
                'symbol': pick.get('symbol'),
                'move_pct': move,
                'filename': filename
            })
        
        return saved_files


def main():
    parser = argparse.ArgumentParser(description='Swarm Entry Review Tool')
    parser.add_argument('--pick-id', type=str, help='Review specific pick by ID')
    parser.add_argument('--symbol', type=str, help='Review picks for symbol')
    parser.add_argument('--movers', action='store_true', help='Review all significant movers')
    parser.add_argument('--threshold', type=float, default=5.0, help='Move threshold %')
    parser.add_argument('--auto-trigger', action='store_true', help='Auto-trigger swarm (requires config)')
    
    args = parser.parse_args()
    
    reviewer = SwarmEntryReviewer()
    
    if args.pick_id:
        result = reviewer.review_pick(args.pick_id, args.auto_trigger)
        print(f"Review saved to: {result}")
    
    elif args.symbol:
        picks = reviewer.find_by_symbol(args.symbol)
        print(f"Found {len(picks)} picks for {args.symbol}")
        for pick in picks:
            print(f"\n--- {pick.get('id')} ---")
            result = reviewer.review_pick(pick.get('id'), args.auto_trigger)
    
    elif args.movers:
        files = reviewer.review_significant_movers(args.threshold)
        print(f"\n{'='*80}")
        print(f"SIGNIFICANT MOVERS QUEUED: {len(files)} picks")
        print(f"{'='*80}")
        for f in files:
            print(f"  {f['symbol']}: {f['move_pct']:.2f}% -> {f['filename']}")
        print(f"\nRun: python tools/SWARM/swarm_both.py --prompt-file <file>")
    
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
