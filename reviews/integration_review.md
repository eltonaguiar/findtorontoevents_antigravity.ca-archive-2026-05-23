# Integration Review: FX Kill Switch

## Summary
- **Status:** NEEDS_WORK
- **Integration Points:** 2 identified
- **Blockers:** 2

---

## Integration Points

### 1. feed_hygiene.py - is_valid_active_pick()

**Location:** Line 185-188 (after blocklist check)

**Current Code:**
```python
# 5. Retired-strategy blocklist (checks both strategy name and composite
#    (source_system, strategy) pairs — e.g. kimi_signal_tracking/default on FX)
if is_blocked_pick(pick):
    return False
```

**Required Change:**
Add FX kill switch check after line 188 and before line 191:

```python
# 5a. FX Kill Switch check (2026-05-06)
#     Detect and block toxic FOREX strategies with PF<0.9, decay>15pp, or 0% WR
if not os.environ.get("FX_KILL_SWITCH_DISABLED", "").strip():
    try:
        from alpha_engine.fx_kill_switch import check_strategy_for_kill
        strat = str(pick.get("strategy") or "").strip()
        if strat:
            should_kill, reason = check_strategy_for_kill(strat)
            if should_kill:
                logger.debug(
                    "[feed_hygiene] blocked fx_kill_switch: strategy=%s symbol=%s reason=%s",
                    strat, pick.get("symbol"), reason
                )
                return False
    except Exception as e:
        logger.warning("[feed_hygiene] FX kill switch check failed: %s — allowing pick", e)
```

---

### 2. strategy_blocklist.py - Dynamic Kill List Consumption

**Location:** Lines 34-188 (_RETIRED_STRATEGIES definition)

**Current Code:**
The `_RETIRED_STRATEGIES` frozenset contains hard-coded strategy names.

**Required Change:**
Add a function to consume the FX kill switch output:

```python
def is_fx_killed_strategy(strategy_name: str) -> bool:
    """Check if a strategy is killed via FX Kill Switch.
    
    This checks both known toxic FOREX strategies and dynamically
    detected strategies based on performance thresholds.
    """
    try:
        from alpha_engine.fx_kill_switch import check_strategy_for_kill
    except ImportError:
        return False
    
    should_kill, _ = check_strategy_for_kill(strategy_name)
    return should_kill
```

**Then modify is_blocked_strategy() around line 383-399:**

```python
def is_blocked_strategy(name) -> bool:
    """Return True if strategy name is retired or paper-only (not allowed live).

    Supports exact match AND glob patterns (e.g. 'commodity_momentum_*' matches
    'commodity_momentum_term', 'cta_commodity_*' matches 'cta_commodity_momentum_term').
    """
    if not name:
        return False
    s = str(name).strip()
    # Exact match first (fast path for most calls)
    if s in _BLOCKED_STRATEGIES:
        return True
    # Glob/pattern match: check entries containing * against the strategy name
    for entry in _BLOCKED_STRATEGIES:
        if '*' in entry and fnmatch.fnmatch(s, entry):
            return True
    # FX Kill Switch check (2026-05-06)
    if is_fx_killed_strategy(s):
        return True
    return False
```

---

## Rollback Plan

The FX Kill Switch follows existing project conventions:

1. **Environment Variable:** `FX_KILL_SWITCH_DISABLED=1` bypasses all kill rules
2. **Pattern:** Matches existing rollback patterns like `TOXIC_HOURS_DISABLED`, `MAX_RR_DISABLED`
3. **Implementation:** Already implemented in fx_kill_switch.py line 39

**Emergency Rollback Steps:**
```bash
# Disable FX kill switch globally
export FX_KILL_SWITCH_DISABLED=1

# Or for a specific run
FX_KILL_SWITCH_DISABLED=1 python -m alpha_engine.feed_hygiene
```

**Verification Command:**
```python
import os
from alpha_engine.fx_kill_switch import _FX_KILL_SWITCH_DISABLED
print(f"FX Kill Switch Status: {'DISABLED' if _FX_KILL_SWITCH_DISABLED else 'ACTIVE'}")
```

---

## Analysis Checklist

| Task | Status | Notes |
|------|--------|-------|
| Module imports - no circular import risk | ✓ PASS | fx_kill_switch.py only imports stdlib modules |
| Function signatures compatible | ✓ PASS | `check_strategy_for_kill()` returns `(bool, str)` |
| Rollback mechanism exists | ✓ PASS | `FX_KILL_SWITCH_DISABLED` follows existing pattern |
| Logging follows conventions | ✓ PASS | Uses `logging.getLogger(__name__)` |
| JSON audit format | ✓ PASS | JSONL format with timestamp, event, strategy, reason |
| Blocklist import integration | ⚠️ NEEDS_WORK | Import should use try/except defensive pattern |

---

## Blockers

