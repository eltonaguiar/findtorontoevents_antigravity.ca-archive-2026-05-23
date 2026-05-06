#!/usr/bin/env python3
"""
/audit-daily: 3-Day Trading Audit Script
Reviews closed picks, open picks by asset class, identifies significant movers,
and triggers swarm analysis for entry validation.

Usage:
    python tools/audit_daily.py [--days 3] [--swarm] [--db-dump PATH]

Author: Hermes Agent
Date: 2026-05-08
"""

import json
import os
import sys
import argparse
import subprocess
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import statistics

# Configuration
CLOSED_PICKS_PATH = os.environ.get('CLOSED_PICKS_PATH', 'alpha_engine/data/closed_picks.json')
ACTIVE_PICKS_PATH = os.environ.get('ACTIVE_PICKS_PATH', 'alpha_engine/data/active_picks.json')
STRATEGY_PERFORMANCE_PATH = os.environ.get('STRATEGY_PERFORMANCE_PATH', 'alpha_engine/data/strategy_performance.json')
DB_DUMP_PATH = os.environ.get('DB_DUMP_PATH', 'C:\\Users\\zerou\\Downloads\\10_123_0_33 (4).sql')
BACKTESTS_DB_NAME = 'ejaguiar1_backtests'
STOCKS_DB_NAME = 'ejaguiar1_stocks'
ASSET_CLASSES = ['EQUITY', 'FOREX', 'CRYPTO', 'COMMODITY', 'BOND', 'ETF', 'FUTURES', 'INDEX', 'OTHER']

# Significant move threshold (e.g., 5% or more)
SIGNIFICANT_MOVE_PCT = 5.0
SWARM_TRIGGER_THRESHOLD = 10.0  # Notify swarm if move exceeds this


@dataclass
class PickSummary:
    """Summary of pick performance by asset class."""
    asset_class: str
    total_picks: int = 0
    won: int = 0
    lost: int = 0
    win_rate: float = 0.0
    total_pnl_pct: float = 0.0
    avg_pnl_pct: float = 0.0
    max_gain_pct: float = 0.0
    max_loss_pct: float = 0.0
    strategies: set = None
    symbols: set = None
    
    def __post_init__(self):
        if self.strategies is None:
            self.strategies = set()
        if self.symbols is None:
            self.symbols = set()


@dataclass
class SignificantMover:
    """Pick that moved significantly from entry."""
    pick_id: str
    symbol: str
    strategy: str
    asset_class: str
    entry_price: float
    current_price: Optional[float]
    move_pct: float
    direction: str
    entry_date: str
    days_held: int
    status: str


