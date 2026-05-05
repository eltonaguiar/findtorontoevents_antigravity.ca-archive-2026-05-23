# tmux_core.py — Future Refactor Milestone

> **Status:** Designed but not yet implemented  
> **Owner:** `.ruflo/orchestrator.py` (lines ~630–699)  
> **Target:** Extract tmux orchestration into `tools/swarm/tmux_core.py`  
> **Motivation:** Isolate tmux primitives from business logic; enable cross-swarm tmux sharing; make session lifecycle testable in isolation.

---

## Why Extract tmux_core.py

### Current State

`.ruflo/orchestrator.py` owns these tmux concerns directly:

```
run_hermes_tmux()         # lines ~630–699
  └── creates session, polls, captures, kills
_TMUX_GLOBAL_LOCK         # line ~811
  └── module-level lock, only in tmux path
run_agent()               # lines ~818–860
  └── decides direct vs tmux fallback at runtime
```

**Problems:**
- `run_hermes_tmux()` is tightly coupled to Hermes's CLI invocation pattern (`hermes chat -q`).
  If another engine (api_consult, worker_runner, etc.) needs a tmux session, there's no shared primitive.
- Session naming (`ruflo_{agent_key}_{ts}`) is Hermes-specific — hard to reuse.
- Lock is entangled with `run_agent()`'s control flow.
- Hard to unit-test session lifecycle (create → poll → capture → kill) in isolation.
- Polling loop in `run_hermes_tmux()` is imperative and opaque — no hooks for progress, timeout callbacks, or session events.

### Target State

```
tools/swarm/tmux_core.py       # Shared tmux primitives
  ├── TmuxSession              # Context manager: create → capture → kill
  ├── TmuxPool                 # Session pool with reuse + max-concurrency limit
  ├── tmux_lock()              # Module-level lock for session name allocation
  └── run_in_tmux(cmd, timeout, session_name=None)  # Generic runner

.ruflo/orchestrator.py         # Business logic, uses tmux_core
  ├── run_hermes_tmux()        # thin wrapper: builds hermes cmd → run_in_tmux()
  └── run_agent()              # decides direct/tmux, delegates to tmux_core

tools/swarm/worker_runner.py   # Worker adapter (future: can use tmux_core for PTY engines)
  └── (no tmux today, but reserved for future use)
```

---

## Scope of tmux_core.py

### Public API (proposed)

```python
# tools/swarm/tmux_core.py

import threading
from typing import Callable, Optional

# ── Module-level lock (must be module-level — shared across all callers) ──
_TMUX_LOCK = threading.Lock()

def tmux_lock() -> threading.Lock:
    return _TMUX_LOCK


# ── Session lifecycle ──────────────────────────────────────────────────────

class TmuxSession:
    def __init__(
        self,
        name: Optional[str] = None,
        pane_width: int = 120,
        pane_height: int = 40,
        poll_interval: float = 5.0,
    ):
        self.name = name          # e.g.ruflo_audit_researcher_2026-05-05T21-30-00
        self.pane_width = pane_width
        self.pane_height = pane_height
        self.poll_interval = poll_interval
        self._started = False

    @property
    def session_name(self) -> str:
        if self.name:
            return self.name
        raise RuntimeError(
            f'session name not set — call allocate() or use with tmux_pool.reserve()'
        )

    def allocate(self, prefix: str = 'swarm') -> str:
        from datetime import datetime, timezone
        ts = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H-%M-%S')
        self.name = f'{prefix}_{ts}'
        return self.name

    def create(self, cmd: str) -> None:
        tmux_cmd = (
            f'tmux new-session -d -s {self.name} '
            f'-x {self.pane_width} -y {self.pane_height} '
            f'\"{cmd}\"'
        )
        import subprocess
        subprocess.run(tmux_cmd, shell=True, check=True, timeout=15)
        self._started = True

    def wait_for_completion(self, timeout: float) -> bool:
        import time, subprocess
        elapsed = 0.0
        while elapsed < timeout:
            time.sleep(self.poll_interval)
            elapsed += self.poll_interval
            alive = subprocess.run(
                f'tmux has-session -t {self.name} 2>/dev/null',
                shell=True, timeout=5
            )
            if alive.returncode != 0:
                return True   # session exited
        return False          # timed out

    def capture(self) -> str:
        import subprocess
        out = subprocess.run(
            f'tmux capture-pane -t {self.name} -p -S 0',
            shell=True, capture_output=True, text=True, timeout=15
        )
        return out.stdout

    def kill(self) -> None:
        import subprocess
        subprocess.run(
            f'tmux kill-session -t {self.name} 2>/dev/null',
            shell=True, timeout=5
        )

    # Context manager: ensures session is killed even on exception
    def __enter__(self): return self
    def __exit__(self, *args):
        if self._started:
            self.kill()


# ── Pool manager ────────────────────────────────────────────────────────────

class TmuxPool:
    MAX_CONCURRENT = 3  # protect system tmux daemon from overload

    def __init__(self):
        # Semaphore is the correct primitive here — avoids the fragile
        # busy-wait + lock-release/re-acquire pattern that risks deadlock
        # if an exception fires between release() and acquire().
        self._sem = threading.Semaphore(self.MAX_CONCURRENT)
        self._active: set[str] = set()   # track active session names for logging

    def run(
        self,
        cmd: str,
        timeout: float = 300,
        session_prefix: str = 'swarm',
        pane_width: int = 120,
        pane_height: int = 40,
    ) -> tuple[bool, str]:
        if not cmd or not cmd.strip():
            raise ValueError('TmuxPool.run() requires a non-empty cmd')
        # Semaphore.acquire() blocks until a slot is free; auto-releases on __exit__.
        # This replaces the fragile busy-wait + lock-release/re-acquire pattern.
        self._sem.acquire()

        session = TmuxSession(pane_width=pane_width, pane_height=pane_height)
        name = session.allocate(prefix=session_prefix)

        try:
            with tmux_lock():
                session.create(cmd)
            self._active.add(name)

            completed = session.wait_for_completion(timeout)
            output = session.capture()

            return completed, output
        finally:
            session.kill()
            self._active.discard(name)
            # Semaphore release must be last — releases the concurrency slot.
            # Even if kill() or discard() raise, this runs in __exit__.
            self._sem.release()
```

