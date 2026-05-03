# tools/swarm — Porting guide

Lift-and-shift to another repo. The swarm core is generic; only two
subagents and one prompt header reference this project's paths.

A parallel Kimi swarm is being built independently — if you're adopting the
swarm into a third repo, you can mix and match files between the two.

## File manifest

Authoritative list: [`MANIFEST.txt`](MANIFEST.txt). Summary:

```
tools/swarm/worker_runner.py          REQUIRED   engine adapter
tools/swarm/swarm_dispatch.ps1        REQUIRED   orchestrator (PowerShell)
tools/swarm/comment_poster.ps1        REQUIRED   only-writer, y/N gated
tools/swarm/swarm_log.py              REQUIRED   JSONL call logger
tools/swarm/swarm_stats.py            REQUIRED   stats aggregator
tools/swarm/schema_validate.py        REQUIRED   schema gate
tools/swarm/schema_review.json        REQUIRED   JSON-Schema
tools/swarm/api_consult.py            REQUIRED   direct-API path (deepseek/cerebras/xai/inception/ollama_cloud)
tools/swarm/prompts/pr_review.md      EDIT       PR-review prompt (project ref in line 3)
tools/swarm/prompts/merge_reviews.md  REQUIRED   merge-captain prompt
tools/swarm/prompts/redteam.md        REQUIRED   red-team prompt
tools/swarm/fixtures/good.json        OPTIONAL   schema-valid sample
tools/swarm/fixtures/bad.json         OPTIONAL   schema-invalid sample
tools/swarm/requirements.txt          REQUIRED   pip deps
tools/swarm/swarm.config.example.json OPTIONAL   config template
.claude/agents/pr-reviewer.md         REQUIRED   generic
.claude/agents/fabrication-red-team.md REQUIRED  generic
.claude/agents/merge-captain.md       REQUIRED   generic
.claude/agents/dashboard-contract-reviewer.md  PROJECT-SPECIFIC  drop or rewrite
.claude/agents/quant-performance-auditor.md    PROJECT-SPECIFIC  drop or rewrite
```

## Required env vars

API engines:

| Var | Engine | Notes |
|---|---|---|
| `DEEPSEEK_API` (or `DEEPSEEK_API_KEY`) | deepseek | OpenAI-compatible |
| `CEREBRAS_API` (or `CEREBRAS_API_KEY`) | cerebras | Needs `cerebras-cloud-sdk` pip pkg |
| `X_AI_KEY` (or `XAI_API_KEY` / `X_AI` / `GROK_SUPER`) | xai | Grok 3 latest |
| `INCEPTION_AI_KEY` (or `INCEPTION_API_KEY`) | inception | Use model `mercury-2`; `mercury` is deprecated |
| `OLLAMA_CLOUD_KEY` | ollama_cloud | **SSH ed25519 key for `ollama push`, NOT a chat token.** Adapter ignores this env and shells out to local `ollama run gpt-oss:120b-cloud <prompt>` instead. |

Optional model overrides: `DEEPSEEK_MODEL`, `CEREBRAS_MODEL`, `XAI_MODEL`,
`INCEPTION_MODEL`, `OLLAMA_CLOUD_MODEL`.

CLI engines authenticate via their own login flow (no env vars required):

- `claude` — `claude /login`
- `gemini` — `gemini auth login`
- `opencode` / `kilo` — OAuth in CLI
- `copilot` — `gh auth login` (and `gh extension install github/gh-copilot`)
- `ollama` — `ollama signin` for cloud-tagged models

## Required CLI tools

On `PATH` (Windows: prefer `%APPDATA%/npm/<name>.cmd` shims; the worker
auto-resolves there first):

```
claude     gemini     opencode    kilo    copilot    ollama    gh
python>=3.10    pwsh>=7
```

Plus `git` for the prompts that grep history.

## Path edits needed

Hardcoded project references that should be reviewed when porting:

1. [`tools/swarm/prompts/pr_review.md`](prompts/pr_review.md) line 3:
   ```
   Repository: eltonaguiar/findtorontoevents_antigravity.ca
   ```
   Replace with the new `<owner>/<repo>` slug.

