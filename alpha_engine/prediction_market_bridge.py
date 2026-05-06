"""
Prediction Market Bridge (IDEA-001)
Connects prediction market agents (Polymarket, Kalshi, whale trackers) to audit pipeline

Critical Finding: prediction_market_agents/ exists in worktrees but is DISCONNECTED
- whale_signals.json: Generated but not consumed
- consensus_signals.json: Generated but not consumed  
- kalshi_signals.json: Generated but not consumed

This bridge reads PM signals and converts to standardized pick format for resolver
"""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, '/mnt/c/findtorontoevents_antigravity.ca')

# Data paths (in worktrees, not main)
PM_DATA_DIR = Path('/mnt/c/findtorontoevents_antigravity.ca/.kilo/worktrees/stump-cycle/prediction_market_agents/data')
CT_DATA_DIR = Path('/mnt/c/findtorontoevents_antigravity.ca/.kilo/worktrees/stump-cycle/copy_trader_intel/data')

# Output to main repo
OUTPUT_DIR = Path('/mnt/c/findtorontoevents_antigravity.ca/alpha_engine/data')


class PredictionMarketBridge:
    """
    Bridges prediction market signals to the audit pipeline
    Cross-validates against copy trader positions for consensus alpha
    """
    
    # Signal sources from DAILY_IDEAS.MD
    PM_SOURCES = {
        'whale_signals': PM_DATA_DIR / 'whale_signals.json',
        'consensus_signals': PM_DATA_DIR / 'consensus_signals.json',
        'kalshi_signals': PM_DATA_DIR / 'kalshi_signals.json',
        'momentum_signals': PM_DATA_DIR / 'momentum_signals.json',
    }
    
    CT_SOURCES = {
        'active_picks': CT_DATA_DIR / 'active_picks.json',
        'highscore_active': CT_DATA_DIR / 'highscore_active_picks.json',
        'clone_active': CT_DATA_DIR / 'clone_active_picks.json',
        'consensus_active': CT_DATA_DIR / 'consensus_active_picks.json',
    }
    
    def __init__(self):
        self.pm_signals = []
        self.ct_signals = []
        self.cross_validated = []
        
    def load_pm_signals(self) -> List[Dict]:
        """Load all prediction market signals"""
        signals = []
        
        for source_name, source_path in self.PM_SOURCES.items():
            if not source_path.exists():
                print(f"[PM-Bridge] {source_name}: Not found at {source_path}")
                continue
                
            try:
                with open(source_path) as f:
                    data = json.load(f)
                    
                # Handle different formats
                if isinstance(data, list):
                    for sig in data:
                        sig['_pm_source'] = source_name
                        signals.append(sig)
                elif 'signals' in data:
                    for sig in data['signals']:
                        sig['_pm_source'] = source_name
                        signals.append(sig)
                elif 'consensus' in data:
                    # Consensus format with nested dict
                    for symbol, consensus in data.get('consensus', {}).items():
                        # Convert to signal format
                        sig = {
                            'symbol': symbol,
                            'direction': consensus.get('direction'),
                            'confidence': consensus.get('confidence', 0.5),
                            'score': consensus.get('score'),
                            'sources': consensus.get('source_list', []),
                            '_pm_source': source_name
                        }
                        signals.append(sig)
                        
                print(f"[PM-Bridge] {source_name}: Loaded {len(signals) - len([s for s in signals if s['_pm_source'] != source_name])} signals")
                
            except Exception as e:
                print(f"[PM-Bridge] Error loading {source_name}: {e}")
                
        self.pm_signals = signals
        return signals
        
    def load_ct_signals(self) -> List[Dict]:
        """Load copy trader signals for cross-validation"""
        signals = []
        
        for source_name, source_path in self.CT_SOURCES.items():
            if not source_path.exists():
                continue
                
            try:
                with open(source_path) as f:
                    data = json.load(f)
                    
                if isinstance(data, list):
                    for sig in data:
                        sig['_ct_source'] = source_name
                        sig['_is_copy_trader'] = True
                        signals.append(sig)
                        
            except Exception as e:
                print(f"[PM-Bridge] Error loading CT {source_name}: {e}")
                
        self.ct_signals = signals
        return signals
        
    def normalize_pm_signal(self, signal: Dict) -> Dict:
        """Normalize prediction market signal to standard pick format"""
        
        symbol = signal.get('symbol', '')
        if not symbol:
            return None
            
        # Ensure USDT suffix
        if 'USDT' not in symbol:
            symbol = f"{symbol}USDT"
            
        direction = signal.get('direction', '').upper()
        if direction not in ['LONG', 'SHORT']:
            direction = signal.get('signal_type', '')
            if 'SELL' in direction:
                direction = 'SHORT'
            elif 'BUY' in direction:
                direction = 'LONG'
                
        confidence = signal.get('confidence', 0.5)
        
        # Generate ID
        timestamp = signal.get('timestamp', datetime.now().isoformat())
        signal_id = f"pm_{signal['_pm_source']}_{symbol}_{timestamp[:10].replace('-', '')}"
        
        # Get price if available
        entry_price = signal.get('entry_price', 0)
        if not entry_price and 'whale_data' in signal:
            entry_price = signal.get('entry_price', 0)
            
        # Calculate TP/SL based on direction
        tp = signal.get('take_profit')
        sl = signal.get('stop_loss')
        
        if not tp and entry_price:
            tp = entry_price * 1.03 if direction == 'LONG' else entry_price * 0.97
        if not sl and entry_price:
            sl = entry_price * 0.99 if direction == 'LONG' else entry_price * 1.01
            
        normalized = {
            'id': signal_id,
            'symbol': symbol,
            'direction': direction,
            'confidence': confidence,
            'entry_price': entry_price,
            'take_profit': tp,
            'stop_loss': sl,
            'strategy': f"prediction_market_{signal['_pm_source']}",
            'source_system': 'prediction_market_agents',
            'source': signal['_pm_source'],
            'category': 'crypto',
            'status': 'OPEN',
            'entry_date': timestamp[:10] if isinstance(timestamp, str) else datetime.now().strftime('%Y-%m-%d'),
            'timestamp': timestamp if isinstance(timestamp, str) else datetime.now().isoformat(),
            'pm_data': {k: v for k, v in signal.items() if not k.startswith('_')},
            'consensus_score': signal.get('score') or signal.get('confidence'),
        }
        
        return normalized
        
    def cross_validate(self, pm_score_threshold: float = 0.30) -> List[Dict]:
        """
        Cross-validate PM signals with copy trader positions
        
        Hypothesis: PM consensus + CT position change + audit pick >35% WR in same
        direction = statistically significant edge
        """
        validation_results = []
        
        # Load both signal sets
        self.load_pm_signals()
        self.load_ct_signals()
        
        # Index CT signals by symbol
        ct_by_symbol = {}
        for ct in self.ct_signals:
            sym = ct.get('symbol', '')
            if sym not in ct_by_symbol:
                ct_by_symbol[sym] = []
            ct_by_symbol[sym].append(ct)
            
        # Cross-validate each PM signal
        for pm_sig in self.pm_signals:
            symbol = pm_sig.get('symbol', '')
            pm_direction = pm_sig.get('direction', '').upper()
            pm_score = pm_sig.get('score') or pm_sig.get('confidence') or 0
            
            # Skip low score
            if pm_score < pm_score_threshold:
                continue
                
            normalized = self.normalize_pm_signal(pm_sig)
            if not normalized:
                continue
                
            # Check for CT alignment
            ct_aligned = []
            if symbol in ct_by_symbol:
                for ct in ct_by_symbol[symbol]:
                    ct_dir = ct.get('direction', '').upper()
                    if ct_dir == pm_direction:
                        ct_aligned.append(ct)
                        
            # Consensus strength
            consensus_strength = len(ct_aligned)
            
            # Tag consensus level
            if consensus_strength >= 2:
                normalized['consensus_level'] = 'STRONG'
                normalized['consensus_score'] = pm_score * 1.5  # Boost
            elif consensus_strength == 1:
                normalized['consensus_level'] = 'MODERATE'
                normalized['consensus_score'] = pm_score * 1.2
            else:
                normalized['consensus_level'] = 'WEAK'
                
            normalized['ct_aligned_count'] = consensus_strength
            normalized['ct_sources'] = [c.get('trader') for c in ct_aligned]
            
            validation_results.append(normalized)
            
        self.cross_validated = validation_results
        return validation_results
        
    def export_to_resolver(self, filepath: Optional[Path] = None) -> Path:
        """Export cross-validated signals to resolver-ready format"""
        
        if not filepath:
            filepath = OUTPUT_DIR / 'prediction_market_bridge_picks.json'
            
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        with open(filepath, 'w') as f:
            json.dump(self.cross_validated, f, indent=2, default=str)
            
        print(f"[PM-Bridge] Exported {len(self.cross_validated)} cross-validated picks to {filepath}")
        return filepath
        
    def generate_bridge_report(self) -> str:
        """Generate markdown report on bridge status"""
        
        report = f"""# Prediction Market Bridge Report
Generated: {datetime.now().isoformat()}

## Summary
- **PM Signals Loaded:** {len(self.pm_signals)}
- **CT Signals Loaded:** {len(self.ct_signals)}
- **Cross-Validated:** {len(self.cross_validated)}

## Signal Sources

| Source | Status | Signals |
|--------|--------|---------|
"""
        # Source breakdown
        pm_by_source = {}
        for sig in self.pm_signals:
            src = sig.get('_pm_source', 'unknown')
            pm_by_source[src] = pm_by_source.get(src, 0) + 1
            
        for src, count in pm_by_source.items():
            report += f"| {src} | {'✓' if count > 0 else '✗'} | {count} |\n"
            
        report += f"""
## Cross-Validation Results

| Consensus Level | Count | Avg Score |
|----------------|-------|-----------|
| STRONG (2+ CT) | {len([x for x in self.cross_validated if x.get('consensus_level') == 'STRONG'])} | - |
| MODERATE (1 CT) | {len([x for x in self.cross_validated if x.get('consensus_level') == 'MODERATE'])} | - |
| WEAK (0 CT) | {len([x for x in self.cross_validated if x.get('consensus_level') == 'WEAK'])} | - |

## Top Cross-Validated Picks
"""
        # Top by score
        sorted_picks = sorted(self.cross_validated, 
                             key=lambda x: x.get('consensus_score', 0), 
                             reverse=True)[:10]
                             
        for pick in sorted_picks:
            report += f"""
### {pick['symbol']} {pick['direction']}
- **Confidence:** {pick['confidence']:.1%}
- **Consensus Level:** {pick.get('consensus_level', 'N/A')}
- **Score:** {pick.get('consensus_score', 0):.3f}
- **Source:** {pick['source']}
- **CT Aligned:** {pick.get('ct_aligned_count', 0)} traders
"""
            
        report += "\n## Integration Requirements\n\n"
        report += "To integrate into dashboard:\n\n"
        report += "1. Add to JSON_PICK_SOURCES in `audit_trail/dashboard_generator.py`\n"
        report += "2. Import this bridge in resolver pipeline\n"
        report += "3. Run forward resolution for 30 days\n"
        
        return report