class AuditDaily:
    """Main audit daily runner."""
    
    def __init__(self, days: int = 3, db_dump_path: str = None):
        self.days = days
        self.cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        self.db_dump_path = db_dump_path or DB_DUMP_PATH
        self.closed_picks: List[Dict] = []
        self.active_picks: List[Dict] = []
        self.strategy_performance: List[Dict] = []
        self.swarm_recommendations: List[str] = []
        
    def load_picks(self) -> bool:
        """Load closed and active picks from JSON files."""
        success = True
        
        # Load closed picks
        try:
            with open(CLOSED_PICKS_PATH, 'r') as f:
                self.closed_picks = json.load(f)
            print(f"✓ Loaded {len(self.closed_picks)} closed picks from {CLOSED_PICKS_PATH}")
        except Exception as e:
            print(f"✗ Error loading closed picks: {e}")
            success = False
            
        # Load active picks
        try:
            with open(ACTIVE_PICKS_PATH, 'r') as f:
                self.active_picks = json.load(f)
            print(f"✓ Loaded {len(self.active_picks)} active picks from {ACTIVE_PICKS_PATH}")
        except Exception as e:
            print(f"✗ Error loading active picks: {e}")
            success = False
            
        # Load strategy performance
        try:
            with open(STRATEGY_PERFORMANCE_PATH, 'r') as f:
                self.strategy_performance = json.load(f)
            print(f"✓ Loaded {len(self.strategy_performance)} strategy performance records")
        except Exception as e:
            print(f"⚠ Warning: Could not load strategy performance: {e}")
            self.strategy_performance = []
            
        return success
    
    def filter_recent_picks(self, picks: List[Dict]) -> List[Dict]:
        """Filter picks to only include those from the last N days."""
        recent = []
        for pick in picks:
            date_str = pick.get('entry_date') or pick.get('created_at', '')
            if not date_str:
                continue
            try:
                # Handle various date formats
                if 'T' in date_str:
                    pick_date = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                else:
                    pick_date = datetime.strptime(date_str, '%Y-%m-%d')
                    pick_date = pick_date.replace(tzinfo=timezone.utc)
                if pick_date >= self.cutoff_date:
                    recent.append(pick)
            except Exception as e:
                # Skip unparseable dates
                continue
        return recent
    
    def get_asset_class(self, pick: Dict) -> str:
        """Extract asset class from pick, normalizing various formats."""
        # Try multiple fields
        for field in ['asset_class', 'category', 'type', 'assetClass']:
            ac = pick.get(field)
            if ac:
                ac_upper = str(ac).upper()
                # Normalize variations
                if 'CRYPTO' in ac_upper or ac_upper in ['BTC', 'ETH', 'COIN']:
                    return 'CRYPTO'
                if 'FOREX' in ac_upper or ac_upper in ['FX', 'CURRENCY']:
                    return 'FOREX'
                if 'EQUITY' in ac_upper or ac_upper in ['STOCK', 'EQUITIES']:
                    return 'EQUITY'
                if 'COMMODITY' in ac_upper:
                    return 'COMMODITY'
                if ac_upper in ASSET_CLASSES:
                    return ac_upper
        
        # Infer from symbol
        symbol = pick.get('symbol', '')
        if '=X' in symbol or len(symbol) == 6 and symbol.isalpha():
            return 'FOREX'
        if '-USD' in symbol or 'BTC' in symbol or 'ETH' in symbol:
            return 'CRYPTO'
            
        return 'OTHER'
    
    def calculate_significant_movers(self, picks: List[Dict]) -> List[SignificantMover]:
        """Identify picks with significant price movement."""
        movers = []
        
        for pick in picks:
            entry_price = pick.get('entry_price', 0)
            exit_price = pick.get('exit_price')
            
            if not entry_price or not exit_price:
                continue
                
            move_pct = ((exit_price - entry_price) / entry_price) * 100
            
            # For short positions, invert
            signal = pick.get('signal_type', '').upper()
            if 'SELL' in signal or 'SHORT' in signal:
                move_pct = -move_pct
                
            if abs(move_pct) >= SIGNIFICANT_MOVE_PCT:
                entry_date = pick.get('entry_date', 'Unknown')
                try:
                    entry_dt = datetime.fromisoformat(entry_date) if 'T' in entry_date else datetime.strptime(entry_date, '%Y-%m-%d')
                    days_held = (datetime.now() - entry_dt).days
                except:
                    days_held = 0
                
                movers.append(SignificantMover(
                    pick_id=pick.get('id', 'unknown'),
                    symbol=pick.get('symbol', 'Unknown'),
                    strategy=pick.get('strategy', 'Unknown'),
                    asset_class=self.get_asset_class(pick),
                    entry_price=entry_price,
                    current_price=exit_price,
                    move_pct=move_pct,
                    direction='LONG' if move_pct > 0 else 'SHORT',
                    entry_date=entry_date,
                    days_held=days_held,
                    status=pick.get('status', 'UNKNOWN')
                ))
        
        return sorted(movers, key=lambda x: abs(x.move_pct), reverse=True)
    
    def analyze_by_asset_class(self, picks: List[Dict]) -> Dict[str, PickSummary]:
        """Analyze performance grouped by asset class."""
        summaries = defaultdict(lambda: PickSummary(asset_class=''))
        
        for pick in picks:
            asset_class = self.get_asset_class(pick)
            summary = summaries[asset_class]
            summary.asset_class = asset_class
            summary.total_picks += 1
            
            # Win/Loss
            status = pick.get('status', '').upper()
            if status == 'WON':
                summary.won += 1
            elif status == 'LOST':
                summary.lost += 1
                
            # PnL
            pnl_pct = pick.get('pnl_pct', 0)
            summary.total_pnl_pct += pnl_pct
            summary.max_gain_pct = max(summary.max_gain_pct, pnl_pct)
            summary.max_loss_pct = min(summary.max_loss_pct, pnl_pct)
            
            # Metadata
            summary.strategies.add(pick.get('strategy', 'Unknown'))
            summary.symbols.add(pick.get('symbol', 'Unknown'))
        
        # Calculate derived metrics
        for summary in summaries.values():
            if summary.total_picks > 0:
                summary.win_rate = summary.won / summary.total_picks
                summary.avg_pnl_pct = summary.total_pnl_pct / summary.total_picks
                
        return dict(summaries)
    
    def get_strategy_details(self, strategy_name: str) -> Optional[Dict]:
        """Get strategy performance details from strategy_performance.json."""
        for perf in self.strategy_performance:
            if perf.get('strategy') == strategy_name:
                return perf
        return None
    
    def generate_entry_review_prompt(self, mover: SignificantMover) -> str:
        """Generate a prompt for swarm analysis of entry timing."""
        strategy_details = self.get_strategy_details(mover.strategy)
        
        prompt = f"""
=== SWARM ANALYSIS REQUEST ===
Pick: {mover.pick_id}
Symbol: {mover.symbol}
Asset Class: {mover.asset_class}
Strategy: {mover.strategy}
Entry Date/Time (EST): {mover.entry_date}

Price Movement Analysis:
- Entry Price: {mover.entry_price:.4f}
- Current/Exit Price: {mover.current_price:.4f}
- Move: {mover.move_pct:+.2f}%
- Days Held: {mover.days_held}
- Status: {mover.status}

Strategy Context:
"""
        if strategy_details:
            prompt += f"""
- Historical Win Rate: {strategy_details.get('win_rate', 0):.1%}
- Historical Profit Factor: {strategy_details.get('pf', 0):.2f}
- Total Trades (n): {strategy_details.get('n', 0)}
- Risk/Reward: {strategy_details.get('risk_reward', 'N/A')}
"""
        else:
            prompt += "- No historical data available in strategy_performance.json\n"
        
        prompt += f"""
=== QUESTIONS FOR SWARM ===

1. ENTRY TIMING ANALYSIS:
   - Was {mover.entry_date} EST a good entry point for {mover.symbol}?
   - What market context existed at that specific date/time?
   - Were there known events, earnings, or catalysts?

2. STRATEGY-SYSTEM ALIGNMENT:
   - Based on the base strategy "{mover.strategy}", was the signal valid?
   - If strategy has historical WR {strategy_details.get('win_rate', 'N/A') if strategy_details else 'N/A'}, 
     does this pick follow or contradict the pattern?

3. DATA PIPELINE INVESTIGATION:
   - Trace the dataflow: source → processing → signal generation → entry
   - Where could latency, gaps, or errors have affected this pick?

4. IMPROVEMENT RECOMMENDATION:
   - Should this type of entry be blocked, modified, or reinforced?
   - What thresholds should be adjusted?

Please provide specific, actionable recommendations with evidence.
"""
        return prompt
    
    def trigger_swarm_analysis(self, mover: SignificantMover, dry_run: bool = False) -> str:
        """Trigger agent swarm analysis for a significant mover."""
        prompt = self.generate_entry_review_prompt(mover)
        
        print(f"\n{'='*80}")
        print(f"SWARM ANALYSIS for {mover.symbol} ({mover.move_pct:+.2f}%)")
        print(f"{'='*80}")
        print(prompt)
        
        if not dry_run:
            # Save to file for manual swarm submission or automated processing
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"swarm_requests/audit_{mover.symbol}_{timestamp}.txt"
            os.makedirs('swarm_requests', exist_ok=True)
            with open(filename, 'w') as f:
                f.write(prompt)
            print(f"\n✓ Saved swarm request to: {filename}")
            
            # Attempt to trigger actual swarm if configured
            if os.environ.get('ENABLE_LIVE_SWARM', '').lower() == 'true':
                try:
                    cmd = ['python3', 'tools/SWARM/swarm_both.py', '--prompt', filename]
                    subprocess.run(cmd, check=True, timeout=300)
                    return f"Swarm triggered for {mover.symbol}"
                except Exception as e:
                    return f"Failed to trigger swarm: {e}"
            else:
                return f"Swarm request saved to {filename} (dry run)"
        else:
            return f"[DRY RUN] Would trigger swarm for {mover.symbol}"
    
    def print_report(self, recent_closed: List[Dict], recent_active: List[Dict], 
                     movers: List[SignificantMover], summaries: Dict[str, PickSummary]):
        """Print formatted audit report."""
        print("\n" + "="*80)
        print(f"/audit-daily REPORT - Last {self.days} Days")
        print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S EST')}")
        print("="*80)
        
        # Summary Stats
        print(f"\n📊 SUMMARY:")
        print(f"  Closed Picks (last {self.days}d): {len(recent_closed)}")
        print(f"  Active/Open Picks: {len(recent_active)}")
        print(f"  Significant Movers (>{SIGNIFICANT_MOVE_PCT}%): {len(movers)}")
        
        # Asset Class Breakdown
        print(f"\n📈 PERFORMANCE BY ASSET CLASS (Last {self.days} days):")
        print("-" * 80)
        print(f"{'Class':<12} {'Picks':>8} {'Won':>6} {'Lost':>6} {'WR':>8} {'Avg PnL':>10} {'Best':>8} {'Worst':>8}")
        print("-" * 80)
        
        # Sort by total PnL
        sorted_classes = sorted(summaries.items(), 
                               key=lambda x: x[1].total_pnl_pct, reverse=True)
        
        for asset_class, summary in sorted_classes:
            print(f"{asset_class:<12} {summary.total_picks:>8} {summary.won:>6} "
                  f"{summary.lost:>6} {summary.win_rate:>7.1%} {summary.avg_pnl_pct:>+9.2f}% "
                  f"{summary.max_gain_pct:>+7.2f}% {summary.max_loss_pct:>+7.2f}%")
            print(f"  Strategies: {', '.join(list(summary.strategies)[:5])}")
            
        # Open Picks Section
        print(f"\n🔓 OPEN/ACTIVE PICKS SUMMARY:")
        print("-" * 80)
        open_summaries = self.analyze_by_asset_class(recent_active)
        for asset_class, summary in sorted(open_summaries.items(), 
                                            key=lambda x: x[1].total_picks, reverse=True):
            print(f"  {asset_class}: {summary.total_picks} picks, "
                  f"{len(summary.strategies)} strategies, {len(summary.symbols)} unique symbols")
        
        # Significant Movers
        print(f"\n💥 SIGNIFICANT MOVERS (Last {self.days} days, |move| > {SIGNIFICANT_MOVE_PCT}%):")
        print("-" * 80)
        if movers:
            for i, mover in enumerate(movers[:10], 1):  # Top 10
                emoji = "🚀" if mover.move_pct > 0 else "📉"
                print(f"{i}. {emoji} {mover.symbol} ({mover.asset_class})")
                print(f"   Strategy: {mover.strategy}")
                print(f"   Move: {mover.move_pct:+.2f}% | Entry: {mover.entry_date} | Days: {mover.days_held}")
                print(f"   Status: {mover.status}")
                
                # Trigger flag
                if abs(mover.move_pct) > SWARM_TRIGGER_THRESHOLD:
                    print(f"   ⚠️  EXCEEDS {SWARM_TRIGGER_THRESHOLD}% threshold - Recommend swarm review")
                print()
        else:
            print("  No significant movers found in the review period.")
        
        # Swarm Recommendations
        print(f"\n🤖 SWARM ANALYSIS QUEUE:")
        print("-" * 80)
        high_impact_movers = [m for m in movers if abs(m.move_pct) > SWARM_TRIGGER_THRESHOLD]
        if high_impact_movers:
            print(f"  {len(high_impact_movers)} picks flagged for swarm review:")
            for mover in high_impact_movers[:5]:
                print(f"    - {mover.symbol}: {mover.move_pct:+.2f}% | {mover.strategy} | {mover.entry_date}")
        else:
            print("  No picks exceeded the swarm trigger threshold")
        
        print("\n" + "="*80)
    
    def inspect_database(self):
        """Inspect the stocks database once downloaded."""
        print(f"\n{'='*80}")
        print("DATABASE INSPECTION")
        print(f"{'='*80}")
        
        if not os.path.exists(self.db_dump_path):
            print(f"⚠ Database dump not found at: {self.db_dump_path}")
            print("  Waiting for download to complete...")
            return False
            
        file_size = os.path.getsize(self.db_dump_path)
        print(f"✓ Database dump found: {self.db_dump_path}")
        print(f"  Size: {file_size / (1024**3):.2f} GB ({file_size:,} bytes)")
        
        # Check for tables related to backtests
        print("\n  Checking for relevant tables...")
        try:
            # Try to extract table names from SQL dump
            with open(self.db_dump_path, 'r', encoding='utf-8', errors='ignore') as f:
                tables_found = []
                for i, line in enumerate(f):
                    if i > 10000:  # Only check first 10k lines
                        break
                    if 'CREATE TABLE' in line:
                        table_name = line.split('`')[1] if '`' in line else 'unknown'
                        if any(keyword in table_name.lower() for keyword in 
                               ['backtest', 'trade', 'pick', 'strategy', 'algorithm']):
                            tables_found.append(table_name)
                
                if tables_found:
                    print(f"  Found backtest-related tables:")
                    for t in tables_found[:10]:
                        print(f"    - {t}")
        except Exception as e:
            print(f"  Error inspecting database: {e}")
        
        return True
    
    def run(self, trigger_swarm: bool = False, dry_run: bool = True):
        """Execute full audit."""
        print("="*80)
        print("FINDTORONTOEVENTS AUDIT DAILY")
        print("3-Day Review + Asset Class Analysis + Swarm Integration")
        print("="*80)
        
        # Step 1: Load data
        if not self.load_picks():
            print("\n✗ Failed to load essential pick data - aborting")
            return False
        
        # Step 2: Filter to recent picks
        recent_closed = self.filter_recent_picks(self.closed_picks)
        recent_active = self.active_picks  # Active picks are current by definition
        
        print(f"\n📅 Filtering to last {self.days} days...")
        print(f"   Recent closed picks: {len(recent_closed)}")
        print(f"   Active picks: {len(recent_active)}")
        
        # Step 3: Analyze by asset class
        summaries = self.analyze_by_asset_class(recent_closed)
        
        # Step 4: Find significant movers
        movers = self.calculate_significant_movers(recent_closed)
        
        # Step 5: Print report
        self.print_report(recent_closed, recent_active, movers, summaries)
        
        # Step 6: Trigger swarm analysis for high-impact movers
        if trigger_swarm and movers:
            print(f"\n{'='*80}")
            print("TRIGGERING SWARM ANALYSIS")
            print(f"{'='*80}")
            for mover in movers[:5]:  # Top 5 movers
                result = self.trigger_swarm_analysis(mover, dry_run=dry_run)
                print(result)
        
        # Step 7: Database inspection
        self.inspect_database()
        
        # Step 8: Output summary file
        self.save_audit_summary(recent_closed, recent_active, movers, summaries)
        
        return True
    
    def save_audit_summary(self, recent_closed, recent_active, movers, summaries):
        """Save audit results to JSON for tracking."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output = {
            'generated_at': datetime.now().isoformat(),
            'review_period_days': self.days,
            'cutoff_date': self.cutoff_date.isoformat(),
            'summary': {
                'closed_picks_count': len(recent_closed),
                'active_picks_count': len(recent_active),
                'significant_movers_count': len(movers),
            },
            'by_asset_class': {
                ac: {
                    'total_picks': s.total_picks,
                    'won': s.won,
                    'lost': s.lost,
                    'win_rate': s.win_rate,
                    'total_pnl_pct': s.total_pnl_pct,
                    'avg_pnl_pct': s.avg_pnl_pct,
                    'max_gain_pct': s.max_gain_pct,
                    'max_loss_pct': s.max_loss_pct,
                    'strategies': list(s.strategies),
                    'symbols': list(s.symbols)[:20]  # Limit
                }
                for ac, s in summaries.items()
            },
            'significant_movers': [
                {
                    'pick_id': m.pick_id,
                    'symbol': m.symbol,
                    'strategy': m.strategy,
                    'asset_class': m.asset_class,
                    'move_pct': m.move_pct,
                    'entry_date': m.entry_date,
                    'status': m.status
                }
                for m in movers[:20]  # Top 20
            ],
            'open_picks_by_class': {}
        }
        
        # Add active picks summary
        active_summaries = self.analyze_by_asset_class(recent_active)
        for ac, s in active_summaries.items():
            output['open_picks_by_class'][ac] = {
                'count': s.total_picks,
                'strategies': list(s.strategies),
                'symbols': list(s.symbols)[:20]
            }
        
        # Save
        output_dir = 'audit_trail/daily_reports'
        os.makedirs(output_dir, exist_ok=True)
        output_path = f"{output_dir}/audit_daily_{timestamp}.json"
        
        with open(output_path, 'w') as f:
            json.dump(output, f, indent=2)
        
        print(f"\n✓ Audit summary saved to: {output_path}")


def main():
    parser = argparse.ArgumentParser(description='Daily Trading Audit - 3 Day Review')
    parser.add_argument('--days', type=int, default=3, help='Number of days to review (default: 3)')
    parser.add_argument('--swarm', action='store_true', help='Trigger swarm analysis for movers')
    parser.add_argument('--no-dry-run', action='store_true', help='Actually trigger swarm (vs dry run)')
    parser.add_argument('--db-dump', type=str, default=None, help='Path to SQL database dump')
    parser.add_argument('--output', type=str, default='audit_trail/daily_reports', help='Output directory')
    
    args = parser.parse_args()
    
    # Check files exist
    required_files = [CLOSED_PICKS_PATH]
    for f in required_files:
        if not os.path.exists(f):
            print(f"✗ Required file not found: {f}")
            print(f"  Set CLOSED_PICKS_PATH environment variable or ensure file exists")
            sys.exit(1)
    
    # Run audit
    audit = AuditDaily(days=args.days, db_dump_path=args.db_dump)
    success = audit.run(trigger_swarm=args.swarm, dry_run=not args.no_dry_run)
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
