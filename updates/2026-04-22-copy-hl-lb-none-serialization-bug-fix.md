# Fix: `copy_hl_lb_None` Serialization Bug

**Date:** 2026-04-22
**File:** `copy_trader_intel/hyperliquid_scraper.py`
**Issue:** Strategy name `copy_hl_lb_None` emitting with -289% mean PnL across 96 symbols

---

## Problem

The `copy_hl_lb_None` strategy was created when the HyperLiquid leaderboard API returned `null`/`None` for the `displayName` field. The code:

```python
display = entry.get("displayName", addr[:8])  # Returns None if key exists but value is None
addresses[addr.lower()] = f"lb_{display}"      # Becomes "lb_None"
```

This created a strategy name `copy_hl_lb_None` that:
- Had **279 closed trades** across **96 symbols**
- **31.9% win rate**
- **-289.7% mean PnL**
- Was the **highest blast radius drain** in the entire system

The `_None` suffix indicated a serialization bug, not a real strategy parameter.

---

## Root Cause

Python's `dict.get(key, default)` only returns the default when the key is **missing**, not when the key exists but the value is explicitly `None`.

The HyperLiquid API returns:
```json
{"ethAddress": "0x...", "displayName": null}
```

So `entry.get("displayName", addr[:8])` returns `None`, not the fallback.

---

## Fix Applied

Changed line 601 in `hyperliquid_scraper.py`:

```python
# Before (buggy):
display = entry.get("displayName", addr[:8])

# After (fixed):
display = entry.get("displayName") or addr[:8]
# Sanitize: no spaces, no None literals
display = str(display).replace(" ", "_").replace("None", "unknown")
```

This ensures:
1. If `displayName` is `None` or empty string, fall back to `addr[:8]`
2. Convert to string and sanitize spaces → underscores
3. Replace literal "None" with "unknown" as defense-in-depth

---

## Validation

- ✅ Python syntax check passed
- ✅ `strategy_blocklist.py` already has `copy_hl_lb_None` in `_RETIRED_STRATEGIES`
- ✅ Composite pair `("copy_trader_intel", "copy_hl_lb_None")` already blocked

---

## Prevention

This pattern (`dict.get(key, default)` with potentially-null API values) may exist elsewhere. A project-wide audit is recommended.

---

## Impact

- **Immediate:** No new `copy_hl_lb_None` picks will be generated
- **Existing:** Already-blocked by strategy_blocklist.py
- **Future:** Proper fallback labels like `lb_0xabc123` or `lb_unknown` instead of `lb_None`
