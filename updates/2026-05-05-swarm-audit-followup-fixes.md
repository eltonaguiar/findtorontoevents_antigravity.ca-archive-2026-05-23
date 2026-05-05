---
title: Swarm + Ruflo audit — 4 follow-up fixes (config-loader source, preflight drift, tmux poll/capture)
date: 2026-05-05
author: claude-opus-4-7
type: fix
---

# Swarm + Ruflo audit (2026-05-05) — 4 follow-up fixes

## Scope

Re-audited `tools/swarm/`, `.ruflo/`, and `swarm_runs/` after the 2026-05-05
provider-wire-in PRs (#819 + commits `dd3a89d` / `8099803`). Cross-checked with
the multi-engine self-review run at `swarm_runs/ruflo-bugs-audit/` (3 engines:
groq + deepseek + kimi, all rc=0). Found **4 real issues**, all fixed.

The earlier RUFLO bug-hunter findings about `audit_trail/mysql_client.py` SQL
injection / connection leaks turned out to be **false positives** when verified
against the live code (parameterised queries everywhere, `_return_conn()` is
called on every happy path). The swarm self-review confirmed this — only the
exception-path leak in `is_healthy()` was real, and a separate thread is
addressing that.

## Issues found in swarm code

### 1. `config_loader.main()` reports the wrong env-var name (cosmetic, misleading)

**File:** `tools/swarm/config_loader.py` (~line 154 before fix)

**Symptom:** `python -m tools.swarm.config_loader` always prints
`from $({envs[0]})` regardless of which env alias the resolver actually used.
For Cerebras the env-name tuple now starts with `CEREBRAS_API_KEY_PAID`, so a
user who only has `CEREBRAS_API_KEY_FREE` set sees:

```
cerebras       OK   from $(CEREBRAS_API_KEY_PAID) csk-X...
```

…even though the value was sourced from `CEREBRAS_API_KEY_FREE`. This silently
hides which credential is actually billing.

**Fix:** Add an opt-in `return_source: bool = False` kwarg to
`resolve_engine_key()` that returns `(value, env_name_used)`. Use it in
`main()` to print the real source.

### 2. Pre-flight skip in `swarm_run.py` duplicated the API-engine list (drift hazard)

**File:** `tools/swarm/swarm_run.py` (~line 532 before fix)

**Symptom:** the 2026-05-05 preflight added a hardcoded
`api_engines = {"deepseek", "cerebras", ...}` set that has to be kept in sync
with `config_loader.ENGINE_KEY_ENVS`, `worker_runner.API_ENGINES`, and
`api_consult.PROVIDERS`. It was already drifted on its first commit:
`pollinations`, `ollama_local` were correctly excluded, but adding any new
provider required two edits in lockstep — a foot-gun.

**Fix:** Drop the hardcoded set. Derive the "needs a key" condition directly
from `ENGINE_KEY_ENVS[eng]` truthiness — non-empty tuple == at least one key
required. Keyless engines (pollinations, ollama_cloud after the linter fix
below, all CLI engines) carry an empty tuple and pass through unchanged.

This makes `ENGINE_KEY_ENVS` the single source of truth for "is this engine
gated by an env key?".

### 3. `ollama_cloud` was being preflight-skipped on machines without `OLLAMA_CLOUD_KEY` (false skip)

**File:** `tools/swarm/config_loader.py::ENGINE_KEY_ENVS["ollama_cloud"]`

**Symptom:** `OLLAMA_CLOUD_KEY` is an SSH push key for `ollama push` /
`ollama pull`, **not** a chat-completions auth token. Cloud chat is gated by
`ollama login` (OAuth-bundled), so the key check never matches and the engine
gets skipped on first call even though the local CLI works fine.

**Fix:** Set `ollama_cloud: ()` (empty tuple) so the new derivation in #2
treats it as keyless. The CLI engine still authenticates correctly via
`ollama login`.

### 4. `run_hermes_tmux` always slept the full timeout + truncated >500-line outputs

**File:** `.ruflo/orchestrator.py::run_hermes_tmux` (~lines 487-495 before fix)

**Symptom A:** `time.sleep(timeout)` — the function unconditionally slept the
full `DEFAULT_TIMEOUT` (300s) regardless of when the agent actually finished.
A 30-second hermes call still blocked for 5 minutes.

**Symptom B:** `tmux capture-pane -t {session} -p -S -500` — only captures
the last 500 lines of pane history. Hermes JSON outputs >500 lines (which
happens routinely for the bug-hunter / strategist agents) get silently
truncated, turning a valid response into an unparseable fragment.

**Fix:**

- **Poll instead of full sleep:** `tmux has-session -t {session}` every 5
  seconds; break out as soon as the session ends. Worst case still bounded by
  `timeout`, but typical case finishes in actual runtime.
- **Bump capture history to `-S -10000`** so the entire JSON body is captured
  even on long agent runs.

## What I checked but did NOT change

- **`api_consult.py::PROVIDERS` vs `safety.py::ENGINE_REQUIRED_KEYS` vs
  `config_loader.py::ENGINE_KEY_ENVS`** — three separate engine-→env mappings
  with different scopes (auth-only vs auth+model+url). I considered unifying
  them but the scope difference is intentional (`isolated_env` needs the
  model/URL extras to pass through; `resolve_engine_key` only cares about
  auth). Documented as a known maintenance note.
- **`worker_runner.API_ENGINES`** — kept as the dispatch list (which engines
  go through `api_consult.py`). Distinct from `ENGINE_KEY_ENVS` (which engines
  need a key); now the preflight logic does not reuse it, removing one
  cross-file dependency.
- **`swarm_runs/_calls.jsonl`** — append-only audit log, ~140K entries, no
  rotation. Janitor job (`swarm_janitor.py`) handles cleanup. Healthy.
- **MySQL false positives from RUFLO bug-hunter** — verified against the live
  file; parameterized queries everywhere, `_return_conn` on happy paths. The
  swarm self-review (`swarm_runs/ruflo-bugs-audit/`) reached the same verdict.

## Verification

```bash
python -c "import ast; [ast.parse(open(f,encoding='utf-8').read()) \
  for f in ['tools/swarm/config_loader.py','tools/swarm/swarm_run.py','.ruflo/orchestrator.py']]"
# OK

python -m tools.swarm.config_loader   # prints actual source env per engine
python tools/swarm/swarm_run.py --list-engines  # unchanged behavior
```

Smoke-test: a swarm run with only `GROQ_KEY` set should now skip
deepseek/xai/cerebras/etc. via the derived check (was: via the hardcoded set,
identical outcome on this run but resilient to future provider additions).

## Files changed

- `tools/swarm/config_loader.py` — `resolve_engine_key()` gains
  `return_source` kwarg; `main()` reports actual env name; `ollama_cloud`
  reclassified as keyless.
- `tools/swarm/swarm_run.py` — pre-flight skip derives from
  `ENGINE_KEY_ENVS` truthiness instead of a duplicated set.
- `.ruflo/orchestrator.py` — `run_hermes_tmux` polls every 5s, captures
  10000-line history.
