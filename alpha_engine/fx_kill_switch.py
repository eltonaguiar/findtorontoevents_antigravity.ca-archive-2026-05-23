"""
FX Kill Switch Enforcer
Automatically kills FX strategies showing decay > 15 percentage points or Profit Factor < 0.9
Based on CANON-021 and audit trail findings
"""

import json
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import os

sys.path.insert(0, '/mnt/c/findtorontoevents_antigravity.ca')


class FXKillSwitch:
    """
    Monitors FX strategy performance and auto-kills when:
    1. Decay > 15 percentage points (from peak to current)
    2. Profit Factor < 0.9 (losing money after costs)
    3. 30-trade rolling WR < 40%
    """
    
    # Thresholds from CANON-021
    DECAY_THRESHOLD = 0.15  # 15pp
    PF_THRESHOLD = 0.9
    ROLLING_WR_THRESHOLD = 0.40  # 40%
    
    # FX asset classes to monitor
    FX_ASSET_CLASSES = ['FOREX', 'FX', 'CURRENCY']
    
    def __init__(self):
        self.killed_strategies = set()
        self.warnings_issued = []
        
    def calculate_decay(self, peak_wr: float, current_wr: float) -> float:
        """Calculate WR decay from peak"""
        return peak_wr - current_wr
    
    def check_strategy_health(self, strategy_name: str, 
                              picks: List[Dict]) -> Tuple[str, Dict]:
        """
        Check FX strategy health metrics
        
        Returns: (status, metrics)
        status: 'HEALTHY', 'WARNING', 'KILL'
        """
        if not picks:
            return 'HEALTHY', {'reason': 'no_data'}
            
        # Filter to FX picks only
        fx_picks = [p for p in picks if 
            p.get('asset_class', '').upper() in self.FX_ASSET_CLASSES or
            any(sym in p.get('symbol', '') for sym in ['EUR', 'GBP', 'JPY', 'USD', 'CHF', 'AUD', 'NZD', 'CAD'])
        ]
        
        if len(fx_picks) < 10:
            return 'HEALTHY', {'reason': 'insufficient_data', 'count': len(fx_picks)}
            
        # Calculate metrics
        total = len(fx_picks)
        wins = sum(1 for p in fx_picks if p.get('pnl_usd', 0) > 0)
        current_wr = wins / total
        
        # Calculate peak WR (highest point in last 30 trades)
        peak_wr = 0.0
        if len(fx_picks) >= 30:
            for i in range(len(fx_picks) - 29):
                window = fx_picks[i:i+30]
                window_wins = sum(1 for p in window if p.get('pnl_usd', 0) > 0)
                peak_wr = max(peak_wr, window_wins / 30)
        else:
            peak_wr = current_wr
            
        decay = peak_wr - current_wr
        
        # Calculate Profit Factor
        gross_wins = sum(p.get('pnl_usd', 0) for p in fx_picks if p.get('pnl_usd', 0) > 0)
        gross_losses = abs(sum(p.get('pnl_usd', 0) for p in fx_picks if p.get('pnl_usd', 0) < 0))
        pf = gross_wins / gross_losses if gross_losses > 0 else float('inf')
        
        # Calculate 30-trade rolling WR
        rolling_wr = None
        if len(fx_picks) >= 30:
            recent = fx_picks[-30:]
            recent_wins = sum(1 for p in recent if p.get('pnl_usd', 0) > 0)
            rolling_wr = recent_wins / 30
            
        metrics = {
            'strategy': strategy_name,
            'total_fx_picks': total,
            'current_wr': current_wr,
            'peak_wr': peak_wr,
            'decay': decay,
            'profit_factor': pf,
            'rolling_wr': rolling_wr,
        }
        
        # Determine status
        if decay > self.DECAY_THRESHOLD or pf < self.PF_THRESHOLD or (rolling_wr and rolling_wr < self.ROLLING_WR_THRESHOLD):
            return 'KILL', metrics
        elif decay > 0.10 or pf < 1.0:
            return 'WARNING', metrics
        else:
            return 'HEALTHY', metrics
    
    def enforce(self, strategy_configs: Dict = None) -> Dict:
        """
        Run enforcement check on all FX strategies
        
        Returns kill decisions
        """
        # Rollback: allow disabling the kill switch via env var
        if os.environ.get('FX_KILL_SWITCH_DISABLED') == '1':
            print("[FX-KILL] DISABLED via FX_KILL_SWITCH_DISABLED=1 — skipping enforcement")
            return {
                'killed': [],
                'warnings': [],
                'healthy': [],
                'timestamp': datetime.now().isoformat(),
                'status': 'DISABLED'
            }

        results = {
            'killed': [],
            'warnings': [],
            'healthy': [],
            'timestamp': datetime.now().isoformat(),
            'status': 'ENFORCED'
        }
        
        # Load strategy picks from audit trail
        try:
            from alpha_engine.data_access.pick_resolver import load_closed_picks
            
            all_picks = load_closed_picks()
            
            # Group by strategy
            by_strategy = {}
            for pick in all_picks:
                strat = pick.get('strategy', 'unknown')
                if strat not in by_strategy:
                    by_strategy[strat] = []
                by_strategy[strat].append(pick)
                
            # Check each FX strategy
            for strategy_name, picks in by_strategy.items():
                status, metrics = self.check_strategy_health(strategy_name, picks)
                
                if status == 'KILL':
                    self.killed_strategies.add(strategy_name)
                    results['killed'].append(metrics)
                    print(f"[FX-KILL] {strategy_name}: {metrics}")
                elif status == 'WARNING':
                    results['warnings'].append(metrics)
                else:
                    results['healthy'].append(metrics)
                    
        except Exception as e:
            print(f"[FX-KILL] Error: {e}")
            
        return results
    
    def generate_kill_report(self, results: Dict) -> str:
        """Generate markdown kill report"""
        report = f"""# FX Kill Switch Report - {results['timestamp']}

## Summary
- **Strategies Killed:** {len(results['killed'])}
- **Warnings Issued:** {len(results['warnings'])}
- **Healthy:** {len(results['healthy'])}

## Kill Thresholds
- WR Decay > 15 percentage points from peak
- Profit Factor < 0.9
- 30-trade Rolling WR < 40%

"""
        if results['killed']:
            report += "## Killed Strategies\n\n"
            for kill in results['killed']:
                report += f"### {kill['strategy']}\n"
                report += f"- Total FX Picks: {kill['total_fx_picks']}\n"
                report += f"- Current WR: {kill['current_wr']:.1%}\n"
                report += f"- Peak WR: {kill['peak_wr']:.1%}\n"
                report += f"- Decay: {kill['decay']:.1%}\n"
                report += f"- Profit Factor: {kill['profit_factor']:.2f}\n"
                rolling_str = f"{kill['rolling_wr']:.1%}" if kill['rolling_wr'] is not None else 'N/A'
                report += f"- Rolling WR: {rolling_str}\n\n"
                
        if results['warnings']:
            report += "## Warnings\n\n"
            for warn in results['warnings']:
                report += f"- **{warn['strategy']}**: WR {warn['current_wr']:.1%} (decay {warn['decay']:.1%})\n"
                
        return report
    
    def rebuild_fx_scoring(self) -> Dict:
        """
        Rebuild FX scoring system after kills
        Focus on forward edge instead of backward-looking metrics
        """
        rebuild_plan = {
            'phase': 'REBUILD_FX_SCORING',
            'actions': [
                'Remove killed strategies from active_picks',
                'Add forward-looking indicators (interest rate differentials, carry trades)',
                'Implement regime detection (trending vs ranging)',
                'Add correlation filter (don\'t trade correlated pairs simultaneously)',
                'Use Kelly sizing for remaining FX strategies',
            ],
            'new_metrics': [
                'Forward-looking carry trade yield',
                'Interest rate differential momentum',
                'Central bank divergence signals',
            ]
        }
        
        return rebuild_plan


