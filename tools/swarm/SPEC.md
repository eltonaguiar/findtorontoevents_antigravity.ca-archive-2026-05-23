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
     - **opencode / kilo**: prompt MUST be piped on stdin (`stdin_data=prompt`),
       NOT passed as `-p` or positional arg. Windows arg-quoting truncates
       multi-line input past the first newline, so a 6.8 KB asset-class
       brief was silently clipped to 1.2 KB on 2026-05-03 before this fix.
       Adapter command: `<bin> run [--model <m>]` with prompt on stdin.
       **Model caveat:** opencode's default model (groq llama-4-scout) raises
       `Failed to call a function. Please adjust your prompt.` on long briefs
       (>~5 KB) — the CLI returns rc=0 but emits 0 bytes. Long-prompt swarm
       runs MUST pass a more capable model, e.g.
       `--model github-copilot/claude-haiku-4.5` or
       `github-copilot/claude-sonnet-4.6`. Verified 2026-05-03: 29 KB
       coherent response with claude-haiku-4.5 on the same 6.8 KB brief.
     - **claude / gemini / copilot**: short single-line prompts work via
       `-p`; long prompts could hit the same Windows quoting issue if ever
       exercised — mitigation today is that those CLIs accept stdin too.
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
python tools/swarm/session_manager.py list [--engine X] [--since-hours 24] [--json]
python tools/swarm/session_manager.py show <session_id>
python tools/swarm/session_manager.py expire [--hours 72]
```

`list --json` emits a JSON array (utf-8 stdout) with `metadata_json` parsed
into a dict; consumed by `swarm_dispatch.ps1 -AutoResume` to map sessions
back to PRs without a per-row `show` round-trip.

`expire` flips `status='active' → 'expired'` for sessions whose
`last_used_utc` is older than `--hours` (default 72). Run as a cron/janitor
to keep the DB lean — schedule
[`swarm_janitor.py`](swarm_janitor.py) via cron / GHA if the DB grows past
~10 MB:

```
python tools/swarm/swarm_janitor.py --hours 72 --vacuum
# Expired 3 session(s) older than 72h. Reclaimed 12 KB.
```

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

## Engine adapter matrix

Single source of truth for which engines exist, how they're authed, how
the worker invokes them, and what to watch out for. Keep this in sync
with [`worker_runner.py`](worker_runner.py)'s dispatch table and
[`safety.py::ENGINE_REQUIRED_KEYS`](safety.py).

| Engine | Kind | Auth | Worker invocation | Caveats |
|---|---|---|---|---|
| `claude` | CLI | Anthropic OAuth | `claude -p <prompt> --output-format json --max-turns 12 --permission-mode default --allowedTools ... --disallowedTools ...` | Read-only allow/deny lists from [`safety.py`](safety.py); supports `--session-id`/`--resume` for native resume. |
| `gemini` | CLI | Google OAuth | `gemini -p <prompt> --approval-mode plan [-m <model>]` | `--json-strict` prepends a strict-JSON preamble (gemini ignores in-prompt contracts). |
| `opencode` | CLI | OAuth | `opencode run [--model <m>]` (prompt via stdin) | Windows arg quoting drops content past first newline; stdin is mandatory. |
| `kilo` | CLI | OAuth | `kilo run [--model <m>]` (prompt via stdin) | Same code path / same caveats as opencode. |
| `copilot` | CLI | `gh auth` + `gh extension install github/gh-copilot` | `copilot -p <prompt>` | Wraps replies with `●`/`✗` tool-call markup; [`output_parsers.parse_copilot`](output_parsers.py) strips before JSON extraction. |
| `freebuff` | PTY | OAuth | `python pty_driver.py --cli freebuff --mode {single|fileref}` (auto-selected on prompt size) | TUI input clamps at ~512–1024 B; > 800 B auto-switches to `fileref` (write to temp file, ask model to `Read`). Free-tier MiniMax may refuse `Read`; `chunked` is reserved manual fallback. See [`SWARM_DESIGN_NOTES.md`](SWARM_DESIGN_NOTES.md). |
| `deepseek` | API | `DEEPSEEK_API` | `python api_consult.py --provider deepseek -` | OpenAI-compatible `/chat/completions`; default model `deepseek-chat`. |
| `cerebras` | API | `CEREBRAS_API` | `python api_consult.py --provider cerebras -` | Uses `cerebras-cloud-sdk` Python client; `max_completion_tokens` not `max_tokens`. |
| `xai` | API | `X_AI_KEY` (or `XAI_API_KEY` / `X_AI` / `GROK_SUPER`) | `python api_consult.py --provider xai -` | Default model `grok-3-latest`. |
| `inception` | API | `INCEPTION_AI_KEY` | `python api_consult.py --provider inception -` | Use `mercury-2`; `mercury` is deprecated and 404s. |
| `ollama_cloud` | API (local CLI shell-out) | `ollama signin` | `python api_consult.py --provider ollama_cloud -` → `ollama run gpt-oss:120b-cloud <prompt>` | `OLLAMA_CLOUD_KEY` env is an SSH push key, NOT a chat token. Adapter ignores HTTP and shells out to local CLI, then runs smart-quote / wrap-dup repair to make output JSON-parseable. |
| `codebuff` | n/a | n/a | EXCLUDED | TUI-only and account out of credits. Removed from the engine list. |

## --from-session resume routing

`worker_runner.py --from-session <sid>` reads the session row from
`swarm_runs/_sessions.db` and chooses one of three resume modes based on
the engine:

```
                   --from-session <sid>
                            |
                            v
              +-----------------------------+
              | get_session(sid).engine == ?|
              +--------------+--------------+
                             |
        +--------------------+-----------------+
        |                    |                 |
     claude              API_ENGINES       CLI_ENGINES
   (cli_session_id      (deepseek/cere    (gemini/opencode/
    present?)            xai/inception/    kilo/copilot/
        |                ollama_cloud)     freebuff)
        |                    |                 |
        v                    v                 v
  --resume <cli_sid>    JSONL replay:      MD-context fallback:
  (native CLI            replay_messages   render_md_context()
   resume; cheapest)     -> preface.md     -> 4 KB Markdown preamble
                         -> --context-md   -> --context-md
