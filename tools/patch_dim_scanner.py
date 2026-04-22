with open('alpha_engine/production_scanner.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add data_integrity_monitor import after RegimeOrchestrator block
old_import = '''try:
    from regime_orchestrator import RegimeOrchestrator
    _REGIME_ORCHESTRATOR = RegimeOrchestrator(cache_ttl=300)
except ImportError:
    _REGIME_ORCHESTRATOR = None'''

new_import = '''try:
    from regime_orchestrator import RegimeOrchestrator
    _REGIME_ORCHESTRATOR = RegimeOrchestrator(cache_ttl=300)
except ImportError:
    _REGIME_ORCHESTRATOR = None
try:
    from data_integrity_monitor import run_data_integrity_audit, reconcile_universe_prices
    _HAS_DATA_INTEGRITY = True
except ImportError:
    _HAS_DATA_INTEGRITY = False'''

if 'from data_integrity_monitor import' not in content:
    content = content.replace(old_import, new_import)
    print('Added data_integrity_monitor import')
else:
    print('Import already present')

# 2. Wire into production_scanner after regime orchestrator block (4k2)
old_orch_block_end = '''    else:
        print(\"  [REGIME ORCH] Orchestrator not available\")

    # 4l.'''

new_orch_block_end = '''    else:
        print(\"  [REGIME ORCH] Orchestrator not available\")

    # 4k3. Data Integrity Audit -- survivor bias + cross-exchange reconciliation
    # Runs once per scan to catch delisted/stale symbols before quality gates.
    # This is Phase 1 of the Mercury 2 framework (Data Integrity).
    if _HAS_DATA_INTEGRITY:
        try:
            print(f\"  [DATA INTEGRITY] Running survivor bias + cross-exchange reconciliation...\")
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

    # 4l.'''

if old_orch_block_end in content:
    content = content.replace(old_orch_block_end, new_orch_block_end)
    print('Added 4k3 data integrity audit step')
else:
    print('WARNING: could not find 4k2 block end marker')

with open('alpha_engine/production_scanner.py', 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')