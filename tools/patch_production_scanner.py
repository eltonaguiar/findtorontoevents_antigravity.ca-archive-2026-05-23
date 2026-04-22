import re

with open('alpha_engine/production_scanner.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add regime_orchestrator import after regime_router import block
old_import = '''try:
    from regime_router import apply_regime_routing as _apply_regime_routing
    _HAS_REGIME_ROUTER = True
except ImportError:
    _apply_regime_routing = None
    _HAS_REGIME_ROUTER = False'''

new_import = '''try:
    from regime_router import apply_regime_routing as _apply_regime_routing
    _HAS_REGIME_ROUTER = True
except ImportError:
    _apply_regime_routing = None
    _HAS_REGIME_ROUTER = False
try:
    from regime_orchestrator import RegimeOrchestrator
    _REGIME_ORCHESTRATOR = RegimeOrchestrator(cache_ttl=300)
except ImportError:
    _REGIME_ORCHESTRATOR = None'''

if 'from regime_orchestrator import' not in content:
    content = content.replace(old_import, new_import)
    print('Added regime_orchestrator import')
else:
    print('Import already present')

# 2. Add regime orchestrator call after REGIME_ROUTER block
old_router_block = '''    else:
        print(\"  [REGIME ROUTER] Module not available (import failed)\")

    # 4k. CRITICAL ML FIX'''

new_router_block = '''    else:
        print(\"  [REGIME ROUTER] Module not available (import failed)\")

    # 4k2. Regime Orchestrator -- unified 4-layer cascade (HMM+tech+composite+position-limits)
    if _REGIME_ORCHESTRATOR is not None:
        try:
            print(f\"  [REGIME ORCH] Cascading 4 regime layers on {len(active)} picks...\")
            if active:
                active = _REGIME_ORCHESTRATOR.apply_to_picks(active)
                state = _REGIME_ORCHESTRATOR.get_state()
                print(f\"  [REGIME ORCH] composite={state.composite_regime} \"
                      f\"HMM={state.hmm_regime}({state.hmm_confidence:.0%}) \"
                      f\"maxL={state.max_long} maxS={state.max_short}\")
        except Exception as _e:
            print(f\"  [REGIME ORCH] Failed (non-fatal): {_e}\")
    else:
        print(\"  [REGIME ORCH] Module not available\")

    # 4k. CRITICAL ML FIX'''

if 'REGIME ORCH] Cascading' not in content:
    content = content.replace(old_router_block, new_router_block)
    print('Added regime orchestrator call')
else:
    print('Orchestrator call already present')

with open('alpha_engine/production_scanner.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('File updated successfully')