# tools/swarm — Changelog

Per-day commit log of swarm-related changes. Format: [Keep a
Changelog](https://keepachangelog.com/en/1.1.0/) + commit SHA prefixes.

## 2026-05-03

Initial swarm shipment. Nine commits; chronological order below.

### Added

- **09:57 [`fb9ee89`](../../.git)** — Kimi-style local agent swarm + asset-class consultation.
  - New: [`worker_runner.py`](worker_runner.py),
    [`swarm_dispatch.ps1`](swarm_dispatch.ps1),
    [`comment_poster.ps1`](comment_poster.ps1),
    [`swarm_log.py`](swarm_log.py), [`swarm_stats.py`](swarm_stats.py),
    [`schema_validate.py`](schema_validate.py),
    [`schema_review.json`](schema_review.json),
    [`api_consult.py`](api_consult.py),
    [`README.md`](README.md), [`SPEC.md`](SPEC.md),
    [`PORTING.md`](PORTING.md), [`MANIFEST.txt`](MANIFEST.txt),
    [`requirements.txt`](requirements.txt),
    [`swarm.config.example.json`](swarm.config.example.json).
  - Prompts: [`prompts/pr_review.md`](prompts/pr_review.md),
    [`prompts/merge_reviews.md`](prompts/merge_reviews.md),
    [`prompts/redteam.md`](prompts/redteam.md).
  - Personas: [`agent_personas/INDEX.md`](agent_personas/INDEX.md) +
    six asset-class specialists (bond / commodity / crypto / equity /
    etf / forex).
  - Subagents: [`.claude/agents/pr-reviewer.md`](../../.claude/agents/pr-reviewer.md),
    [`fabrication-red-team.md`](../../.claude/agents/fabrication-red-team.md),
    [`merge-captain.md`](../../.claude/agents/merge-captain.md),
    [`dashboard-contract-reviewer.md`](../../.claude/agents/dashboard-contract-reviewer.md),
    [`quant-performance-auditor.md`](../../.claude/agents/quant-performance-auditor.md).
  - Fixtures: [`fixtures/good.json`](fixtures/good.json),
    [`fixtures/bad.json`](fixtures/bad.json).

- **10:28 [`b874437`](../../.git)** — `pty_driver` for TUI engines + 9-engine signs-of-life + Kimi merge plan.
  - New: [`pty_driver.py`](pty_driver.py) (ConPTY/pyte driver for
    freebuff TUI; ANSI / DCS / OSC strip; pyte-rendered display +
    history).
  - New: [`swarm_runs/KIMI_VS_OURS_MERGE_PLAN.md`](../../swarm_runs/KIMI_VS_OURS_MERGE_PLAN.md).

- **10:44 [`7f31763`](../../.git)** — freebuff via ConPTY + pyte renderer; `config_loader` env-var subst.
  - New: [`config_loader.py`](config_loader.py)
    (`load_dotenv`, `interpolate`, `load_config`,
    `resolve_engine_key`).
  - Update: [`pty_driver.py`](pty_driver.py) — pyte renderer + abort
    detection; +338/-106 lines.
  - Update: [`worker_runner.py`](worker_runner.py) — `--context-md`
    flag + freebuff PTY dispatch.

- **10:50 [`8490352`](../../.git)** — centralised safety + copilot output parser (Kimi merge #2).
  - New: [`safety.py`](safety.py)
    (`isolated_env`, `READ_ONLY_ALLOWED`, `READ_ONLY_DISALLOWED`,
    `post_run_git_check`, `claude_readonly_args`).
  - New: [`output_parsers.py`](output_parsers.py)
    (`parse_copilot`, `parse_claude_envelope`, `parse_engine_output`).
  - Update: [`worker_runner.py`](worker_runner.py) — wire
    `parse_engine_output` post-call; isolated env on API consults.

- **10:54 [`29e6299`](../../.git)** — `swarm_run.py` fan-out + Gemini JSON-strict wrapper.
  - New: [`swarm_run.py`](swarm_run.py) — one-shot parallel fan-out;
    flag mode (CLI engines) + JSONL summary.
  - Update: [`worker_runner.py`](worker_runner.py) — `--json-strict`
    flag; gemini wraps prompt with strict-JSON preamble when set.

- **11:12 [`a7a8338`](../../.git)** — YAML config + sqlite session sidecar + freebuff long-prompt modes.
  - New: [`session_manager.py`](session_manager.py) — sqlite sidecar
    at `swarm_runs/_sessions.db` (sessions + messages tables, WAL,
    `new_session`, `record_message`, `update_session`,
    `replay_messages`, `render_md_context`, expire / list / show
    CLI).
  - New: [`examples/asset_class_audit.yaml`](examples/asset_class_audit.yaml),
    [`examples/multi_model_qa.yaml`](examples/multi_model_qa.yaml).
  - New: [`SWARM_DESIGN_NOTES.md`](SWARM_DESIGN_NOTES.md) (freebuff
    long-prompt strategy: single / fileref / chunked).
  - New: [`_freebuff_test_ladder.py`](_freebuff_test_ladder.py)
    (empirical buffer probes, runs 1-4).
  - Update: [`pty_driver.py`](pty_driver.py) — three modes
    (`single` / `fileref` / `chunked`); auto-select on size.
  - Update: [`swarm_run.py`](swarm_run.py) — YAML config support
    (`--config`, `${VAR}` / `${TS}`); `--persist-sessions`
    pre-allocates one session per engine.
  - Update: [`worker_runner.py`](worker_runner.py) +
    [`requirements.txt`](requirements.txt) (pyyaml).
  - Update: [`SPEC.md`](SPEC.md) — Session Manager section.

- **11:18 [`674078a`](../../.git)** — `worker_runner --from-session` resume + answer-fallback capture.
  - Update: [`worker_runner.py`](worker_runner.py) — `--from-session`
    auto-routes (claude native / API JSONL replay / MD-context
    fallback); `--persist-session` records turn.
  - Update: [`swarm_run.py`](swarm_run.py) — answer fallback on
    session-record (commentary_text / summary / answer / content /
    text → fall back to `.raw.txt`).

- **11:39 [`411f801`](../../.git)** — slash commands + inspector + multi-turn chain + PR resume.
  - New: nine slash commands under
    [`.claude/commands/swarm*.md`](../../.claude/commands/) — `swarm`,
    `swarm-help`, `swarm-run`, `swarm-followup`, `swarm-inspect`,
    `swarm-stats`, `swarm-sessions`, `swarm-engines`, `swarm-resume`.
  - New: [`swarm_inspect.py`](swarm_inspect.py) — per-run audit
    (HEALTHY / TINY / ZERO / SHORT / CREDITS? / AUTH? / TUI_ONLY /
    PARSE_FAILED / TRUNCATED?).
  - New: [`swarm_followup.py`](swarm_followup.py) — multi-turn chain
    runner.
  - New: [`examples/forex_deep_dive.yaml`](examples/forex_deep_dive.yaml)
    (4-turn priming → analysis → critique → final chain).
  - Update: [`swarm_dispatch.ps1`](swarm_dispatch.ps1) —
    `-FromSessionsByPr`, `-PersistSessions`, `-AutoResume` (scans
    `_sessions.db` via `session_manager.py list --json`).
  - Update: [`swarm_run.py`](swarm_run.py) —
    `--from-session-by-engine` (resume subset, fresh rest).
  - Update: [`SPEC.md`](SPEC.md) — multi-turn followup + resume
    routing sections.

### Documentation

- **11:41 [`c04dfa7`](../../.git)** — asset-class CONSENSUS_v2 (5-engine
  refresh, 22 KB). Live consensus output at
  `swarm_runs/20260503T132558Z/`.

### Engine status (end-of-day)

- LIVE (9): `deepseek`, `xai`, `gemini`, `kilo`, `copilot`, `opencode`,
  `cerebras`, `inception`, `ollama_cloud`.
- PTY (verified PONG, fileref auto-selected on > 800 B prompts):
  `freebuff`.
- EXCLUDED: `codebuff` (TUI-only + out of credits).

### Known issues

- `freebuff` `fileref` mode depends on the free-tier MiniMax model
  invoking its built-in `Read` tool. If declined, the driver returns
  a refusal text; manual `--mode chunked` retry is the documented
  fallback (no auto-retry — would burn quota).
- The PowerShell orchestrator + comment poster have no POSIX bash port
  yet; Python drivers ([`swarm_run.py`](swarm_run.py),
  [`swarm_followup.py`](swarm_followup.py)) are cross-platform.
- [`pty_driver.py`](pty_driver.py) is Windows-only (pywinpty). macOS /
  Linux need a pty-fork backend (not yet written).
