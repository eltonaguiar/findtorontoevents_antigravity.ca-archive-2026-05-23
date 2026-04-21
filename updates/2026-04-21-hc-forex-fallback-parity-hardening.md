# HC Gate Deep Review: FOREX Fallback Parity Hardening

## Context and deep review findings

During review of the HC gate update set, the live thresholds were already aligned in config and JS:
- FOREX forward WR floor: 55
- FOREX score floor: 40
- FOREX relaxed WR floor for small sample: 50

However, Python mirror fallback constants in tools/dashboard_hc_rules.py still used stale defaults (60/60) when FOREX keys were missing from config payloads. That creates a hidden parity risk:
- JS path would keep FOREX passable at configured defaults.
- Python path could silently tighten to 60/60 in missing-key scenarios.

This is a dead-code-adjacent drift vector because it can unexpectedly suppress FOREX HC picks during partial config loads, testing stubs, or malformed config rollouts.

## What changed

### 1) tools/dashboard_hc_rules.py
- Changed FOREX fallback for forward WR floor from 60 -> 55.
- Changed FOREX fallback for score floor from 60 -> 40.

Why:
- Align Python fallback behavior with embedded defaults, config contract, and JS implementation.
- Prevent silent tightening if a config key is absent.

### 2) tests/test_dashboard_hc_rules.py
- Added test_forex_fallback_defaults_match_embedded_contract.

What it verifies:
- If forwardWRMinPctForex and scoreFloorForex are missing in params, Python still enforces fallback of 55 and 40.
- Detects future regression where fallback constants drift from contract.

## File-by-file change log

- tools/dashboard_hc_rules.py
  - Updated two fallback literals:
    - forwardWRMinPctForex default: 60 -> 55
    - scoreFloorForex default: 60 -> 40

- tests/test_dashboard_hc_rules.py
  - Added one regression test:
    - test_forex_fallback_defaults_match_embedded_contract

## Projected benefits

- Parity reliability:
  - Reduces Python-vs-JS gate divergence risk in fallback/missing-key scenarios.

- Operational safety:
  - Avoids accidental FOREX shutdown from implicit 60/60 strictness when config payload is incomplete.

- Test coverage:
  - Adds explicit guardrail against future fallback drift.

- Diff quality:
  - Focused to one behavior fix and one regression test; no broad behavior expansion.

## Verification plan

Run:
- python -m py_compile tools/dashboard_hc_rules.py
- pytest tests/test_dashboard_hc_rules.py -q

Optional parity check:
- python tools/validate_dashboard_parity.py