### Blocker 1: Module Import Path
**Severity:** MEDIUM
**File:** fx_kill_switch.py line 18-20

The current import pattern in fx_kill_switch.py does not handle imports from alpha_engine properly in a submodule context. The code should use relative imports or a more robust import strategy.

**Recommendation:**
```python
# In feed_hygiene.py, use defensive import pattern already shown in line 18-21
try:
    from alpha_engine.fx_kill_switch import check_strategy_for_kill
except ImportError:
    def check_strategy_for_kill(*args, **kwargs):
        return False, "Import failed"
```

### Blocker 2: Initialization Side Effects
**Severity:** LOW
**File:** fx_kill_switch.py line 332-335

The `__main__` block at lines 332-343 runs on import when executed directly, but could trigger unwanted side effects if imported at module level elsewhere.

**Recommendation:**
This is acceptable as-is since it's wrapped in `if __name__ == "__main__":`, but ensure it's not accidentally triggered by automation.

---

## Integration Code Snippets

### feed_hygiene.py - Complete Addition

Location: After line 188 (after is_blocklist_pick check), before line 191 (before deterministic-loss guard)

```python
    # 5a. FX Kill Switch check (2026-05-06)
    #     Detect and block toxic FOREX strategies with PF<0.9, decay>15pp, or 0% WR
    if os.environ.get("FX_KILL_SWITCH_DISABLED", "") != "1":
        try:
            from alpha_engine.fx_kill_switch import check_strategy_for_kill
            strategy = str(pick.get("strategy") or "").strip()
            if strategy:
                should_kill, reason = check_strategy_for_kill(strategy)
                if should_kill:
                    logger.debug(
                        "[feed_hygiene] blocked fx_kill_switch: strategy=%s symbol=%s reason=%s",
                        strategy, pick.get("symbol"), reason
                    )
                    return False
        except Exception as e:
            logger.warning("[feed_hygiene] FX kill switch check failed: %s — allowing pick", e)
```

### strategy_blocklist.py - Complete Addition

1. Add to imports section (around line 31, after os import):
```python
from functools import lru_cache
```

2. Add function after `is_blocked_pick()` (around line 506):
```python

def is_fx_killed_strategy(strategy_name: str) -> bool:
    """Check if a strategy is killed via FX Kill Switch.
    
    This checks both known toxic FOREX strategies and dynamically
    detected strategies based on performance thresholds:
    - PF < 0.9 after 20+ trades
    - Decay > 15pp from all-time to rolling-30d WR
    - 0% WR on 15+ trades
    """
    if not strategy_name:
        return False
    
    if os.environ.get("FX_KILL_SWITCH_DISABLED", "") == "1":
        return False
    
    try:
        from alpha_engine.fx_kill_switch import check_strategy_for_kill
        should_kill, _ = check_strategy_for_kill(strategy_name)
        return should_kill
    except Exception:
        return False
```

3. Modify `is_blocked_strategy()` to use the new function:
```python
def is_blocked_strategy(name) -> bool:
    s = str(name).strip() if name else ""
    if not s:
        return False
    # Exact match first (fast path)
    if s in _BLOCKED_STRATEGIES:
        return True
    # Glob/pattern match
    for entry in _BLOCKED_STRATEGIES:
        if '*' in entry and fnmatch.fnmatch(s, entry):
            return True
    # FX Kill Switch dynamic check (2026-05-06)
    if is_fx_killed_strategy(s):
        return True
    return False
```

---

## Testing Recommendations

1. **Unit Test:**
```python
def test_fx_kill_switch_integration():
    os.environ["FX_KILL_SWITCH_DISABLED"] = "0"
    pick = {"strategy": "myfxbook_retail_contrarian", "symbol": "EURUSD=X"}
    assert is_valid_active_pick(pick) == False  # Should be killed
    
    os.environ["FX_KILL_SWITCH_DISABLED"] = "1"
    assert is_valid_active_pick(pick) == True  # Allow when disabled
```

2. **Integration Test:**
```python
def test_strategy_blocklist_fx_kill():
    from alpha_engine.strategy_blocklist import is_blocked_strategy
    assert is_blocked_strategy("myfxbook_retail_contrarian") == True
    assert is_blocked_strategy("forex_rsi2_mean_reversion") == True
```

---

## Conclusion

The FX Kill Switch module is **well-designed** and follows project conventions. However, **integration code needs to be added** to both `feed_hygiene.py` and `strategy_blocklist.py` before deployment.

**Immediate Actions:**
1. Add FX kill switch check to `is_valid_active_pick()` in feed_hygiene.py
2. Add `is_fx_killed_strategy()` helper to strategy_blocklist.py
3. Update `is_blocked_strategy()` to call the helper
4. Run integration tests

---

**Review Date:** 2026-05-06  
**Reviewer:** Integration Reviewer  
**Module Version:** fx_kill_switch.py v1.0.0
