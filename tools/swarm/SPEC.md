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
