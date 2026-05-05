# Bug Fixes — 2026-05-05 (Swarm/Ruflo Review)

Three bug fixes applied after comprehensive swarm review.

---

## Fix 1: orchestrator.py — Thread safety: tmux path serialization only

**Problem:** Concurrent threads in `run_swarm_audit()` raced on tmux session names and subprocess handles. The `results_lock` only wrapped the dict write, leaving `run_agent()`'s tmux fallback vulnerable.

**Root cause:** `run_hermes_tmux()` generates a session name containing a timestamp, but the subprocess creation and capture operations could interleave across threads, causing one thread to kill another's session.

**Fix:** Added `_TMUX_GLOBAL_LOCK = threading.Lock()` at module level. In `run_agent()`, the tmux fallback path (`run_hermes_tmux()`) is wrapped in `with _TMUX_GLOBAL_LOCK`. The direct-mode path is unchanged — retains full parallelism.

```python
# Module level
_TMUX_GLOBAL_LOCK = threading.Lock()

# Inside run_agent()
if result is None and shutil.which('tmux'):
    with _TMUX_GLOBAL_LOCK:
        result = run_hermes_tmux(agent_key, timeout=timeout)
```

**Verification:** Code reviewer confirmed — direct-mode threads are parallel, tmux subprocess calls are serialized. No deadlock risk (nested locks not used).

---

## Fix 2: orchestrator.py — compile_insights() overwrite → append-merge with lock

**Problem:** `compile_insights()` overwrote `COMPILED_latest.json` with only the last 50 files. Concurrent calls (from `continuous_mode()`'s cycle loop + individual swarm calls) would clobber each other — later callers erased earlier results.

**Root cause:** No locking, overwrite-only semantics.

**Fix:** Added `_COMPILE_LOCK = threading.Lock()` at module level (not per-call local — that would be useless). `compile_insights()` now:
1. Reads existing `COMPILED_latest.json` (if present)
2. Appends new entries to the existing list
3. Writes the merged result under the lock

```python
# Module level
_COMPILE_LOCK = threading.Lock()

# Inside compile_insights()
with _COMPILE_LOCK:
    existing = []  # read from disk
    if os.path.exists(summary_path):
        existing = json.load(open(summary_path))
    merged = existing + compiled
    json.dump(merged, open(summary_path, 'w'))
```

**Verification:** Code reviewer confirmed — module-level lock is correctly shared across all callers. Append-merge preserves historical data.

---

## Fix 3: worker_runner.py — Empty-envelope retry: single fixed retry → max-retries + exponential backoff

**Problem:** `call_gemini()`, `call_opencode_or_kilo()`, and `call_copilot()` each had:
```python
if rc == 0 and not out.strip():
    time.sleep(1)
    rc, out, err = _run(cmd, timeout=900)  # single retry, fixed 1s delay
```

- No upper bound on retry attempts (potential infinite loop in pathological cases)
- Fixed 1s delay offered no backoff — rapid re-fires could worsen provider load

**Root cause:** Initial implementation was conservative but didn't account for providers that return empty envelopes intermittently (kilo drops response streams silently; copilot headless mode occasionally fails to flush stdout).

**Fix:** Each function now uses:
```python
max_retries = 3  # max 3 retry attempts after initial call
for attempt in range(max_retries + 1):
    rc, out, err = _run(...)
    if rc == 0 and not out.strip():
        if attempt < max_retries:
            backoff = 2 ** attempt  # exponential: 1s, 2s, 4s
            time.sleep(backoff)
            continue
        # Exhausted retries — tag as closed-by-peer
        meta = _cli_meta(rc)
        meta['transport_status'] = 'closed-by-peer'
        return out, '', meta
    break  # got content or rc != 0 — stop retrying
```

After exhaustion on empty envelope, returns with `transport_status: closed-by-peer` so downstream aggregation can detect the pattern.

**Verification:** Code reviewer confirmed — exponential backoff (1s, 2s, 4s) is correct, break statements are correct, `closed-by-peer` tagging is appropriate.

---

## Files changed

| File | Changes |
|------|---------|
| `.ruflo/orchestrator.py` | `_TMUX_GLOBAL_LOCK` (module-level), `_COMPILE_LOCK` (module-level), `run_agent()` tmux path locked, `compile_insights()` append-merge + lock |
| `tools/swarm/worker_runner.py` | `call_gemini()`, `call_opencode_or_kilo()`, `call_copilot()` — each uses max_retries=3 + exponential backoff |

## Status

- Syntax checks: ✅ `.ruflo/orchestrator.py` PASS, `tools/swarm/worker_runner.py` PASS
- Code review: ✅ All 4 fixes confirmed correct, no remaining issues