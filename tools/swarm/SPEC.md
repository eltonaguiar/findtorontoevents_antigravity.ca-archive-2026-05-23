# tools/swarm — Architecture & Data Contracts

Reference companion to [`README.md`](README.md). Read this before adding a
new engine, changing the JSON shape, or porting to another repo.

## Architecture

```
                       +-------------------------------+
                       |  swarm_dispatch.ps1           |
                       |  (orchestrator / fan-out)     |
                       |   for each (pr x engine):     |
                       |     Start-Job python worker   |
                       +---------------+---------------+
                                       |
              +----------+----------+--+--+----------+----------+
              |          |          |     |          |          |
              v          v          v     v          v          v
         +--------+  +--------+  +-----+  +-----+  +-----+  +-----+
         | claude |  | gemini |  | xai |  |dseek|  | ... |  | ... |    <-- worker_runner.py
         +---+----+  +---+----+  +--+--+  +--+--+  +--+--+  +--+--+
             |           |          |        |        |        |
             |       (CLI shells)   |     (api_consult.py for API engines)
             |           |          |        |        |        |
             v           v          v        v        v        v
         pr_<n>.<engine>.json      +     pr_<n>.<engine>.json.raw.txt
                  |
                  v
         +-------------------------+
         | schema_validate.py      |   per-output gate; non-zero exit => exclude
         | schema_review.json      |
         +-----------+-------------+
                     |
                     v   (valid outputs only)
         +-------------------------+
         | merge-captain pass      |   another worker call, claude opus
         | prompt: merge_reviews   |   input: concatenated valid JSONs
         +-----------+-------------+
                     v
              final_merge_plan.json
                     |
                     v
         +-------------------------+
         | fabrication red-team    |   another worker call, claude opus
         | prompt: redteam.md      |   input: final_merge_plan.json
         +-----------+-------------+
                     v
                redteam.json
                     |
                     v
         +-------------------------+
         | comment_poster.ps1      |   ONLY writer; y/N gate per PR
         | gh pr comment           |
         +-------------------------+

         every worker call -> swarm_log.CallTimer -> swarm_runs/_calls.jsonl
                                                         |
                                                         v
                                                  swarm_stats.py
                                                  (LOW_OK_RATE / ZOMBIE / ERRORING)
```

## Engine adapter contract — `worker_runner.py`

One worker invocation = one engine × one prompt × one output file.

CLI signature (stable):

```
python tools/swarm/worker_runner.py
  --engine     <claude|gemini|opencode|kilo|copilot|deepseek|cerebras|xai|inception|ollama_cloud>
  --prompt-file <path/to/prompt.md>
  --out-file   <swarm_runs/.../pr_<n>.<engine>.json>
  [--pr        <int>]               # interpolated as {{PR_NUMBER}} in prompt
  [--model     <engine-specific>]
  [--session-id <uuid>]             # claude only — start a named session
  [--resume    <uuid>]              # claude only — resume a session
  [--context-md <path>]             # prepend prior context as a preamble
```

Behavior:

1. Read prompt; replace `{{PR_NUMBER}}` if `--pr` given; prepend context if
   any.
2. Dispatch to the engine's adapter function:
   - CLI engines: resolve `<name>.cmd`/`<name>.ps1` from `%APPDATA%/npm`,
     fall back to PATH; run via `subprocess.run(text=True, encoding=utf-8)`.
   - API engines: shell out to `python tools/swarm/api_consult.py --provider
     <name> -` with prompt on stdin.
3. Wrap the call in `CallTimer` so latency / bytes / rc are logged to
   `swarm_runs/_calls.jsonl`.
4. Write raw response to `<out-file>.raw.txt` (always, even on error).
5. Try to extract a JSON object from the raw text (strip code fences,
   bracket-scan as fallback). If extraction fails, synthesize a
   `verdict: "COMMENT_ONLY"` / `confidence: "LOW"` envelope referencing the
   raw sidecar so downstream stages still get schema-valid input.
6. Inject `_swarm_meta = {raw_path, engine, ts, session_id}` and write
   `<out-file>`.
7. Print `<out-file>` on stdout; exit 0 on success.

Exit codes:
- `0` — JSON written (may be the synthesized fallback envelope).
- `2` — unknown engine.
- `4` — subprocess timeout.
- `5` — adapter raised.

## JSON schemas

Worker output JSON (canonical schema:
[`schema_review.json`](schema_review.json)):

