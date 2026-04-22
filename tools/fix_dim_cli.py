with open('alpha_engine/data_integrity_monitor.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the CLI --symbols branch: replace escaped-quote f-string with variable extraction
old_block = '''        result = reconcile_universe_prices(syms)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            diverged = result['diverged_symbols']
            clean = result['clean_symbols']
            print(f'Checked {result[\\\"total_symbols\\\"]} symbols: '
                  f'{len(diverged)} diverged, {len(clean)} clean')
            for sym, info in diverged.items():
                print(f'  WARNING {sym}: {info[\\\"divergence_pct\\\"]:.3%} divergence '
                      f'(canonical={info[\\\"canonical_price\\\"]:.6f})')'''

new_block = '''        result = reconcile_universe_prices(syms)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            diverged = result['diverged_symbols']
            clean = result['clean_symbols']
            total = result['total_symbols']
            n_div = len(diverged)
            n_clean = len(clean)
            print(f'Checked {total} symbols: {n_div} diverged, {n_clean} clean')
            for sym, info in diverged.items():
                dp = info['divergence_pct']
                cp = info['canonical_price']
                print(f'  WARNING {sym}: {dp:.3%} divergence (canonical={cp:.6f})')'''

if old_block in content:
    content = content.replace(old_block, new_block)
    print('Fixed escaped-quote f-strings in CLI --symbols branch')
else:
    print('Pattern not found -- checking if already fixed')
    # Verify no more escaped quotes in f-strings
    import re
    lines = content.split('\n')
    for i, line in enumerate(lines):
        if '\\\"' in line and ('f\u0027' in line or 'f\u0022' in line):
            print(f'  Still has issue at line {i+1}: {line[:80]}')

with open('alpha_engine/data_integrity_monitor.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')