class FXScoringRebuilder:
    """
    Rebuild FX scoring around forward edge
    """
    
    def generate_new_fx_signal(self, symbol: str, context: Dict) -> Optional[Dict]:
        """
        New FX signal logic using forward-looking data
        
        Signals:
        1. Carry trade yield (interest rate differential)
        2. Interest rate momentum (CB divergence)
        3. Real rate spread
        """
        
        signal = None
        
        # Example: Carry trade
        if context.get('base_rate', 0) > context.get('quote_rate', 0) + 1.0:
            # Base currency has higher interest rate
            signal = {
                'symbol': symbol,
                'direction': 'LONG',  # Long high-yield
                'confidence': min(0.75, context['rate_diff'] / 3),
                'source': 'carry_trade',
                'rationale': f"Carry: {context['base_rate']}% vs {context['quote_rate']}%",
                'expected_rollover': (context['base_rate'] - context['quote_rate']) / 365
            }
            
        return signal


def run_fx_kill_switch():
    """Main entry point"""
    print("=" * 60)
    print("FX Kill Switch Enforcer")
    print("=" * 60)
    
    enforcer = FXKillSwitch()
    results = enforcer.enforce()
    
    # Generate report
    report = enforcer.generate_kill_report(results)
    
    # Save report
    report_path = f"/mnt/c/findtorontoevents_antigravity.ca/updates/fx_kill_switch_{datetime.now().strftime('%Y-%m-%d')}.md"
    with open(report_path, 'w') as f:
        f.write(report)
        
    print(f"\nReport saved to: {report_path}")
    
    # Print summary
    print(f"\nKilled: {len(results['killed'])}")
    print(f"Warnings: {len(results['warnings'])}")
    print(f"Healthy: {len(results['healthy'])}")
    
    return results


if __name__ == "__main__":
    run_fx_kill_switch()
