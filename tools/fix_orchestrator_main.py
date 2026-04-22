with open('alpha_engine/regime_orchestrator.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix 1: Indent bull_p/bear_p/chop_p/print HMM Probs lines (lines 544-547 in 1-indexed)
old_block1 = '''    bull_p = state.hmm_probabilities.get('BULL', 0)
bear_p = state.hmm_probabilities.get('BEAR', 0)
chop_p = state.hmm_probabilities.get('CHOP', 0)
print(f'  HMM Probs:     BULL={bull_p:.0%} BEAR={bear_p:.0%} CHOP={chop_p:.0%}')
    print(f'  Technical:'''

new_block1 = '''        bull_p = state.hmm_probabilities.get('BULL', 0)
        bear_p = state.hmm_probabilities.get('BEAR', 0)
        chop_p = state.hmm_probabilities.get('CHOP', 0)
        print(f'  HMM Probs:     BULL={bull_p:.0%} BEAR={bear_p:.0%} CHOP={chop_p:.0%}')
        print(f'  Technical:'''

if old_block1 in content:
    content = content.replace(old_block1, new_block1)
    print('Fixed indentation of HMM Probs block')
else:
    print('Block 1 pattern not found')

# Fix 2: Fix escaped quotes in HMM adj print line
old_line = '''    print(f'  HMM adj:       {state.regime_score_adj:+.1f} pts ({state.hmm_score_adjustment.get(\\\"label\\\",\\\"?\\\")})')'''
new_line = '''    adj_label = state.hmm_score_adjustment.get('label', '?')
    print(f'  HMM adj:       {state.regime_score_adj:+.1f} pts ({adj_label})')'''

if old_line in content:
    content = content.replace(old_line, new_line)
    print('Fixed escaped-quote HMM adj line')
else:
    # Try single-quote variant
    old_line2 = '''    print(f'  HMM adj:       {state.regime_score_adj:+.1f} pts ({state.hmm_score_adjustment.get('label','?')})')'''
    new_line2 = '''    adj_label = state.hmm_score_adjustment.get('label', '?')
    print(f'  HMM adj:       {state.regime_score_adj:+.1f} pts ({adj_label})')'''
    if old_line2 in content:
        content = content.replace(old_line2, new_line2)
        print('Fixed escaped-quote HMM adj line (single-quote variant)')
    else:
        print('HMM adj line pattern not found -- checking manually')
        import re
        m = re.search(r'print.*regime_score_adj.*hmm_score_adjustment', content)
        if m:
            print(f'  Found at: {repr(m.group()[:80])}')

with open('alpha_engine/regime_orchestrator.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')