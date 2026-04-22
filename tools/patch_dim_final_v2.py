with open('alpha_engine/production_scanner.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the exact lines to insert after
insert_after = None
insert_idx = None
for i, line in enumerate(lines):
    if 'print(\"  [REGIME ORCH] Module not available\")' in line:
        # Make sure next line is blank and the one after is # 4k.
        if i + 2 < len(lines) and lines[i+1].strip() == '' and '# 4k.' in lines[i+2]:
            insert_after = i
            insert_idx = i + 1  # insert at blank line after the print
            break

if insert_idx is None:
    print('ERROR: Could not find insertion point')
    import sys; sys.exit(1)

new_block = '''
    # 4k3. Data Integrity Audit -- survivor bias + cross-exchange reconciliation
    # Runs once per scan to catch delisted/stale symbols before quality gates.
    # Mercury 2 Phase 1: P3 survivor bias + P5 cross-exchange reconciliation.
    if _HAS_DATA_INTEGRITY:
        try:
            print(\"  [DATA INTEGRITY] Running survivor bias + cross-exchange reconciliation...\")
            audit = run_data_integrity_audit()
            status = audit.get('overall_status', 'UNKNOWN')
            diverged = audit.get('cross_exchange_reconciliation', {}).get('diverged_count', 0)
            dead_count = sum(1 for v in audit.get('dead_symbols_check', {}).values()
                           if v.get('status') in ('DELISTED', 'STALE_PRICE'))
            if 'FAIL' in status or 'WARN' in status:
                print(f\"  [DATA INTEGRITY] {status} -- {dead_count} dead, {diverged} diverged\")
            else:
                print(f\"  [DATA INTEGRITY] {status}\")
        except Exception as _di_err:
            print(f\"  [DATA INTEGRITY] Audit skipped (non-fatal): {_di_err}\")
    else:
        print(\"  [DATA INTEGRITY] Module not available\")

'''

# Insert the new block
lines.insert(insert_idx, new_block)

with open('alpha_engine/production_scanner.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print(f'Inserted 4k3 step at line {insert_idx+1}')

# Verify syntax
import py_compile
py_compile.compile('alpha_engine/production_scanner.py', doraise=True)
print('production_scanner.py: SYNTAX OK')