```json
{
  "pr": 669,
  "engine": "claude-sonnet",
  "verdict": "MERGE | HOLD | REQUEST_CHANGES | COMMENT_ONLY",
  "confidence": "LOW | MEDIUM | HIGH",
  "summary": "one paragraph",
  "strengths": [
    {"claim": "...", "evidence": "path:line or command output"}
  ],
  "concerns": [
    {
      "severity": "blocking | major | minor | question",
      "claim": "...",
      "evidence": "path:line or command output (REQUIRED for blocking/major)",
      "requested_fix": "..."
    }
  ],
  "commentary_text": "Markdown comment suitable to post on the PR",
  "fabrication_risk": {"level": "LOW | MEDIUM | HIGH", "notes": "..."},
  "_swarm_meta": {
    "raw_path": "swarm_runs/<TS>/pr_669.claude.json.raw.txt",
    "engine": "claude",
    "ts": "20260503T132558Z",
    "session_id": "..."
  }
}
```

Hard rules enforced by [`schema_validate.py`](schema_validate.py):
- `concerns[*].severity == "blocking"` or `"major"` requires non-empty
  `evidence`.
- `strengths[*]` requires non-empty `evidence`.
- Enum fields rejected on typo.

Merge-captain output: see [`prompts/merge_reviews.md`](prompts/merge_reviews.md).
Red-team output: see [`prompts/redteam.md`](prompts/redteam.md).
Fixtures: [`fixtures/good.json`](fixtures/good.json) (schema-valid),
[`fixtures/bad.json`](fixtures/bad.json) (schema-invalid).

## Logging schema — `swarm_runs/_calls.jsonl`

One JSON object per line. Append-only; thread-safe via module-level lock in
[`swarm_log.py`](swarm_log.py).

```json
{
  "ts_utc": "2026-05-03T13:26:34Z",
  "engine": "deepseek",
  "model": "deepseek-chat",
  "pr": 669,
  "prompt_bytes": 6826,
  "output_bytes": 7292,
  "latency_s": 28.95,
  "returncode": 0,
  "ok": true,
  "low_signal": false,
  "error": "",
  "run_dir": "swarm_runs/20260503T132558Z",
  "out_file": "swarm_runs/20260503T132558Z/pr_669.deepseek.json"
}
```

`ok = (returncode == 0 and output_bytes >= 50)`.
`low_signal = (output_bytes < 50 or returncode != 0)`.