```

- **claude → native** when `sessions.cli_session_id` is set; the worker
  appends `--resume <cli_sid>` to the claude CLI args.
- **API engines → JSONL replay**: full message history (chronological)
  written to a temp `.md` file under
  `swarm_runs/_session_<sid8>_ctx.md` and passed via `--context-md`.
- **CLI engines → MD-context fallback**:
  [`session_manager.render_md_context(sid, max_chars=4000)`](session_manager.py)
  produces a newest-first, budget-greedy preamble.

Cross-engine resume is allowed but logged to stderr; the worker uses the
fallback path and the chain may suffer if the original engine had unique
state.

## Slash command contract

Slash commands live under [`.claude/commands/swarm*.md`](../../.claude/commands/).
Frontmatter (YAML) declares `description` and optional `argument-hint`;
the body is the system prompt the slash interpreter uses to decide what
to run. Hard rules:

1. **Slash commands must NOT write engine outputs themselves.** They run
   the documented Python / PowerShell entry point and print stdout
   verbatim. No restating, no summarisation.
2. **Every command that writes a run dir must auto-run `swarm_inspect.py
   --latest`** before returning so the user sees response sizes + suspect
   flags. This is the no-surprise rule (see
   [`swarm.md`](../../.claude/commands/swarm.md) and
   [`swarm-run.md`](../../.claude/commands/swarm-run.md)).
3. **Unknown subcommand falls through to `run`** — i.e.
   `/swarm somefile.md` is interpreted as `/swarm run somefile.md`.
4. **No engine output should be invented.** When the command needs byte
   counts or flags, it MUST call `swarm_inspect.py` — never make them up
   from CLI stdout heuristics.
5. **Read-only.** Slash commands may not run `gh pr comment`,
   `git push`, or any other network write. The PR pipeline's only
   writer is [`comment_poster.ps1`](comment_poster.ps1), which runs
   under interactive `y/N`.

The nine commands map 1:1 to the entry points documented in
[`README.md`](README.md#slash-commands).

## Inspector flag taxonomy

[`swarm_inspect.py`](swarm_inspect.py) walks every `*.json` +
`*.json.raw.txt` pair in a run dir and tags each engine with one or more
flags. Detection rules:

| Flag | Detected by | Action |
|---|---|---|
| `HEALTHY` | `len(raw) >= 1024` | None — engine looks fine. |
| `SHORT` | `200 <= len(raw) < 1024` | Inspect raw before trusting. |
| `TINY` | `0 < len(raw) < 200` | Almost certainly garbage / banner. |
| `ZERO` | `len(raw) == 0` | Process produced no output; rerun with `--debug`. |
| `CREDITS?` | regex `out of credits / insufficient credits / quota exceeded / rate limit / billing required / insufficient balance` | Top up / switch provider. |
| `AUTH?` | regex `40[13] / unauthori[sz]ed / forbidden / invalid api[\s_-]?key / authentication failed` | Re-login / re-issue key. |
| `TUI_ONLY` | freebuff banner regex matches AND `• Thinking` not in raw | Long-prompt path failed; rerun with explicit `--mode chunked`. |
| `PARSE_FAILED` | envelope has `verdict=COMMENT_ONLY` AND `fabrication_risk.level=HIGH` | Worker's stub fallback fired; raw output was non-JSON. |
| `TRUNCATED?` | `raw.rstrip()[-1] not in '}])"`.\n)' ` | Response cut mid-token; check timeout / max-tokens. |

`render_table()` lists every engine with `flags = sus_flag_subset` under
"Suspect engines" so the user can re-run only the bad ones.

A run dir with at least one suspect flag exits the inspector with rc=3
— useful as a CI / GHA gate.

## Output parsers

[`output_parsers.py`](output_parsers.py) cleans engine-specific wrappers
before JSON extraction in [`worker_runner.py`](worker_runner.py).

### Copilot tool-call markup

GitHub Copilot CLI prefixes tool actions with `●` (success) or `✗`
(failure), followed by indented `│` (args) and `└` (result) body lines.
[`parse_copilot`](output_parsers.py) drops every tool-call block and
keeps only the model prose; multiple blank lines collapse to two.

```
●  Read file: foo.py         <- header → drop, arm body skip
  │ args: ...                <- body   → drop
  └ result: ok               <- body   → drop
                             <- blank  → still skipping
The actual answer starts here. <- non-body → resume capture
```

### Claude `--output-format=json` envelope

Claude CLI returns
`{ "result": "<text>", "session_id": "...", ... }` when invoked with
`--output-format=json`. [`parse_claude_envelope`](output_parsers.py)
unwraps `.result` (falling back to `.text` / `.content` / `.message`).
The worker reads `session_id` separately and stores it in
`_swarm_meta.session_id` for the resume path.

Other engines (gemini, opencode, kilo, freebuff, all API engines) pass
through unchanged.