2. [`tools/swarm/prompts/pr_review.md`](prompts/pr_review.md) lines 14–18:
   project-specific evidence anchors (`audit_dashboard/template.html`,
   `audit_dashboard/hc_filter.js`, `audit_dashboard/data/dashboard_data.json`,
   `audit_trail/dashboard_generator.py`, `audit_trail/quality_gates.py`).
   Replace with your project's high-risk file list, or delete the section if
   your repo does not have a payload-contract / dashboard concern.

3. [`.claude/agents/dashboard-contract-reviewer.md`](../../.claude/agents/dashboard-contract-reviewer.md):
   entire body is project-specific (audit_dashboard / audit_trail). Either
   delete or rewrite for your contract surface.

4. [`.claude/agents/quant-performance-auditor.md`](../../.claude/agents/quant-performance-auditor.md):
   entire body is project-specific (PF/WR/MDD charter, `dashboard_data.json`,
   `reports/hedge_fund_performance_review_*.md`). Either delete or replace
   with your domain auditor.

Generic / portable as-is:

- [`worker_runner.py`](worker_runner.py), [`swarm_dispatch.ps1`](swarm_dispatch.ps1),
  [`comment_poster.ps1`](comment_poster.ps1), [`swarm_log.py`](swarm_log.py),
  [`swarm_stats.py`](swarm_stats.py), [`schema_validate.py`](schema_validate.py),
  [`api_consult.py`](api_consult.py), [`schema_review.json`](schema_review.json).
- [`prompts/merge_reviews.md`](prompts/merge_reviews.md), [`prompts/redteam.md`](prompts/redteam.md).
- [`.claude/agents/pr-reviewer.md`](../../.claude/agents/pr-reviewer.md),
  [`.claude/agents/fabrication-red-team.md`](../../.claude/agents/fabrication-red-team.md),
  [`.claude/agents/merge-captain.md`](../../.claude/agents/merge-captain.md).

## 5-step adoption guide

1. Copy the file manifest above into the target repo, preserving paths.
2. `pip install -r tools/swarm/requirements.txt` (and install the CLI tools
   listed above, login per-engine).
3. Edit [`prompts/pr_review.md`](prompts/pr_review.md) line 3 and the
   project-specific evidence anchor section.
4. Decide whether to keep, rewrite, or delete the two project-specific
   subagents (`dashboard-contract-reviewer`, `quant-performance-auditor`).
5. Smoke test:
   ```
   pwsh tools/swarm/swarm_dispatch.ps1 -Prs 1 -Engines claude,deepseek -SkipMerge -SkipRedteam
   python tools/swarm/swarm_stats.py
   ```
   Expect `ok=true` and a non-empty `pr_1.<engine>.json` per worker.

## Config template

[`swarm.config.example.json`](swarm.config.example.json) holds the
project-tunable knobs (engine list, default model per engine, max-parallel,
prompt paths). The dispatcher does not read it directly today — copy
relevant values into your `swarm_dispatch.ps1` defaults or a wrapper
script. Treat the config as the source of truth for human reviewers; the
runtime is currently driven by CLI args.

## Known portability gaps

- PowerShell-only orchestrator. A bash port of `swarm_dispatch.ps1` and
  `comment_poster.ps1` is straightforward (`xargs -P` + `gh pr comment`)
  but not yet written.
- Windows-specific CLI resolution in `worker_runner._resolve_cli`
  (`%APPDATA%/npm/<name>.cmd`). On macOS/Linux the fallback to bare
  `<name>` on PATH works fine; the npm-shim probe is harmless.
- `swarm_runs/` location is hardcoded relative to repo root via
  `Path(__file__).resolve().parents[2]`. If you nest `tools/swarm/` deeper,
  adjust `REPO = ...parents[N]` in `worker_runner.py`, `swarm_log.py`,
  `swarm_stats.py`, `schema_validate.py`.
- The `pr_review.md` prompt currently bakes in
  `eltonaguiar/findtorontoevents_antigravity.ca` on line 3 — verify after
  porting.
