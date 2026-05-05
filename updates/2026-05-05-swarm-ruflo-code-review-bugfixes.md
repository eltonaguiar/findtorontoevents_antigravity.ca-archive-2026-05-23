# Swarm + RUFLO Code-Review Bug-Fixes (2026-05-05)

## Summary

Double-checked `tools/swarm` and `.ruflo` implementations after freebuff's recent sweep. Found 4 live bugs that survived the previous pass. All are fixed in this PR.

---

## Bug 1 — CRITICAL: `IndexError` on empty `choices` list (`api_consult.py`)

**Files:** `tools/swarm/api_consult.py`  
**Lines:** `call_openai_compat()` line 311, `_call_cerebras_via_http()` line 344

### What was broken
Both functions extracted the assistant message with:

```python
content = data.get("choices", [{}])[0].get("message", {}).get("content", "") or ""
```

The `dict.get("choices", [{}])` default only fires when the key is **missing**. If the API returns an explicit empty list `"choices": []`, the default is ignored and `[0]` raises `IndexError`, crashing the worker subprocess. This is not theoretical — several providers (OpenRouter during failover, Groq under load) have been observed returning `choices: []` with a non-2xx status that gets swallowed by HTTPError handling, or even on rare 200 responses with zero candidates.

### Fix
Use `(data.get("choices") or [{}])[0]` so an empty list falls back to `[{}]` safely.

```python
choices = data.get("choices") or [{}]
content = choices[0].get("message", {}).get("content", "") or ""
```

Same pattern applied to `_call_cerebras_via_http()`.

---

## Bug 2 — HIGH: Per-engine `json_strict: false` silently ignored (`swarm_run.py`)

**File:** `tools/swarm/swarm_run.py`  
**Line:** 642 (inside the dispatch loop)

### What was broken
When a YAML config sets an explicit per-engine override:

```yaml
engines:
  - name: gemini
    json_strict: false   # "I know this engine doesn't need JSON framing"
```

…the dispatcher evaluated:

```python
per_strict = bool(em.get("json_strict")) or fleet_json_strict
```

`bool(False)` → `False`, and `False or True` → `True` when the fleet default (or CLI `--json-strict`) is `True`. So the per-engine explicit `false` was **completely ignored**, forcing JSON-only framing on engines that handle it poorly (e.g., Gemini already has its own wrapper in `worker_runner.py`). This caused inflated `PARSE_FAILED` flags for Gemini runs.

### Fix
Respect the per-engine key when it is present, regardless of boolean value:

```python
per_strict = em.get("json_strict") if "json_strict" in em else fleet_json_strict
```

This mirrors how `per_model` is resolved two lines above.

---

## Bug 3 — MEDIUM: `swarm_followup.py` rejects valid engines

**File:** `tools/swarm/swarm_followup.py`  
**Line:** 70 (`ALL_ENGINES` tuple)

### What was broken
`ALL_ENGINES` only listed 11 engines, while `swarm_run.py` supports 23. Running a multi-turn chain with any of the missing engines (e.g., `agent`, `kimi`, `openclaude`, `codex`, `ollama_local`, `openrouter`, `nous`, `groq`, `huggingface`, `gemini_api`, `github_models`, `pollinations`) resulted in:

```
[swarm-followup] unknown engine 'codex'; supported: (...)
```

There is no technical reason these engines can't participate in follow-up chains — `worker_runner.py` already supports all of them.

### Fix
Expanded `ALL_ENGINES` to match the canonical list in `swarm_run.py`.

---

## Bug 4 — LOW: Session temp files accumulate in `swarm_runs/`

**File:** `tools/swarm/worker_runner.py`  
**Lines:** 1093, 1101 (creation), no cleanup

### What was broken
When `--from-session` is used, the worker writes a temporary markdown context file to:

```
swarm_runs/_session_<sid[:8]>_ctx.md
```

These files are created for both API-replay and MD-context fallback paths, but they are **never deleted**. Over time they accumulate (small, but noisy in `swarm_runs/`).

### Fix
Added cleanup at the end of `main()` before returning. The deletion is guarded by `exists()` and wrapped in `try/except OSError` so a permissions failure doesn't crash a successful run.

---

## Verification

```bash
# Syntax check all modified files
python -c "import ast; [ast.parse(open(f).read()) for f in (
    'tools/swarm/api_consult.py',
    'tools/swarm/swarm_run.py',
    'tools/swarm/swarm_followup.py',
    'tools/swarm/worker_runner.py',
)]"
# → all pass
```

---

## Notes

- `.ruflo/orchestrator.py` YAML-merge bug was **already fixed** on `main` by freebuff (commit range that landed the 2026-05-05 swarm audit follow-up). No action needed.
- `.ruflo/wizard.py` provider/key updates were also already merged. No action needed.
- `worker_runner.py` `_CACHE_LOCK` thread-safety fix was already merged. No action needed.
