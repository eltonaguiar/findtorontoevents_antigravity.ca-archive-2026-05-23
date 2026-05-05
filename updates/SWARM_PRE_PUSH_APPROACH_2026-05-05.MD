# Pre-Push Swarm Review — Bug Fixes Approach (2026-05-05)

## Context

After a 3-round comprehensive swarm review of the ruflo/orchestrator.py and tools/swarm/worker_runner.py, three bug fixes were identified and implemented. This doc captures the approach and design decisions for second-opinion review before pushing to origin.

---

## Fix 1: Thread Safety — tmux Path Serialization

### Problem
Concurrent threads in `run_swarm_audit()` race on tmux session names and subprocess handles. The original `results_lock` only wrapped the dict write — `run_agent()`'s tmux fallback was unprotected.

### Approach: Scope Lock to tmux Path Only

```
Direct mode (Hermes) → NO lock → retains parallelism ✅
Tmux fallback path  → _TMUX_GLOBAL_LOCK → serialized ✅
```

**Key insight:** `run_hermes_direct()` uses `subprocess.run()` which is naturally thread-safe for independent invocations. Only the tmux path has shared state (session names + subprocess handles).

**Why NOT lock the whole `run_agent()` call:**
- Would serialize all threads, destroying parallelism
- Dict write (GIL-protected) is already safe in CPython
- Only tmux subprocess is shared state that needs protection

**Implementation:**
```python
# Module level (created once at import time)
_TMUX_GLOBAL_LOCK = threading.Lock()

# Inside run_agent()
if mode == 'direct':
    result = run_hermes_direct(agent_key, timeout=timeout)
    if result is None and shutil.which('tmux'):
        with _TMUX_GLOBAL_LOCK:           # <— only this path locked
            result = run_hermes_tmux(agent_key, timeout=timeout)
    return result
else:
    with _TMUX_GLOBAL_LOCK:               # <— tmux mode also locked
        return run_hermes_tmux(agent_key, timeout=timeout)
```

**No deadlock risk:** `_TMUX_GLOBAL_LOCK` is never nested — it's always at the top level of the function it's used in.

---

## Fix 2: compile_insights() — Deterministic Snapshot with Dedup + Cap

### Problem
`compile_insights()` overwrites `COMPILED_latest.json` with only the last 50 files. Concurrent calls clobber each other. **Also:** the naive "append last 50 to existing" approach duplicated the same 50 files on every call (bug caught in pre-push swarm review).

### Approach: Module-Level Lock + Deterministic Rebuild

```python
_COMPILE_LOCK = threading.Lock()  # module-level, not per-call local
_COMPILE_MAX_ENTRIES = 500        # cap prevents unbounded growth

def compile_insights():
    all_files = sorted([...])          # newest-first
    source_files = all_files[-50:]    # last 50
    deduped: dict[str, dict] = {}
    for f in reversed(source_files):  # oldest-first so newer overwrites
        deduped[f] = {**json.load(f)}
    entries = list(deduped.values())[:_COMPILE_MAX_ENTRIES]
    with _COMPILE_LOCK:
        json.dump(entries, open(summary_path, 'w'))
```

**Why module-level lock:** Per-call local locks each create a *new* lock object — no actual serialization across concurrent callers. Module-level lock is created once at import, shared by all callers.

**Why deterministic rebuild (not append-merge):** Appending the last 50 to the existing compiled file duplicated entries — every call added the same 50 files again. Rebuilding from source files (with dedup-by-filename) is simpler and correct.

**Why cap=500:** Future-proofs against the window expanding. 500 entries × ~5KB = ~2.5MB — well within `json.load()` performance limits. With the current 50-file window this cap never triggers, but it's there for when `continuous_mode()` cycles many times.

---

## Fix 3: Empty-Envelope Retry — Bounded Exponential Backoff

### Problem
`call_gemini()`, `call_opencode_or_kilo()`, `call_copilot()` each had single fixed 1s retry — no upper bound, no backoff.

### Approach: Max-Retries + Exponential Backoff

```python
max_retries = 3  # max 3 retries after initial call
for attempt in range(max_retries + 1):
    rc, out, err = _run(cmd, stdin_data=prompt, timeout=900)
    if rc == 0 and not out.strip():
        if attempt < max_retries:
            backoff = 2 ** attempt  # 1s, 2s, 4s
            time.sleep(backoff)
            continue
        # Exhausted — tag and return
        meta = _cli_meta(rc)
        meta['transport_status'] = 'closed-by-peer'
        return out, '', meta
    break  # got content or rc != 0 → stop

if rc != 0:
    sys.stderr.write(f'[{engine} rc={rc}] {err[-500:]}\n')
return out, '', _cli_meta(rc)
```

**Why exponential (1s, 2s, 4s):** Linear backoff (1s, 2s, 3s) gives provider no time to recover. Exponential gives providers breathing room to clear queues.

**Why max_retries=3:** 4 total attempts (1 initial + 3 retries) is a good balance between catching transient failures and not burning time. Typical kilo/copilot failures clear on 2nd attempt. 4th attempt has low success probability.

**Why `closed-by-peer` tag:** Downstream aggregators (swarm_stats.py, audit_trail) can detect this pattern and flag providers with high closed-by-peer rates.

---

## What Was Rejected

1. **Lock entire `run_agent()` call** (original attempt) — rejected after first code review. Serializes all threads even when unnecessary. Direct-mode callers don't need serialization.

2. **Per-call local lock in `compile_insights()`** — rejected after first code review. Each call creates a new lock object — no actual serialization.

3. **Unbounded retry loop** — rejected as-is. No upper limit means pathological provider failures cause infinite loops.

4. **Merge stale PRs #825 and #826** — skipped. Both PRs were reviewed and their fixes are either already on main or superseded by the 2026-05-05 bugfix session. Cherry-picking would have reintroduced broken code.

---

## Files Changed

- `.ruflo/orchestrator.py` — `_TMUX_GLOBAL_LOCK`, `_COMPILE_LOCK`, `run_agent()` tmux lock, `compile_insights()` append-merge
- `tools/swarm/worker_runner.py` — retry loop in 3 functions
- `updates/2026-05-05-swarm-ruflo-bug-fixes.md` — documentation

## Status

- Syntax checks: ✅ both files pass
- Two rounds of code review: ✅ caught per-call lock bug and redundant serialization
- Committed to: `fix/hardcoded-paths-and-bare-excepts-2026-05-05` (commit `1a05af10ff4`)

## Open Questions — RESOLVED

1. **TOCTOU race on tmux fallback:** ✅ Non-issue. `run_hermes_direct()` returns None (local scope). The `shutil.which('tmux')` check is idempotent. The `_TMUX_GLOBAL_LOCK` wraps the actual subprocess creation. No shared state between the check and the lock.

2. **Unbounded file growth:** ✅ Fixed. Added `_COMPILE_MAX_ENTRIES = 500` cap. Also changed from append-merge to deterministic rebuild which eliminates the duplication bug.

3. **`closed-by-peer` on first empty:** ✅ Keep on exhaustion only. The tag means "provider accepted the connection but closed it before sending data" — this pattern only manifests after retries when transient conditions persist. First-try empty with rc=0 is ambiguous (could be server-side rate limit vs genuine close).

4. **`results_lock` for dict write:** ✅ Keep it. GIL protects CPython dict assignment, but: (a) the lock documents intent, (b) it's cheap, (c) future Python interpreters may not have the GIL. Parallelism for direct-mode callers is restored (lock no longer wraps `run_agent()` call).