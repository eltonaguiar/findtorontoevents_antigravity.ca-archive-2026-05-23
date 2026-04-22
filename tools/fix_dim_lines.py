with open('alpha_engine/data_integrity_monitor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Replace lines 623-630 (0-indexed: 622-629)
# Line 622: diverged = result['diverged_symbols']
# Line 623: clean = result['clean_symbols']
# Lines 624-629: the escaped-quote f-string block

new_lines = lines[:623]  # up to and including line 623 (0-indexed)
new_lines.append('            total = result[\"total_symbols\"]\n')
new_lines.append('            n_div = len(diverged)\n')
new_lines.append('            n_clean = len(clean)\n')
new_lines.append('            print(f\"Checked {total} symbols: {n_div} diverged, {n_clean} clean\")\n')
new_lines.append('            for sym, info in diverged.items():\n')
new_lines.append('                dp = info[\"divergence_pct\"]\n')
new_lines.append('                cp = info[\"canonical_price\"]\n')
new_lines.append('                print(f\"  WARNING {sym}: {dp:.3%} divergence (canonical={cp:.6f})\")\n')
new_lines.extend(lines[630:])  # rest of file from line 631

with open('alpha_engine/data_integrity_monitor.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print(f'Replaced lines 623-629. New total lines: {len(new_lines)}')

# Verify syntax
import py_compile
py_compile.compile('alpha_engine/data_integrity_monitor.py', doraise=True)
print('SYNTAX OK')