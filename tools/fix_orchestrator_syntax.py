with open('alpha_engine/regime_orchestrator.py', 'r', encoding='utf-8') as f:
    content = f.read()

old = '''print(f'  HMM Probs:     BULL={state.hmm_probabilities.get(\\\"BULL\\\",0):.0%} '
          f'BEAR={state.hmm_probabilities.get(\\\"BEAR\\\",0):.0%} '
          f'CHOP={state.hmm_probabilities.get(\\\"CHOP\\\",0):.0%}')'''

new = '''bull_p = state.hmm_probabilities.get('BULL', 0)
bear_p = state.hmm_probabilities.get('BEAR', 0)
chop_p = state.hmm_probabilities.get('CHOP', 0)
print(f'  HMM Probs:     BULL={bull_p:.0%} BEAR={bear_p:.0%} CHOP={chop_p:.0%}')'''

if old in content:
    content = content.replace(old, new)
    print('Fixed escaped-quote syntax in main()')
else:
    print('Pattern not found -- already fixed or different')

with open('alpha_engine/regime_orchestrator.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')