# Security & Code Quality Review: FX Kill Switch

## Summary
- **Status:** **NEEDS_FIXES**
- **Critical Issues:** 0
- **Important Issues:** 3
- **Minor Issues:** 5

## Critical Issues
*No critical security vulnerabilities found.*

## Important Issues

### Issue 1: Bug in Test File - Typo in Function Name
**File:** `tests/test_fx_kill_switch.py` (Line 41)
**Issue:** `is_forek_strategy` is called instead of `is_forex_strategy`  
**Impact:** Test will fail with `NameError` when executed  
**Fix:** Change line 41 from:
```python
assert is_forek_strategy("fx_momentum_v2") is True
```
to:
```python
assert is_forex_strategy("fx_momentum_v2") is True
```

### Issue 2: Missing Test Coverage for Core Logic
**File:** `tests/test_fx_kill_switch.py`
**Issue:** Tests are incomplete - only basic detection and PF calculation are covered:
- No tests for `_compute_decay()` function
- No tests for `_load_strategy_performance()`
- No tests for `check_strategy_for_kill()` with dynamic thresholds (PF kill, decay kill, zero WR kill)  
- No tests for `get_killed_strategies()`
- No tests for `log_kill_to_audit()`
- No tests for `refresh_kill_list()`  
**Impact:** Critical business logic is untested  
**Recommendation:** Add comprehensive test coverage for all kill rules

### Issue 3: Potential Race Condition in Audit Logging
**File:** `alpha_engine/fx_kill_switch.py` (Lines 298-307)
**Issue:** Multiple processes/threads appending to same file simultaneously could cause log corruption  
**Current Code:**
```python
with open(path, 'a') as f:
    f.write(json.dumps(audit_entry) + '\n')
```
**Impact:** In concurrent environments, audit log entries could be interleaved or corrupted  
**Recommendation:** Use file locking for audit writes if running in multi-threaded environment:
```python
import fcntl
with open(path, 'a') as f:
    fcntl.flock(f.fileno(), fcntl.LOCK_EX)
    f.write(json.dumps(audit_entry) + '\n')
    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
```

## Minor Issues

### Issue 4: Incomplete Decay Calculation Logic
**File:** `alpha_engine/fx_kill_switch.py` (Lines 148-173)
**Issue:** The `_compute_decay()` function computes decay as "last 30 trades" vs all-time, but function docstring says "rolling-30d" (implying 30 day window, not 30 trades)  
**Current:** Returns trades-based decay, not time-based  
**Recommendation:** Either update docstring to match implementation, or implement actual 30-day rolling window using date filtering

### Issue 5: Float Comparison for Zero WR
**File:** `alpha_engine/fx_kill_switch.py` (Line 234)
**Issue:** Direct float comparison `wr == 0` could be problematic with floating-point inaccuracies  
**Current:**
```python
if n_closed >= _MIN_TRADES_FOR_ZERO_WR_KILL and wr == 0:
```
**Recommendation:** Use `abs(wr) < epsilon` or `wr <= 1e-10` for safer comparison

### Issue 6: No Upper Bound Check on File Loading
**File:** `alpha_engine/fx_kill_switch.py` (Lines 54-85)
**Issue:** `_load_strategy_performance()` loads entire JSON files without size limits  
**Risk:** Large JSON files could cause memory exhaustion  
**Recommendation:** Add file size validation before loading

### Issue 7: Test File Has Unused Imports
**File:** `tests/test_fx_kill_switch.py` (Lines 8-14)
**Unused:** `json`, `datetime`, `timezone`, `tempfile` are imported but not used  
**Recommendation:** Remove unused imports or use them in tests

### Issue 8: Missing Return Type in Docstring
**File:** `alpha_engine/fx_kill_switch.py` (Line 137)
**Issue:** `_compute_profit_factor()` has docstring but no `:returns:` annotation explaining edge cases (return `inf` or `1.0`)  
**Recommendation:** Add complete docstring:
```python
def _compute_profit_factor(trades: List[Dict]) -> float:
    """Compute profit factor (gross profits / gross losses).
    
    Returns:
        Profit factor as float. Returns inf if no losses and positive profit.
        Returns 1.0 if no losses and no profits.
    """
```

## Security Checklist Verification

| # | Check | Status | Notes |
|---|-------|--------|-------|
| 1 | SQL injection risks | ✅ PASS | No SQL used |
| 2 | Path validation | ✅ PASS | Uses pathlib.Path, no user-controlled paths |
| 3 | Safe JSON parsing | ✅ PASS | Uses try/except for graceful handling |
| 4 | Environment variable handling | ✅ PASS | Proper string comparison for boolean |
| 5 | No hardcoded secrets | ✅ PASS | No credentials found |
| 6 | Logging doesn't expose sensitive data | ✅ PASS | Only strategy names logged (public data) |
| 7 | Division by zero protection | ✅ PASS | Handled in `_compute_profit_factor()` |
| 8 | Proper exception handling | ✅ PASS | Good try/except patterns |
| 9 | Type hints are accurate | ✅ PASS | All functions properly typed |
| 10 | Docstrings are complete | ⚠️ PARTIAL | Minor gaps noted above |

## Positive Findings

1. **Good Security Hygiene:** No secrets, credentials, or sensitive data hardcoded
2. **Input Validation:** Uses `.get()` with defaults for dict access
3. **Defensive Programming:** Graceful fallbacks when files don't exist
4. **Type Safety:** Consistent use of type hints throughout
5. **Atomic Operations:** Uses frozenset for immutable toxic strategies list
6. **Audit Trail:** Proper logging to immutable audit logs (JSONL format)

## Recommendations

1. **Fix the typo in test file immediately** - it's a clear bug
2. **Add comprehensive test coverage** - business logic for killing strategies is critical
3. **Consider file locking** for audit logging if multi-threaded
4. **Clarify decay calculation** docs to match implementation (or vice versa)
5. **Use safer float comparisons** for win rate checks
6. **Consider rate limiting** on `refresh_kill_list()` to prevent excessive scans
7. **Add structured logging** with correlation IDs for tracing kills through the system

## Conclusion

The code is structurally sound with no critical security vulnerabilities. The main issues are:
- A typo in the test file that will cause tests to fail
- Missing test coverage for critical business logic
- Minor documentation and edge case improvements

Once the typo is fixed and test coverage is expanded, this code should be considered production-ready from a security perspective.
