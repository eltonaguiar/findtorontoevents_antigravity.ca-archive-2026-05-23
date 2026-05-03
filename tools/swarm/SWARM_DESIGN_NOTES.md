# Swarm design notes

Internal engineering notes for the swarm CLI/PTY adapters.

## Freebuff long-prompt strategy

### Finding: TUI input buffer clamps at ~512-1024 chars

freebuff's TUI alt-screen ("Enter a coding task" input box) accepts a
single logical line. Empirically:

- 24-char `Reply PONG` smoke test: 100% reliable (`swarm_runs/probe_excluded/freebuff_v2.raw.txt`, 151 KB capture).
- 6,826-char asset-class brief: fails — driver returns banner-only output (`swarm_runs/probe_excluded/freebuff_brief.json.raw.txt`, 167 B). Symptoms split between (a) TUI silently truncating once buffer overflows and (b) the renderer raising `operation was aborted` mid-send.
- The boundary is somewhere between 512 and 1024 chars depending on render-thread timing; we treat **800 bytes** as the conservative auto-switch threshold.

### Three modes (`--mode` flag on `pty_driver.py`)

| Mode      | When | Trade-offs |
|-----------|------|------------|
| `single`  | prompts <=800 B (default; PONG path). | Lowest overhead; preserves the proven path. Fails silently or aborts on long prompts. |
| `fileref` | prompts >800 B and the model has tool-use. **Auto-selected by `worker_runner.call_pty_engine`.** Writes the prompt to `swarm_runs/_freebuff_in_<UTC>.md` and sends a <=200-char instruction telling freebuff to Read it. | Most reliable for big payloads. Risk: free-tier MiniMax M2.7 may refuse the Read tool ("I can't access local files") — driver detects refusal phrases and emits a `fileref_warning` in meta. Temp file is best-effort deleted (Windows PermissionError swallowed). |
| `chunked` | empirical fallback when fileref refuses. Splits at paragraph boundaries into <=450-char chunks, prefixes each with `PART {n}/{N}: `, paces 1.5 s between chunks, ends with a `FINAL.` trigger. | No tool-use needed. Risk: many round-trips; abort detection on each chunk; model may respond before FINAL. |

### Auto-selection (in `worker_runner.call_pty_engine`)

```
mode = "fileref" if prompt_bytes > 800 else "single"
```

Callers do not need to set `--mode` — `worker_runner` picks. `chunked` is reserved for manual invocation when fileref empirically refuses on a given target model.

### Known limitations / TODO

- `fileref` depends on the freebuff free-tier model invoking its built-in Read tool. If MiniMax declines, the driver returns the refusal text and logs a warning; caller must detect short response and retry with `chunked`. We do **not** auto-fall-through today (would burn quota; explicit retry is safer).
- `chunked` ack-detection is a fixed 3 s sleep, not a marker scan. The TUI does not echo a stable per-chunk ack; the model is requested to reply with a single dot but compliance varies. Pacing is conservative (1.5 s between chunks) instead.
- Pyte-rendered response extractor (`extract_model_response`) is unchanged — handles all three modes.
- `single` mode is byte-identical to pre-mode-flag behavior; PONG smoke test must keep passing as a regression gate.
- Test ladder lives at `tools/swarm/_freebuff_test_ladder.py`; outputs to `swarm_runs/_freebuff_ladder/`.

### File reference for posterity

- Working capture (PONG, single mode): `swarm_runs/probe_excluded/freebuff_v2.raw.txt` (151 KB).
- Failed capture (long brief, single mode pre-fix): `swarm_runs/probe_excluded/freebuff_brief.json.raw.txt` (167 B banner-only).
- Reproducer prompts: `tools/swarm/_freebuff_test_ladder.py --run {1..4}`.

## Known failure modes

### KFM-1: claude CLI rc=1 "command line is too long" on Windows (FIXED 2026-05-03)

- **Symptom**: `call_claude` returns 0 bytes in <1 s with rc=1; stderr contains `"The command line is too long."`.
- **Cause**: `claude.cmd` (npm shim) routes through `cmd.exe` whose line-length cap is ~8191 chars. With `-p <prompt>` plus `--allowedTools` / `--disallowedTools` flag lists, prompts > ~6 KB blow the cap.
- **Fix**: `worker_runner.py::call_claude` switches to stdin pipe when `prompt_bytes > 6000`. ≤ 30 LOC change.
- **Reference**: `swarm_runs/_kilo_debug/SELF_REVIEW_DEBUG.md` (full repro + verification).
- **Hit by**: red-team auto-invoke against `swarm_runs/self_review_20260503T163857Z/_redteam_prompt.md` (12,127 B) at 16:42 UTC; produced 0-byte output and `fabrication_risk:HIGH` fallback envelope.

### KFM-2: kilo CLI rc=0 + 0 bytes (transient backend hiccup)

- **Symptom**: `call_opencode_or_kilo` returns rc=0 with empty stdout after 100-300 s. Same prompt succeeds on retry.
- **Cause**: Unknown — kilo backend appears to drop the response stream silently. Not a quota / auth / content-refusal issue (verified by retry-success).
- **Mitigation**: `worker_runner` already flags `low_signal=true` when output < 50 B. Operator must re-dispatch.
- **TODO** (low priority, ≤ 5 LOC): add a single rc=0+empty retry to `call_opencode_or_kilo` mirroring the `call_api_consultant` retry loop. Not implemented because kilo PONG legitimately returns 5 bytes — distinguishing transient-fail from terse-success requires more nuance than a simple length gate.
- **Reference**: `_calls.jsonl:67` (2026-05-03T16:42:53Z); reproducer in `swarm_runs/_kilo_debug/SELF_REVIEW_DEBUG.md`.
