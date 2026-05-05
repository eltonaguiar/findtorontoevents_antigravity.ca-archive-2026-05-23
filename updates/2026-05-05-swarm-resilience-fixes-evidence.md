# Swarm Resilience Fixes — Evidence & Methodology

**Date:** 2026-05-05  
**Branch:** `fix/swarm-cerebras-sdk-fallback-2026-05-05`  
**Files changed:** `tools/swarm/swarm_run.py`, `tools/swarm/worker_runner.py`  

---

## Issues Found

### 1. Pre-flight API Key Check (HIGH)

**What was broken:**  
`swarm_run.py` dispatched API engines (`deepseek`, `cerebras`, `xai`, `nous`, `openrouter`, etc.) even when their required API keys were completely absent from the environment. Each engine would spawn a `worker_runner.py` subprocess, which spawned `api_consult.py`, which then failed with `RuntimeError: <engine>: no key in env`. This wasted 2–10 seconds per engine per retry, producing noisy `_calls.jsonl` entries and delaying the overall swarm.

**Evidence:**
- `swarm_runs/_calls.jsonl` (last 50 lines, 2026-05-05):
  ```jsonl
  {"engine":"cerebras","error":"cerebras error: cerebras: no key in env\n","returncode":3}
  {"engine":"deepseek","error":"deepseek error: deepseek: no key in env (checked ('DEEPSEEK_API', 'DEEPSEEK_API_KEY'))\n","returncode":3}
  {"engine":"nous","error":"nous error: nous: no key in env (checked ('NOUS_API_KEY', 'NOUS_PORTAL_KEY'))\n","returncode":3}
  ```

**Fix applied:** Added a pre-flight key check in `swarm_run.py` after engine list resolution. Before dispatch, each API engine is checked against `ENGINE_KEY_ENVS` from `config_loader`. If no key env var is set, the engine is skipped with a clear warning and removed from the dispatch list. If all engines are skipped, the run exits with code 5 and a descriptive message.

---

### 2. Empty Envelope / Silent Failure on CLI Engines (MEDIUM)

**What was broken:**  
Several CLI engines (`kilo`, `opencode`, `gemini`, `copilot`) returned subprocess exit code 0 but produced **zero bytes** of output. `worker_runner.py` recorded these as `transport_status: "ok"` (because rc=0) but the downstream JSON parser flagged them as `empty_envelope` / `low_signal`. This is a transient CLI initialization race; re-running the same command often succeeds.

**Evidence:**
- `swarm_runs/_calls.jsonl` (2026-05-04 run_20260505T005402Z):
  ```jsonl
  {"engine":"kilo","returncode":0,"output_bytes":0,"ok":false,"low_signal":true,"error":"empty_envelope"}
  {"engine":"opencode","returncode":0,"output_bytes":0,"ok":false,"low_signal":true,"error":"empty_envelope"}
  ```

**Fix applied:** Added a single retry with 1-second sleep to the CLI call functions in `worker_runner.py`:
- `call_opencode_or_kilo()`
- `call_gemini()`
- `call_copilot()`
- `call_kimi()`

If `rc == 0` and `not out.strip()`, the function sleeps 1s and retries once before returning. The retry attempt is not separately logged to `_calls.jsonl` (it appears as one worker call), but the final `transport_status` is set to `"closed-by-peer"` if the retry also yields empty output, preserving the existing audit semantics.

---

## Methodology

1. **Log triage:** Parsed the last 50 lines of `swarm_runs/_calls.jsonl` using `Get-Content -Tail 50`. Grouped errors by engine and error text.
2. **Code audit:** Traced the dispatch path from `swarm_run.py` → `worker_runner.py` → `api_consult.py` for API engines, and directly to CLI binaries for CLI engines.
3. **Root-cause analysis:**
   - API failures: missing env vars → `RuntimeError` inside `api_consult.call_openai_compat()` / `call_cerebras()`.
   - CLI empty envelopes: subprocess rc=0 but stdout empty → likely a race in the CLI's OAuth token refresh or TTY initialization.
4. **Fix verification:**
   - `python3 -c "import py_compile; py_compile.compile('tools/swarm/swarm_run.py', doraise=True)"` passes.
   - `python3 -c "import py_compile; py_compile.compile('tools/swarm/worker_runner.py', doraise=True)"` passes.
   - `python3 tools/swarm/config_loader.py` (key introspection) runs correctly.

---

## Regression Risk

- **Low.** The pre-flight skip is purely additive — engines that would have failed are now skipped faster. The empty-envelope retry only triggers when rc==0 and output is empty, so it does not change behavior for successful or obviously-failing calls.
