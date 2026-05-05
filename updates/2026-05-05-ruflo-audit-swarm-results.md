# Audit Swarm Results — 2026-05-05

## What was tested

Running the audit swarm after pushing fixes to `fix/hardcoded-paths-and-bare-excepts-2026-05-05`.

```
python3 .ruflo/orchestrator.py --swarm audit --tier hybrid
```

## Bugs caught during verification

### Bug: Missing `import threading`

`orchestrator.py` used `threading.Lock()` (for `_TMUX_GLOBAL_LOCK` and `_COMPILE_LOCK`) but `threading` was never imported. Fixed by adding `import threading` at line ~29.

**Symptom:** `NameError: name 'threading' is not defined` at line 811 on first run.

### Bug: Stale model names in YAML agent files

The YAML agent files (`.ruflo/agents/*.yaml`) had `model:` fields that overrode the working `FREE_MODELS` config in orchestrator.py. Since `load_yaml_agents()` merges YAML into AGENTS and `run_hermes_direct()` reads `agent['model']`, the YAML model override was honored — causing 404s:

| File | Old (broken) | New (working) |
|------|-------------|---------------|
| `audit-researcher.yaml` | `google/gemini-2.0-flash-exp:free` | `tencent/hy3-preview:free` |
| `audit-quant.yaml` | `deepseek/deepseek-chat:free` | `nvidia/nemotron-3-nano-30b-a3b:free` |
| `bug-hunter.yaml` | `meta-llama/llama-3.3-70b-instruct:free` | `minimax/minimax-m2.5:free` |
| `strategist.yaml` | `meta-llama/llama-3.3-70b-instruct:free` | `minimax/minimax-m2.5:free` |
| `github-hygiene.yaml` | `meta-llama/llama-3.3-70b-instruct:free` | `nvidia/nemotron-3-super-120b-a12b:free` |
| `integration-tester.yaml` | `deepseek/deepseek-chat:free` | `google/gemini-2.5-flash` |

**Root cause:** Orchestrator's `--model` flag fix means the agent's configured model is actually honored now (previously it was silently ignored). The YAML files had old/stale model names from before the May 2026 model review.

**Lesson:** YAML `model:` fields act as overrides that bypass `FREE_MODELS`. Any stale model name silently overrides the working hardcoded config. Consider stripping `model:` from YAML files entirely so they always inherit from `FREE_MODELS`.

---

## Audit Results

### audit_quant — ✅ Real JSON findings (919 chars)

```json
{
  \"evidence\": {
    \"forward_wr_all_0.5\": true,
    \"asset_class_distribution\": {\"CRYPTO\": 48, \"MEME\": 1, \"UNKNOWN\": 1},
    \"regime_gate_deployment\": \"not_deployed\",
    \"transaction_cost_modeling_present\": false,
    \"inverse_trade_backtest_present\": false
  },
  \"recommended_fixes\": [
    \"Replace hardcoded forward_wr_raw=0.5 with dynamic calc in universal_resolved_picks.py\",
    \"Deploy regime gate from regime_flip_detector.py\",
    \"Develop transaction cost modeling module\",
    \"Implement inverse trade backtest generation in audit_trail/\"
  ]
}
```

### audit_researcher — ⚠️ `unable_to_verify`

Agent couldn't reach MySQL/picks data files from its environment. This is **correct behavior** per its own contract — it was designed to return `unable_to_verify` instead of hallucinating findings when files are inaccessible.

---

## Files changed (this session)

- `.ruflo/orchestrator.py` — added `import threading`
- `.ruflo/agents/audit-researcher.yaml` — model name fix
- `.ruflo/agents/audit-quant.yaml` — model name fix
- `.ruflo/agents/bug-hunter.yaml` — model name fix
- `.ruflo/agents/strategist.yaml` — model name fix
- `.ruflo/agents/github-hygiene.yaml` — model name fix
- `.ruflo/agents/integration-tester.yaml` — model name fix

## Status: VERIFIED ✅

- `audit_quant` produced real, actionable JSON findings
- `audit_researcher` correctly returned `unable_to_verify` (not hallucinated)
- Both agents used the correct models (`tencent/hy3-preview:free`, `nvidia/nemotron-3-nano-30b-a3b:free`)
- No 404 errors on second run
- 49 unique insights compiled to `COMPILED_latest.json`