# Source-Liveness Watchdog (B12)

**Date:** 2026-05-01  
**PR branch:** `feat/b12-source-liveness`  
**Risk:** LOW — warn-only offline tool, no production behavior change

## Problem solved

`reports/silent_failure_investigation_2026_04_29.md` Fix 4:

> The watchdog MUST measure at the source-file layer, NOT the dashboard layer.
> Counting source_system cardinality in dashboard_data.json is lossy (3,500-pick cap
> + stratified reservation). A stale-emitter failure is only reliably diagnosed
> by checking the source JSON file's mtime and row count directly.

## What ships

`tools/source_liveness_watchdog.py` — standalone tool that:
1. Iterates over all `JSON_PICK_SOURCES` registered in `dashboard_generator.py`
2. For each source: reads mtime, computes age in hours, counts pick rows
3. Flags STALE if age > 26h (expect at least one daily refresh)
4. Flags VOLUME DROP if row count drops >70% vs previous run
5. Flags MISSING if the source file doesn't exist
6. Persists state to `tools/data/source_liveness_state.json` for delta tracking
7. Optionally writes `reports/source_liveness_<date>.md` with full table

## Wire-Up Rule

**Opt-in sidecar.** No production caller yet.

**Wiring plan:** Add as a pre-step in `.github/workflows/audit-dashboard.yml` in
a follow-up PR so stale-source warnings surface before each dashboard rebuild:
```yaml
- name: Source-liveness check
  run: python tools/source_liveness_watchdog.py --emit-artifact
```
Target: follow-up PR after B12 merges, before B13 (HMM regime detection) starts.

## Usage

```bash
# Print summary to stdout (stateless dry-run)
python tools/source_liveness_watchdog.py

# Write full markdown report
python tools/source_liveness_watchdog.py --emit-artifact

# Non-zero exit on any warning (for CI gates)
python tools/source_liveness_watchdog.py --fail-on-warn
```

## Files

| File | Change |
|---|---|
| `tools/source_liveness_watchdog.py` | New tool (~260 lines) |
| `tests/test_source_liveness_watchdog.py` | 15 new tests (all pass) |
