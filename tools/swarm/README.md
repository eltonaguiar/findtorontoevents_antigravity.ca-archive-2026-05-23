# tools/swarm — Local AI agent swarm

Kimi-style multi-engine reviewer / research swarm, driven by Claude Code. One
prompt fans out across CLIs and direct-API consultants in parallel; results
are schema-validated, merged, red-teamed, and (optionally) posted to GitHub.

A parallel implementation is also being built by the Kimi swarm; this is the
Claude-Code-driven counterpart. Either can drive the same engines and prompt
templates.

Read-only by default. Only [`comment_poster.ps1`](comment_poster.ps1) has GH
write access, and it gates each PR behind interactive `y/N`.

## What this is

- Fan out one prompt × N engines × M PRs in parallel via PowerShell jobs.
- Each worker call is timed and append-logged to `swarm_runs/_calls.jsonl`.
- Outputs are JSON-schema validated against [`schema_review.json`](schema_review.json).
- A merge-captain pass consolidates, a fabrication red-team pass refutes
  unsupported claims, then a human gate posts comments.

Build context: [`swarm_runs/SESSION_SUMMARY.md`](../../swarm_runs/SESSION_SUMMARY.md).

## Quickstart

PR review (3 engines, 3 PRs):

```
pwsh tools/swarm/swarm_dispatch.ps1 -Prs 669,676,665 -Engines claude,gemini,deepseek
pwsh tools/swarm/comment_poster.ps1 -RunDir swarm_runs/<TS> -DryRun
```

Asset-class / methodology research (no PR — fan a custom briefing across all
live engines):

```
pwsh tools/swarm/swarm_dispatch.ps1 -Prs 0 -SkipMerge -SkipRedteam `
  -PromptFile swarm_runs/briefing_asset_class_audit.md `
  -Engines deepseek,xai,gemini,cerebras,inception,ollama_cloud
```

Custom prompt, single engine:

```
python tools/swarm/worker_runner.py --engine xai --pr 0 `
  --prompt-file path/to/prompt.md `
  --out-file swarm_runs/adhoc/out.xai.json
```

Stats / health check:

```
python tools/swarm/swarm_stats.py
python tools/swarm/swarm_stats.py --since 2026-05-03 --json
```

## Engine support matrix

Verified live against a 6.8 KB briefing on 2026-05-03 (see
[`swarm_runs/SESSION_SUMMARY.md`](../../swarm_runs/SESSION_SUMMARY.md)).

| Engine | Auth | Headless | Status | Caveats |
|---|---|---|---|---|
| `claude` | Anthropic OAuth (CLI login) | yes | LIVE | Worker uses read-only tool allowlist; resume/session via `--session-id`/`--resume` |
| `gemini` | Google OAuth (CLI login) | yes | LIVE | May ignore strict-JSON contract; tighten prompt or post-parse |
| `opencode` | OAuth (CLI login) | partial | PARTIAL | Windows arg quoting truncates long prompts; worker pipes via stdin |
| `kilo` | OAuth (CLI login) | partial | UNTESTED | Same code path as opencode — assume same caveat |
| `copilot` | GitHub OAuth (`gh auth`) | yes | LIVE | `copilot -p <prompt>` |
| `deepseek` | `DEEPSEEK_API` env | yes | LIVE | OpenAI-compatible; first-try success in probe |
| `cerebras` | `CEREBRAS_API` env | yes | LIVE | Needs `cerebras-cloud-sdk` pip package; uses `max_completion_tokens` |
| `xai` | `X_AI_KEY` env (or `XAI_API_KEY`/`X_AI`/`GROK_SUPER`) | yes | LIVE | Grok 3 latest |
| `inception` | `INCEPTION_AI_KEY` env | yes | LIVE | Use `mercury-2`; `mercury` is deprecated |
| `ollama_cloud` | local `ollama` CLI signed-in | yes | LIVE | `OLLAMA_CLOUD_KEY` is an SSH push key, NOT a chat token; adapter calls `ollama run gpt-oss:120b-cloud <prompt>` |

Excluded:
- `freebuff` — TUI only, no `-p`/positional, can't be driven headless.
- `codebuff` — TUI only and out of credits.

## Logging & stats

Every worker call appends one JSON line to
[`swarm_runs/_calls.jsonl`](../../swarm_runs/_calls.jsonl). Fields:
`ts_utc, engine, model, pr, prompt_bytes, output_bytes, latency_s,
returncode, ok, low_signal, error, run_dir, out_file`.

`low_signal` flips true if `output_bytes < 50` or `returncode != 0`. Stats
aggregator (`swarm_stats.py`) raises flags per engine:

- `LOW_OK_RATE` — ok rate < 50% over ≥ 2 calls.
- `ZOMBIE_OUTPUT` — low_signal rate ≥ 50% over ≥ 2 calls.
- `ERRORING` — error rate ≥ 50%.
- `UNUSED` — engine never logged a call.

This is what caught the Inception wrong-model bug and the Ollama_Cloud
SSH-key-vs-chat-token bug in the build session.

## File layout

```
tools/swarm/
  README.md              <- this file
  SPEC.md                <- architecture + data contracts
  PORTING.md             <- how to lift-and-shift to another repo
  MANIFEST.txt           <- every file the swarm depends on
  requirements.txt       <- minimal Python deps
  swarm.config.example.json

  worker_runner.py       <- engine adapter (one prompt -> one JSON output)
  swarm_dispatch.ps1     <- fan-out: PRs x engines, parallel jobs
  comment_poster.ps1     <- only writer; y/N-gated gh pr comment
  swarm_log.py           <- append-only JSONL call logger
  swarm_stats.py         <- per-engine ok-rate / zombie / latency stats
  schema_validate.py     <- enforces schema_review.json on each output
  schema_review.json     <- JSON-Schema for worker output
  api_consult.py         <- direct-API path for deepseek/cerebras/xai/inception/ollama_cloud
  prompts/
    pr_review.md         <- per-PR reviewer prompt (templated {{PR_NUMBER}})
    redteam.md           <- fabrication red-team prompt
    merge_reviews.md     <- merge-captain prompt
  fixtures/
    good.json            <- schema-valid sample
    bad.json             <- schema-invalid sample
  agent_personas/        <- (planned) asset-class specialist prompts

.claude/agents/
  pr-reviewer.md
  fabrication-red-team.md
  merge-captain.md
  dashboard-contract-reviewer.md
  quant-performance-auditor.md

swarm_runs/              <- per-run output (gitignored except SESSION_SUMMARY.md)
  _calls.jsonl
  <UTC-TS>/pr_<n>.<engine>.json [+ .raw.txt]
  <UTC-TS>/_summary.json
  <UTC-TS>/final_merge_plan.json
  <UTC-TS>/redteam.json
```

## Pointers

- [`SPEC.md`](SPEC.md) — architecture diagram, adapter contract, JSON
  schema, prompt-template contract, subagent frontmatter convention.
- [`PORTING.md`](PORTING.md) — adoption guide for another repo.
- [`swarm.config.example.json`](swarm.config.example.json) — engines /
  models / paths config template.