def run_bridge_analysis():
    """Main entry point"""
    print("=" * 70)
    print("Prediction Market Bridge Analysis (IDEA-001)")
    print("=" * 70)
    
    bridge = PredictionMarketBridge()
    
    # Cross-validate
    validated = bridge.cross_validate(pm_score_threshold=0.15)
    
    print(f"\n📊 Results:")
    print(f"   PM Signals: {len(bridge.pm_signals)}")
    print(f"   CT Signals: {len(bridge.ct_signals)}")
    print(f"   Cross-Validated: {len(validated)}")
    
    # Breakdown
    strong = len([x for x in validated if x.get('consensus_level') == 'STRONG'])
    moderate = len([x for x in validated if x.get('consensus_level') == 'MODERATE'])
    weak = len([x for x in validated if x.get('consensus_level') == 'WEAK'])
    
    print(f"\n🔀 Consensus Levels:")
    print(f"   STRONG (2+ CT): {strong}")
    print(f"   MODERATE (1 CT): {moderate}")
    print(f"   WEAK (0 CT): {weak}")
    
    # Export
    bridge.export_to_resolver()
    
    # Generate report
    report = bridge.generate_bridge_report()
    report_path = OUTPUT_DIR.parent / 'updates' / f'prediction_market_bridge_{datetime.now().strftime("%Y-%m-%d")}.md'
    report_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(report_path, 'w') as f:
        f.write(report)
        
    print(f"\n📝 Report: {report_path}")
    
    return bridge


if __name__ == "__main__":
    bridge = run_bridge_analysis()