### Hermes-specific wrapper (orchestrator.py side)

```python
def run_hermes_tmux(agent_key, model_tag, prompt, timeout=300):
    from tools.swarm import tmux_core
    import shlex

    session_prefix = f'ruflo_{agent_key}'
    safe_prompt = prompt.replace('\n', '\\n').replace(':', '\\:')
    cmd = (
        f'{HERMES_BIN} chat -q \u0027{safe_prompt}\u0027 -Q '
        f'--source tool --yolo --ignore-user-config --model \u0027{model_tag}\u0027'
    )

    _, output = tmux_core.TmuxPool().run(
        cmd=cmd,
        timeout=timeout,
        session_prefix=session_prefix,
    )
    return sanitize_keys(output)
```

---

## Migration Path (No Big-Bang)

### Phase 1 — Mirror and wrap (low risk)

1. Create `tools/swarm/tmux_core.py` with the classes above.
2. In `orchestrator.py`, import `tmux_core` and change `run_hermes_tmux()` to:

   ```python
   from tools.swarm import tmux_core

   def run_hermes_tmux(agent_key, timeout=DEFAULT_TIMEOUT):
       # ... build cmd and prompt ...
       pool = tmux_core.TmuxPool()
       _, output = pool.run(cmd=cmd, timeout=timeout, session_prefix=f'ruflo_{agent_key}')
       return sanitize_keys(output)
   ```

   Keep `_TMUX_GLOBAL_LOCK` in `orchestrator.py` during this phase — it's only used in the tmux path so there's no performance regression.

### Phase 2 — Retire orchestrator's own lock

Once `TmuxPool` is tested and stable, remove `_TMUX_GLOBAL_LOCK` from `orchestrator.py`. The pool's internal `_lock` + `_active` set handles concurrency.

### Phase 3 — Share across workers (future)

If `worker_runner.py` needs tmux for PTY engines (e.g. `freebuff` via `pty_driver.py`), both orchestrator and worker import the same `TmuxPool` singleton:

```python
# tools/swarm/tmux_core.py
_POOL_INSTANCE: Optional[TmuxPool] = None

def get_pool() -> TmuxPool:
    global _POOL_INSTANCE
    if _POOL_INSTANCE is None:
        _POOL_INSTANCE = TmuxPool()
    return _POOL_INSTANCE
```

---

## What This Unblocks

| Problem today | Solved by tmux_core |
|---|---|
| `run_hermes_tmux()` is Hermes-specific | `TmuxPool.run()` is engine-agnostic |
| No max-concurrency control | `TmuxPool.MAX_CONCURRENT = 3` |
| Lock entangled with `run_agent()` | Pool manages concurrency internally |
| Session lifecycle untestable | `TmuxSession` is a unit-testable class |
| No progress hooks (poll loop is opaque) | Future: add `on_session_exit`, `on_timeout` callbacks |
| `worker_runner.py` can't share sessions | Both import `tmux_core.get_pool()` |

---

## Open Questions

1. **Session reuse vs recreation:** Should `TmuxPool` cache completed sessions for reuse within a short window (e.g. 60s)? This would reduce session create/destroy overhead in `continuous_mode()` loops. Trade-off: complexity + potential stale-output risk.

2. **Telemetry:** Should `TmuxSession` emit lifecycle events (created, completed, timed_out, killed) to a central log so the audit dashboard can show tmux health? Requires a sink (stderr, Redis bus, or file).

3. **Windows/WSL boundary:** Today, orchestrator runs on Windows but tmux sessions spawn in WSL (`wsl bash -c ...`). When `tmux_core.py` is called from WSL-native code (e.g. a cron script), the WSL bridge is not needed. Can `TmuxPool` detect its runtime environment and skip the bridge?

4. **Alternative to tmux:** For environments without tmux (pure Windows, some CI runners), should `TmuxPool` fall back to `subprocess.Popen` with piped stdout/stderr? This would make the orchestrator work on Windows without WSL tmux dependency.

5. **Singleton vs per-call instantiation:** Currently `run_hermes_tmux()` creates a fresh `TmuxPool()` per call. `MAX_CONCURRENT=3` only constrains concurrent calls within one orchestrator process — two cron jobs each get their own pool. For true system-wide protection of the tmux daemon, use the `get_pool()` singleton pattern from Phase 3 immediately rather than waiting for Phase 3.

---

## Related Files

| File | Role today | Role after refactor |
|---|---|---|
| `.ruflo/orchestrator.py` | Owns all tmux code | Uses `tmux_core` |
| `tools/swarm/tmux_core.py` | **Does not exist** | Shared tmux primitives |
| `tools/swarm/worker_runner.py` | No tmux today | Future: uses `tmux_core.get_pool()` |
| `tools/swarm/pty_driver.py` | PTY driver for freebuff | No change (tmux optional alternative) |
| `updates/TMUX_CORE_REFACTOR_MILESTONE.md` | **This file** | Architecture doc |

---

*Created 2026-05-05 during audit swarm verification session. Placeholder for future extraction.*