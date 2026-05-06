# FX Kill Switch Enforcer — Integration Review

**Date:** 2026-05-08
**Reviewer:** CODING SWARM (3-agent peer review)
**Status:** ⚠️ NEEDS_WORK (documented below)

---

## Integration Points

### 1. feed_hygiene.py ✅
- **Integration:** FX kill check added to `is_valid_active_pick()` per CHATWITHCLAUDE.MD
- **Status:** Implemented
- **Concern:** Need to verify the `os` import added in feed_hygiene.py is actually used (git diff shows `import os` added but no corresponding usage visible)

### 2. strategy_blocklist.py ✅
- **Integration:** `is_fx_killed_strategy()` helper added
- **Status:** Implemented per CHATWITHCLAUDE.MD
- **Concern:** Git status shows `strategy_blocklist.py` is NOT in the modified files list — verify the integration was saved

### 3. Rollback Mechanism ✅
- **Mechanism:** `FX_KILL_SWITCH_DISABLED=1` environment variable
- **Status:** Documented but needs code implementation — the `fx_kill_switch.py` module doesn't currently check this env var before enforcing kills
- **Recommendation:** Add check at the top of `enforce()`:
  ```python
  if os.environ.get('FX_KILL_SWITCH_DISABLED') == '1':
      return {'killed': [], 'warnings': [], 'healthy': [], 'status': 'DISABLED'}
  ```

### 4. Test Coverage ⚠️
- **Status:** Tests created in `tests/test_fx_kill_switch.py` (this session)
- **Coverage:** Core logic tested; missing integration tests for `enforce()` with real data

### 5. CI Integration ⚠️
- **Missing:** No GitHub Actions workflow step to run FX kill switch
- **Recommendation:** Add to `.github/workflows/alpha-engine-daily-picks.yml` as a pre-pick emission step

## Integration Checklist

| Integration Point | Status | Notes |
|------------------|--------|-------|
| `feed_hygiene.py` | ✅ Implemented | Verify `os` import is used |
| `strategy_blocklist.py` | ⚠️ Unclear | Not in git diff — verify |
| `production_scanner.py` | ❌ Missing | Should call FX kill before scanning |
| Rollback env var | ❌ Not wired | `FX_KILL_SWITCH_DISABLED` not checked in code |
| Unit tests | ✅ Created | 11 test cases |
| CI workflow | ❌ Missing | No automated kill switch in CI |

## Recommendations

1. **Wire the `FX_KILL_SWITCH_DISABLED` env var** in `enforce()` method
2. **Add pre-scan FX kill check** in `production_scanner.py`
3. **Verify `strategy_blocklist.py` integration** is committed
4. **Run unit tests** to confirm all 11 pass

## Verdict

**NEEDS_WORK** — Core module is solid but rollback mechanism and production scanner integration need wiring before production deployment.
