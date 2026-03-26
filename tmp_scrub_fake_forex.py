import json
import glob

# Files to check
files = [
    'rapid_fire/data/closed_picks.json',
    'alpha_engine/data/closed_picks.json',
    'alpha_engine/data/active_picks.json',
    'quan_engine/data/closed_signals.json',
    'prediction_market_agents/data/whale_signals.json'
]

# We want to remove fake forex trades:
# Any pick with EURUSDT from rapid_fire with strat "volume_spike_breakout" or "macd_crossover"
# Any pick in signal_validation or kimi_signal_tracking for Forex

for f in files:
    try:
        with open(f, 'r') as fp:
            data = json.load(fp)
            
        was_list = isinstance(data, list)
        items = data if was_list else data.get('picks', data.get('signals', []))
        
        valid = []
        removed = 0
        for p in items:
            sym = str(p.get('symbol', '')).upper()
            strat = str(p.get('strategy', '')).upper()
            src = str(p.get('source_system', p.get('source', ''))).lower()
            asset = str(p.get('asset_class', '')).upper()
            
            # Rule 1: EURUSDT treated as forex in rapid_fire
            if sym == "EURUSDT" and 'RAPID_FIRE' in src:
                removed += 1
                continue
                
            # Rule 2: signal_validation or kimi_signal_tracking testing forex/stocks
            if src in ['signal_validation', 'kimi_signal_tracking']:
                if asset in ['FOREX', 'FX', 'EQUITY', 'STOCKS', 'COMMODITY']:
                    removed += 1
                    continue
                    
            # Rule 3: forex-scanner-live testing on non-pro pipeline
            if strat == 'FOREX-SCANNER-LIVE' and 'kimi' in src:
                removed += 1
                continue
            
            valid.append(p)
            
        if removed > 0:
            print(f"Removed {removed} testing/sandbox picks from {f}")
            if was_list:
                with open(f, 'w') as out:
                    json.dump(valid, out, indent=2)
            else:
                if 'picks' in data: data['picks'] = valid
                if 'signals' in data: data['signals'] = valid
                with open(f, 'w') as out:
                    json.dump(data, out, indent=2)
    except Exception as e:
        print(f"Skipping {f}: {e}")