`swarm_stats.py` aggregates by engine and raises flags described in
[`README.md`](README.md#logging--stats).

## Prompt template contract

Files in [`prompts/`](prompts/):

- [`pr_review.md`](prompts/pr_review.md) — per-PR review. Uses
  `{{PR_NUMBER}}` token; the worker substitutes via `--pr`. Required clause:
  every claim in `strengths`/`concerns` must be diff-, source-, test-, or
  dashboard-data-backed, OR explicitly `severity: "question"`. The worker
  appends nothing — the prompt is used verbatim.
- [`merge_reviews.md`](prompts/merge_reviews.md) — merge-captain. Concerns
  dropped unless they have evidence OR ≥ 2 corroborating engines.
  Blocking/major without evidence → demoted to `question`.
- [`redteam.md`](prompts/redteam.md) — fabrication red-team. Each concern
  marked `confirmed | refuted | unverified` with `final_severity`.

When you add a new prompt:
1. Use `{{PR_NUMBER}}` only (do not invent more tokens unless you also
   extend `worker_runner._read_prompt`).
2. Demand JSON-only output, no prose / no fences.
3. Anti-hallucination clause: every blocking/major claim must cite
   evidence; speculative claims must use `severity: "question"`.

## Subagent spec — `.claude/agents/*.md`

Claude Code reads these as named subagents (`/agents`, `Task` tool).
Frontmatter is YAML; body is the system prompt.

```yaml
---
name: pr-reviewer
description: <one-line>
tools:
  - Bash         # gh / git / grep
  - Read
  - Grep
  - Glob
model: sonnet | opus
---
<system prompt body>
```

Existing personas:
- [`pr-reviewer.md`](../../.claude/agents/pr-reviewer.md) — read-only PR reviewer; produces `schema_review.json`-shaped output.
- [`fabrication-red-team.md`](../../.claude/agents/fabrication-red-team.md) — refutes claims; opus.
- [`merge-captain.md`](../../.claude/agents/merge-captain.md) — consolidates engines; opus, Read-only.
- [`dashboard-contract-reviewer.md`](../../.claude/agents/dashboard-contract-reviewer.md) — frontend / backend payload-key contract checker (project-specific).
- [`quant-performance-auditor.md`](../../.claude/agents/quant-performance-auditor.md) — enforces charter tier floors against `audit_dashboard/data/dashboard_data.json` (project-specific).

The last two reference project-specific paths and are intentionally
non-portable — see [`PORTING.md`](PORTING.md) for swap targets.

## Permission model

Read-only by default everywhere except [`comment_poster.ps1`](comment_poster.ps1).

`worker_runner.py` (claude path) hardcodes:

- Allowed: `Bash(gh pr view:*)`, `Bash(gh pr diff:*)`, `Bash(gh pr checks:*)`,
  `Bash(git diff:*)`, `Bash(git log:*)`, `Bash(grep:*)`, `Bash(rg:*)`,
  `Read`, `Grep`, `Glob`.
- Disallowed: `Edit`, `Bash(git push:*)`, `Bash(gh pr merge:*)`,
  `Bash(gh pr comment:*)`, `Bash(gh pr review:*)`, `Bash(gh pr edit:*)`.

Other CLIs (gemini/opencode/kilo/copilot) inherit their own user defaults;
they do not get an allowlist baked in by the worker — keep their config
read-only.

`comment_poster.ps1` is the only process that runs `gh pr comment`. It
prints the synthesized body, prompts `y/N` per PR, writes the body to a
temp file, calls `gh pr comment <pr> --body-file <tmp>`, and removes the
temp file in `finally`. `-DryRun` skips the prompt and the post.

## Session Manager

[`session_manager.py`](session_manager.py) is an opt-in sqlite sidecar at
`swarm_runs/_sessions.db` that persists a (session_id × engine × prompt ×
message-log) record per worker invocation. It is **not** auto-enabled; pass
`--persist-sessions` to [`swarm_run.py`](swarm_run.py) to turn it on.

### Schema

```sql
CREATE TABLE sessions (
  session_id TEXT PRIMARY KEY,
  engine TEXT NOT NULL,
  model TEXT,
  created_utc TEXT NOT NULL,           -- "YYYY-MM-DDTHH:MM:SSZ"
  last_used_utc TEXT NOT NULL,
  prompt_bytes INTEGER,
  prompt_sha256 TEXT,
  cli_session_id TEXT,                 -- engine-native id if any (claude, etc.)
  status TEXT,                         -- active | done | error | expired
  metadata_json TEXT
);
CREATE TABLE messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL REFERENCES sessions(session_id),
  ts_utc TEXT NOT NULL,
  role TEXT NOT NULL,                  -- user | assistant | system | tool
  content TEXT NOT NULL,
  output_bytes INTEGER DEFAULT 0,
  latency_s REAL DEFAULT 0.0
);
CREATE INDEX idx_engine_status ON sessions(engine, status);
CREATE INDEX idx_session_msgs   ON messages(session_id, id);
```

WAL is enabled (`PRAGMA journal_mode=WAL`) so concurrent fan-out workers can
write without contention. Tables are created lazily on first call —
`init_db()` is idempotent.

### Three follow-up modes

The session is the source-of-truth for the next turn. Three resume paths,
in priority order:

1. **Native CLI session id** — when an engine returns a real session
   handle (today: `claude` via `--resume`, recorded under
   `_swarm_meta.session_id` by [`worker_runner.py`](worker_runner.py) and
   copied into `sessions.cli_session_id` post-run), pass it back via
   `worker_runner --resume <cli_session_id>`. Cheapest, highest fidelity.

2. **JSONL replay** (stateless API engines) — call
   `replay_messages(session_id)` to get
   `[{"role": "user|assistant", "content": "..."}, ...]` in chronological
   order. Suitable as the `messages=[...]` argument to OpenAI-shaped APIs
   (deepseek/cerebras/xai/inception). Use this for any engine without a
   native session id.

3. **MD-context fallback** — `render_md_context(session_id, max_chars=4000)`
   compresses prior messages into a Markdown preamble (newest-first
   budget-greedy with per-block soft cap). Pipe its output into a temp file
   and pass `worker_runner --context-md <path>` for engines that have
   neither session id nor `messages=` support (CLI engines without resume).

### Ops CLI

```
python tools/swarm/session_manager.py list [--engine X] [--since-hours 24]
python tools/swarm/session_manager.py show <session_id>
python tools/swarm/session_manager.py expire [--hours 72]
```

`expire` flips `status='active' → 'expired'` for sessions whose
`last_used_utc` is older than `--hours` (default 72). Run as a cron/janitor
to keep the DB lean.

### YAML config

[`swarm_run.py`](swarm_run.py) accepts a `--config <path>.yaml` alternative
to `--prompt-file`/`--engines`. Loaded via
[`config_loader.load_config()`](config_loader.py) so `${VAR}` /
`${VAR:-default}` substitution works; `${TS}` is also resolved to the
current UTC stamp. Examples in
[`examples/asset_class_audit.yaml`](examples/asset_class_audit.yaml) and
[`examples/multi_model_qa.yaml`](examples/multi_model_qa.yaml).

## Resuming a fan-out (`--from-session-by-engine`)

[`swarm_run.py`](swarm_run.py) supports resuming specific engines from a
prior session while keeping the rest fresh. Two ways to drive it:

1. **CLI flag** — comma-separated `ENGINE=SESSION_ID` pairs:

   ```
   python tools/swarm/swarm_run.py --prompt-file q2.md --engines deepseek,xai \
       --from-session-by-engine deepseek=a3ca27a7-8aad-4e4b-a1cb-a45cf623bd63
   # deepseek resumes; xai starts fresh.
   ```

2. **YAML field** per engine:

   ```yaml
   engines:
     - name: deepseek
       from_session: a3ca27a7-8aad-4e4b-a1cb-a45cf623bd63
     - name: xai
   ```

Behaviour:

- For each `(engine, session_id)` pair, the worker subprocess is invoked
  with `--from-session <session_id>`, which auto-routes via the three
  follow-up modes documented in *Session Manager* above (claude native
  resume / API JSONL replay / MD-context fallback).
- Resumed engines auto-set `--persist-session` so the chain can keep
  growing on the same `session_id`. Fresh engines (not in the map) only
  pre-allocate a new session if `--persist-sessions` is also passed.
- The CLI map wins over the YAML field on conflict.
- Stale map entries (engine not in the run) print a warning and are
  ignored.
- The resume map is recorded in `<out-dir>/_summary.json` under
  `from_session_by_engine`.

## Multi-turn followup ([`swarm_followup.py`](swarm_followup.py))

Where [`swarm_run.py`](swarm_run.py) is a parallel **fan-out** (one prompt
across N engines), [`swarm_followup.py`](swarm_followup.py) is a sequential
**chain** (one engine, N turns, each building on the prior turn's session).
Use it for priming -> analysis -> critique -> final flows where you want a
single engine to refine its own work.

### YAML shape

```yaml
name: forex-deep-dive
engine: deepseek                  # single engine for the whole chain
model: deepseek-chat              # optional
out_dir: swarm_runs/followup_${TS}
pr: 669                           # optional, applied to every turn
json_strict: false                # optional fleet default
turns:
  - name: priming
    prompt_file: prompts/forex_priming.md
  - name: analysis
    prompt: |
      Now analyze the FOREX class against the data you just summarised.
  - name: critique
    prompt: |
      Critique your own analysis. What's the weakest claim?
  - name: final
    prompt: |
      Final JSON answer per the original contract.
    capture_to: final.json     # optional — copies turn output to a stable name
```

A turn must specify exactly **one** of `prompt:` (inline) or
`prompt_file:` (path). Inline prompts get written to a sidecar
(`<out_dir>/_turn_<N>_<name>_prompt.md`) so the worker — which only reads
`--prompt-file` — can consume them.

### Session chaining

Turn 1 starts a fresh session (worker auto-persists because the chain
runner always passes `--persist-session`). After each turn, the runner
reads the worker's output `_swarm_meta.session_id_db` and passes that as
`--from-session` to the next turn. The shared session id surfaces in
`<out_dir>/_chain_summary.json` as `chain_session_id`.

If a turn fails to persist a session id (e.g. worker crashed), the chain
stops with a clear stderr message rather than silently re-priming on a
missing context.

### Outputs

Under `out_dir`:

- `turn_<N>_<name>.json` + `turn_<N>_<name>.json.raw.txt` — per turn.
- `_turn_<N>_<name>_prompt.md` — only for turns that used inline `prompt:`.
- `<capture_to>` — optional alias copies (e.g. `final.json`).
- `_chain_summary.json` — `{engine, model, out_dir, chain_session_id,
  turns: [...], ok_count, total}`.

### CLI

```
python tools/swarm/swarm_followup.py --config tools/swarm/examples/forex_deep_dive.yaml
```

See [`examples/forex_deep_dive.yaml`](examples/forex_deep_dive.yaml) for a
real 4-turn chain that re-uses the asset-class audit briefing.
