# Swarm + Ruflo Code Review — Bug Report (2026-05-05)

**Scope:** Full audit of `tools/swarm/` and `.ruflo/` (orchestrator, worker_runner, swarm_run,
swarm_followup, api_consult, config_loader, session_manager, safety, swarm_inspect, swarm_stats,
swarm_janitor, _engine_overrides, and the ruflo orchestrator/agents).

**Result:** 4 confirmed bugs fixed, 2 additional observations documented.

---

## Bug 1 — `swarm_followup.py`: Stale `ALL_ENGINES` list (critical)

**File:** `tools/swarm/swarm_followup.py`

**What was broken:**
`swarm_followup.py` contained an `ALL_ENGINES` tuple with only 11 engines:
```python
ALL_ENGINES = (
    "claude", "gemini", "opencode", "kilo", "copilot",
    "freebuff",
    "deepseek", "cerebras", "xai", "inception", "ollama_cloud",
)
```

`worker_runner.py` has supported 22 engines for some time. Passing any of the 11 missing engines
in a YAML multi-turn chain config caused `swarm_followup.py` to immediately abort with:
```
[swarm-followup] unknown engine 'kimi'; supported: ('claude', 'gemini', ...)
```

**Missing engines:** `agent`, `kimi`, `openclaude`, `codex`, `ollama_local`, `openrouter`,
`nous`, `groq`, `huggingface`, `gemini_api`, `github_models`, `pollinations`

**Fix:** Expanded `ALL_ENGINES` to match `worker_runner.py`.

---

## Bug 2 — `swarm_run.py`: Identical try/except body in post-session import (medium)

**File:** `tools/swarm/swarm_run.py`

**What was broken:**
The second import of `session_manager` (post-run bookkeeping, ~line 671) had this pattern:
```python
try:
    from tools.swarm import session_manager
except ImportError:
    from tools.swarm import session_manager  # ← identical; doesn't help
```

The `except` branch is supposed to add the repo root to `sys.path` before retrying the import
(the first occurrence of this pattern at line 607 does this correctly). Without `sys.path.insert`,
the `except` branch re-raises the same `ImportError`, crashing the post-run bookkeeping when
`swarm_run.py` is invoked as a script.

In practice this was masked because the _first_ import (at line 607) already corrected
`sys.path`, so the second import succeeded unconditionally. The dead `except` was nonetheless
misleading and would silently fail if execution ever reached line 671 without the first block
having run.

**Fix:** Added `sys.path.insert(0, str(REPO))` to the `except` branch.

---

## Bug 3 — `api_consult.py`: `transport_status` "200" vs "ok" inconsistency (low)

**File:** `tools/swarm/api_consult.py`

**What was broken:**
`call_openai_compat()` (used by deepseek, xai, inception, openrouter, groq, huggingface,
gemini_api, github_models, pollinations) set:
```python
meta["transport_status"] = str(status)   # → "200" on success
```

`call_cerebras()` and `_call_cerebras_via_http()` correctly set:
```python
meta["transport_status"] = "ok"
```

`swarm_inspect.py` only suppresses the `transport_status` column value when it equals `"ok"`:
```python
if ts and ts != "ok":
    rec["transport_status"] = ts
```

This caused every successful call via `call_openai_compat` to surface `"200"` in the inspect
table as a non-ok status, generating visual noise and making it impossible to distinguish
actual errors from normal 200 responses at a glance.

**Fix:** `call_openai_compat` now sets `meta["transport_status"] = "ok" if status < 300 else str(status)`.

---

## Bug 4 — `swarm_run.py` / `swarm_followup.py`: Unhandled `KeyError` from unresolved env vars (medium)

**Files:** `tools/swarm/swarm_run.py`, `tools/swarm/swarm_followup.py`

**What was broken:**
Both files' `_load_yaml_config()` helper caught `RuntimeError` (raised when `pyyaml` is missing)
but not `KeyError`. `config_loader.interpolate()` raises `KeyError` when a YAML config contains
`${VAR}` where `VAR` is not set in the environment and has no `:-default`.

Example YAML:
```yaml
prompt_file: ${SWARM_PROMPT_FILE}  # unset, no default
```

Without the fix, the unhandled `KeyError` would propagate as a bare Python traceback:
```
KeyError: 'SWARM_PROMPT_FILE'
Traceback (most recent call last):
  ...
```

With the fix, users get an actionable message:
```
[swarm-run] YAML config swarm.yaml references unresolved env var 'SWARM_PROMPT_FILE'.
            Add 'SWARM_PROMPT_FILE' to your environment or use ${VAR:-default} syntax.
```

**Fix:** Added `except KeyError` handlers in both `_load_yaml_config` implementations.

---

## Observation A — `.ruflo/orchestrator.py`: `verify_hermes()` reachability (low, no fix needed)

`verify_hermes()` has a print/return at the bottom that is only reached when hermes exits
non-zero (no exception, but returncode != 0). The logic is correct; it just requires reading
carefully because the two exit paths are separated by an exception boundary. No bug, noted here
for future readers.

---

## Observation B — `.ruflo/orchestrator.py`: `run_hermes_tmux` blocking sleep (low)

`run_hermes_tmux()` uses `time.sleep(timeout)` (default 300 s) to wait for the agent to
finish, then captures the tmux pane. This always blocks the full timeout even if the agent
completes in 10 s. This function is a fallback path (only used when direct mode fails), so the
impact is low. No fix applied; left for a follow-up PR if the tmux path ever becomes primary.

---

## Verification

Tests run before and after fixes — 2/2 pass:
```
tests/test_swarm_tooling.py::test_copilot_prompt_preserves_metacharacters  OK
tests/test_swarm_tooling.py::test_load_dotenv_overrides_empty_env           OK
```
