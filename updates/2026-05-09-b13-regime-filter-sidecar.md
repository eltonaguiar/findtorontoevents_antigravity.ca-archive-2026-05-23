# B13 — Per-asset-class HMM Regime Filter Sidecar

**Date:** 2026-05-09  
**PR:** feat/b13-regime-filter-sidecar-2026-05-09  
**Bucket:** C (Cursor Phase 6 follow-up)  
**Risk:** HIGH → mitigated to zero production impact (default-OFF + LOG_ONLY shadow)

---

## What shipped

| File | Change |
|---|---|
| `alpha_engine/risk/regime_filter.py` | New sidecar (~120 LOC); reads `regime_report.json`; per-class allow matrix |
| `audit_trail/quality_gates.py` | Hook inserted at `passes_active_gate` (after crypto-short block); try/except ImportError |
| `tests/test_regime_filter_sidecar.py` | 12 unit tests + 2 regression tests for `quality_gates` integration |

## Design

The sidecar replaces zero logic at launch. It sits behind three env flags:

```
REGIME_FILTER_ENABLED=1          # master switch (default: 0 = off)
REGIME_FILTER_CRYPTO_ENABLED=1   # CRYPTO sub-gate (default: 0 = off)
REGIME_FILTER_LOG_ONLY=1         # shadow mode: log, don't block (default: 1)
```

**Phase 1 flip (recommended ~2026-05-16):**
1. Set `REGIME_FILTER_ENABLED=1` + `REGIME_FILTER_CRYPTO_ENABLED=1` (LOG_ONLY stays `1`)
2. Monitor for 7 days — `SHADOW` log lines show what *would* be blocked
3. If no false-positive concerns, set `REGIME_FILTER_LOG_ONLY=0` to enforce

### Allow matrix (CRYPTO only; all other classes permissive stubs)

| Regime | LONG | SHORT |
|--------|------|-------|
| BULL   | ✅   | ❌    |
| BEAR   | ❌   | ✅    |
| CHOPPY | ✅   | ✅    |
| RANGING| ✅   | ✅    |
| NEUTRAL| ✅   | ✅    |

Non-CRYPTO classes (FOREX, EQUITY, COMMODITY, FUTURES, ETF, BOND) default to allow-all. Per-class regime enrichment (requiring `regime_router.py` to emit per-class keys) is a separate follow-up item.

## Safety guarantees

- **Default-OFF:** zero production behavior change at merge.
- **Stale data guard:** if `regime_report.json` is older than 24h, defaults to permissive.
- **Missing data guard:** if the file is unreadable, defaults to permissive.
- **ImportError guard:** if the sidecar can't import, `passes_active_gate` continues silently.
- **Shadow mode default:** `REGIME_FILTER_LOG_ONLY=1` means the first flag flip is always shadow-only.

## Prerequisites satisfied

- B12 (source-liveness watchdog) ✅ merged #581 — 2026-05-01
- B5 (concept scorer) ✅ merged #843 — 2026-05-06 (§2.3 one-in-flight cleared)
- 7-day soak of B12 ✅ expired 2026-05-08 21:20 UTC
- Two AI reviews ✅ (self-review 2026-05-06 + explore-agent 2026-05-07)

## Wire-Up Rule compliance

`passes_active_gate` is called by `audit_trail/dashboard_generator.py` and
`audit_trail/integrate_quality_gates.py` (production pick-generation path).
The new call is **inside** `passes_active_gate` → satisfies criterion 1 (wired to production caller).

## Test results

Run: `python3 -m pytest tests/test_regime_filter_sidecar.py -v`

Expected: 14 tests pass (12 unit + 2 regression).
