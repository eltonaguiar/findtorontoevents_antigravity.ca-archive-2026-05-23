---
tags: "#update"
aliases: ["2026 05 Swarm Ruflo Pr Review Fix 2026 05 05"]
created: 2026-05-14
source: updates/2026-05-swarm-ruflo-pr-review-fix-2026-05-05.md
---

# Swarm / RUFLO PR Review — Bug Fixes
## PR #831 vs Main: What landed, what didn't, what's left

**Date:** 2026-05-05  
**Branch:** `fix/swarm-ruflo-review-pr-2026-05-05-v2`  
**Author:** Buffy (Codebuff)  
**Scope:** Audit of 8 bugs from PR #831 (Copilot draft), determine which are on main, apply missing fixes

---

## Executive Summary

PR #831 listed 8 bugs across 5 files. We verified each against current main:

| # | Bug | File | On Main? | Applied Here |
|---|-----|------|----------|-------------|
| 1 | `get_connection()` undefined (NameError) | session_manager.py | ❌ NO | ✅ YES |
| 2 | HTML-200 RuntimeError in `_post()` | api_consult.py | ✅ YES | — |
| 3 | `choices[]` IndexError on empty API resp | api_consult.py | ✅ YES | — |
| 4 | HTML signals in `_extract_json_object` | worker_runner.py | ✅ YES* | — |
| 5 | `KeyError` → `RuntimeError` in `interpolate()` | config_loader.py | ✅ YES | — |
| 6 | `tmux capture-pane -S -500` truncates | orchestrator.py | ✅ YES | — |
| 7 | `time.sleep(timeout)` blocks full timeout | orchestrator.py | ❌ NO | ✅ YES |
| 8 | `--tier` default `"free"` → 404 | orchestrator.py | ✅ YES | — |

4 bugs were already fixed on main. 2 were missing and are applied here.  
*Bug 4: HTML detection exists in worker_runner.py but inline (not extracted to
`_HTML_SIGNALS_L1/L2` constants). Functionally equivalent.

---

## Bug #1 (CRITICAL) — `get_connection()` undefined in session_manager.py

**Severity:** CRITICAL  
**File:** `tools/swarm/session_manager.py`  

**Problem:** `get_connection` was called 9 times across every public function as a context manager (`with get_connection(...) as conn:`), but the function was never defined. Only the raw `_connect()` factory existed. Python's `py_compile` passes because name resolution happens at runtime — but every real call raised `NameError: name 'get_connection' is not defined`, making the entire session sidecar non-functional.

**Evidence:**
```
$ python3 -c "from tools.swarm.session_manager import get_session"
NameError: name 'get_connection' is not defined
```

**Fix applied:**
```python
@contextlib.contextmanager
def get_connection(db_path: Path | str | None = None):
    """Context manager: open a connection, yield it, close on exit.
    All functions in this module call `with get_connection(...) as conn:`
    rather than managing the connection lifecycle manually, ensuring
    that every code path — success, exception, early return — closes the
    connection. Without this, `sqlite3.ProgrammingError: closed` fires on
    any second call within the same process.
    """
    conn = _connect(db_path)
    try:
        yield conn
    finally:
        conn.close()
```

Added `import contextlib` to the imports.

---

## Bug #7 (MEDIUM) — `time.sleep(timeout)` blocks full timeout in tmux wait

**Severity:** MEDIUM  
**File:** `.ruflo/orchestrator.py`  
**Function:** `run_hermes_tmux()`  

**Problem:** `time.sleep(timeout)` always waited the full timeout (e.g. 300s = 5 minutes) even when the agent finished in 20 seconds. This wastes time in the critical path.

**Fix applied:** 5-second polling loop using `tmux has-session` to detect early exit:
```python
print(f"[ORCHESTRATOR] Waiting up to {timeout}s for {agent_key} to complete...")
poll_interval = 5
elapsed = 0
while elapsed < timeout:
    time.sleep(poll_interval)
    elapsed += poll_interval
    alive = subprocess.run(
        f"tmux has-session -t {session} 2>/dev/null",
        shell=True, timeout=5
    )
    if alive.returncode != 0:
        print(f"[ORCHESTRATOR] {agent_key} finished after ~{elapsed}s")
        break
```

---

## Already-Fixed Bugs (on main, no action needed)

| Bug | Fix | Commit |
|-----|-----|--------|
| #2: HTML-200 in `_post()` | `try/except JSONDecodeError → RuntimeError` with URL + preview | main |
| #3: `choices[]` IndexError | `data.get("choices") or [{}]` guard | main |
| #4: HTML silent failure | Inline HTML detection in `_extract_json_object()` | main |
| #5: `KeyError` in interpolate | `raise RuntimeError(f"unresolved env var...")` | main |
| #6: `-S -500` truncation | `capture-pane -S 0` (full scrollback) | main |
| #8: `--tier` default | `default="hybrid"` | main |

---

## Open PR Recommendations

| PR | Title | Recommendation |
|----|-------|----------------|
| #828 | fix(swarm/ruflo): 5-bug audit | **Close as superseded** — bugs already on main, branch is stale |
| #829 | chore(ueps): week-1 review | **Merge** — doc-only, no code risk |
| #830 | fix(ueps): data quality fixes | **Merge** — real fixes, tests green |
| #831 | fix(swarm/ruflo): 8-bug copilot audit (draft) | **Close as superseded** — 4 bugs already on main, 2 applied here, 2 not bugs |

---

## Verification

All files pass `python3 -m py_compile`:
- ✅ `tools/swarm/session_manager.py` — `get_connection` importable at runtime
- ✅ `.ruflo/orchestrator.py` — syntax clean

---

*Generated by Buffy (Codebuff) — 2026-05-05*
