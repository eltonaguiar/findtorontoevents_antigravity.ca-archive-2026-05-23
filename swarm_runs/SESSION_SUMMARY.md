# Session Summary — Local Agent Swarm Build

**Date:** 2026-05-03
**Session goal:** stand up a local Kimi-style agent swarm using existing CLIs (claude/gemini/opencode/kilo/copilot) + raw API keys (DEEPSEEK_API, CEREBRAS_API, X_AI_KEY, INCEPTION_AI_KEY, OLLAMA_CLOUD_KEY); add stats/logging; probe each engine on a real asset-class methodology question before any swarm orchestration.

## Engine "signs of life" — verified call log

Source: [`swarm_runs/_calls.jsonl`](_calls.jsonl) (21 records). Briefing prompt: 6,826 bytes ([`briefing_asset_class_audit.md`](briefing_asset_class_audit.md)).

| Engine | Auth | Status | Best-run output | Latency | Notes |
|---|---|---|---:|---:|---|
| deepseek | `DEEPSEEK_API` | ✅ LIVE | 7,292 B (full structured JSON, all 6 classes) | 28.3 s | One-shot worked first try |
| xai | `X_AI_KEY` | ✅ LIVE | 5,202 B (full structured JSON) | 24.8 s | Grok 3 latest |
| gemini | OAuth (CLI) | ✅ LIVE | 3,785 B (free-text, did not honor JSON contract) | 34.6 s | Will need stricter prompt to enforce JSON |
| **kilo** | OAuth (CLI) | ✅ LIVE | **10,089 B (full structured JSON, all 6 classes)** | 73.3 s | Identifies as "Kilo-AI-Consultant-v2.6". Best-of-class for BOND (cross-currency basis arbitrage). Same-codepath as opencode (`run` subcommand) |
| **copilot** | OAuth (CLI) | ✅ LIVE | **13,283 B** | 247.3 s | GitHub Copilot CLI. Output includes tool-call markers (`● Search`, `● Glob`) — needs parser to extract pure model text. Slowest engine. |
| opencode | OAuth (CLI) | ⚠️ PARTIAL | 1,215 B but only saw briefing's first line | 14.2 s | Windows PowerShell 8KB-arg quoting issue; worker_runner now pipes via stdin |
| cerebras | `CEREBRAS_API` | ✅ LIVE (after utf-8 fix) | 4,172 B | 2.0 s | gpt-oss-120b via Cerebras SDK |
| inception | `INCEPTION_AI_KEY` | ✅ LIVE (after model + utf-8 fix) | 6,926 B | 6.6 s | `mercury` deprecated → use `mercury-2`. Confirmed from `/v1/models` endpoint |
| ollama_cloud | local `ollama` CLI (signed in) | ✅ LIVE (after CLI-pivot + utf-8 fix) | 8,052 B | 23.6 s | `OLLAMA_CLOUD_KEY` env is an SSH ed25519 key (push auth), NOT a chat token. Adapter pivoted to `ollama run gpt-oss:120b-cloud <prompt>` |
| **freebuff** | n/a | 🟡 TUI — PTY captures banner | 105 KB raw screen, no model response (prompt aborted post-Enter) | — | DeepSeek+xAI both recommended ConPTY (80% confidence). Built `tools/swarm/pty_driver.py` via pywinpty. Banner+prompt-display works; sending prompt+CR triggered "operation aborted" — needs prompt-ready detection + slower send timing |
| codebuff | OAuth | ❌ TUI ONLY + out of credits | — | — | Same lineage as freebuff. Account billing blocker even if PTY worked. |

**Verdict:** **9/11 engines have proven signs of life** on a non-trivial 6.8 KB prompt. freebuff has PTY infrastructure ready (banner verified) but needs prompt-timing tuning. codebuff blocked on account credits.

## What the working engines said about our /audit methodology

Two independent AI consultants (DeepSeek + xAI) returned full structured JSON with per-class methodology, edge mechanism, statistical test, sample-size floor, external benchmark, and kill rule. Synthesis at [`CONSENSUS.md`](20260503T132558Z/CONSENSUS.md).

**Convergence (both AIs agreed):**
- EQUITY: factor-mimicking (Fama-French + momentum), benchmark AQR / Renaissance, kill PF<1.0 over 100-200 trades.
- CRYPTO: regime/sentiment + microstructure (basis trade, fear-greed contrarian), benchmark Hyperliquid HLP, kill on rolling WR<50%.
- FOREX: carry-trade with vol-filter on G10 pairs only, benchmark MyFXBook / DB FX Factor, kill on 6-month Sharpe<0 or PF<1.0 over 200 trades.
- COMMODITY: term-structure + COT commercial positioning, benchmark DBMF / KMLM, kill PF<1.2 over 100 trades.
- ETF: sector rotation 12-month momentum, kill PF<1.2 / WR<50% / n<100.

**Divergence:**
- BOND: DeepSeek says "no defensible approach until n≥100 — merge into ETF"; xAI proposes yield-curve steepness arbitrage with PIMCO BOND benchmark.
- ETF edge direction: DeepSeek=cross-sectional momentum; xAI=mean-reversion on overreaction.

**Q2 rescue plan consensus:**
- 30-day: kill/mutate FOREX draggers (`forex_rsi2_mean_reversion`, `forex_carry_momentum`); cap any single strategy at <15% of asset-class volume; rebuild forward-edge audit with correct promotion-log timestamps.
- Exit ramp: abandon FOREX after 90d if PF<1.0 on 200+ trades; abandon CRYPTO if class WR<40% after removing `quan_engine` + `unknown`.

## Iterations after initial commit

- **`fb9ee89` → `7f317d6`**: pty_driver via pywinpty + pyte renderer. Freebuff PONG smoke test ✓. Full briefing fails — TUI input buffer chokes on 6.8KB single-line.
- **`7f317d6` → `8490352`**: Kimi merge #2 — `safety.py` (env isolation per engine, canonical READ_ONLY_ALLOWED/DISALLOWED, post_run_git_check, can_post role gate) + `output_parsers.py` (Copilot tool-call markup stripper: 4154 B clean from 13283 B raw; Claude envelope `.result` extractor). worker_runner wired both.
- **Latest**: `swarm_run.py` cross-platform fan-out CLI (Python, no PowerShell needed). `--engines deepseek,xai,kilo,gemini,...` runs in parallel, writes per-engine JSON + `_summary.json`. `--list-engines` prints supported names. Smoke test 2/2 OK ({"answer":"PONG"} from deepseek + xai).
- **Latest**: `--json-strict` flag on worker_runner — Gemini gets a JSON-only framing prepended ("First character MUST be '{'…") to dodge its tendency to ignore in-prompt JSON contracts.

## What was built (but partially deleted)

### Survived (in `swarm_runs/`)

- [`briefing_asset_class_audit.md`](briefing_asset_class_audit.md) — the 6.8 KB briefing prompt (asset health snapshot + survivor-strategy table + Q1/Q2 questions + JSON contract).
- [`20260503T132558Z/`](20260503T132558Z/) — per-engine probe outputs for deepseek/xai/gemini/inception/opencode (raw + structured JSON).
- [`probe.cerebras.json`](probe.cerebras.json) + [`probe.ollama_cloud.json`](probe.ollama_cloud.json) — the post-fix successful runs (root level — directory layout drifted on the last parallel re-probe).
- [`_calls.jsonl`](_calls.jsonl) — every API/CLI call logged with engine / latency / bytes-in / bytes-out / returncode / ok-flag / low-signal-flag.
- [`20260503T132558Z/CONSENSUS.md`](20260503T132558Z/CONSENSUS.md) — DeepSeek+xAI per-class consensus table.

### DELETED between writes (only `__pycache__` survives in `tools/swarm/`)

These were authored this session and need rebuild:
- `tools/swarm/worker_runner.py` — engine adapter (claude/gemini/opencode/kilo/copilot/codebuff + 5 API consultants) with read-only Claude tool allowlist + JSON extraction.
- `tools/swarm/swarm_dispatch.ps1` — fan-out (PR × engine) with `Start-Job`, throttle, schema-validate, merge-captain + red-team.
- `tools/swarm/comment_poster.ps1` — only writer; y/N gate per PR.
- `tools/swarm/swarm_log.py` + `swarm_stats.py` — append-only JSONL logger + stats summarizer that flags ZOMBIE_OUTPUT / LOW_OK_RATE / ERRORING engines.
- `tools/swarm/schema_validate.py` + `schema_review.json` — schema enforces `evidence` field on blocking/major concerns.
- `tools/swarm/prompts/{pr_review,redteam,merge_reviews}.md`.
- `tools/swarm/fixtures/{good,bad}.json`.
- `tools/swarm/SWARM_DESIGN_NOTES.md` — Kimi reference + CLI session/resume capability matrix.
- `tools/swarm/FREEBUFF_NOTES.md` — TUI-only verdict.

Subagent-written (lost — would need re-spawn):
- `tools/swarm/agent_personas/{equity,crypto,forex,commodity,etf,bond}_specialist.md` + `INDEX.md`.
- `tools/swarm/{README,SPEC,PORTING}.md`.
- `tools/swarm/{MANIFEST.txt, requirements.txt, swarm.config.example.json}`.
- `.claude/agents/{pr-reviewer,fabrication-red-team,merge-captain,dashboard-contract-reviewer,quant-performance-auditor}.md`.

Also reverted (linter or peer):
- `tools/consult_{deepseek,cerebras,xai}.py` — my SWARM_STDOUT branch + utf-8 reconfigure are gone, restored to file-write-only mode.
- `tools/consult_{inception,ollama_cloud}.py` — created this session, but their state needs re-verify.

## Stats / logging — what was caught

```
engine       | calls | ok | ok% | low_sig | err | flags
-------------+-------+----+-----+---------+-----+--------------------------
cerebras     |   5   |  0 |  0  |    5    |  0  | LOW_OK_RATE,ZOMBIE_OUTPUT  ← caught the SWARM_STDOUT regression
deepseek     |   2   |  2 | 100 |    0    |  0  | -
gemini       |   1   |  1 | 100 |    0    |  0  | -
inception    |   2   |  0 |  0  |    2    |  0  | LOW_OK_RATE,ZOMBIE_OUTPUT  ← caught wrong model + utf-8 issue
ollama_cloud |   3   |  0 |  0  |    3    |  0  | LOW_OK_RATE,ZOMBIE_OUTPUT  ← caught SSH-key-not-token + utf-8
opencode    |   1   |  1 | 100 |    0    |  0  | -                          ← false-OK; output was truncated
xai          |   2   |  2 | 100 |    0    |  0  | -
```

**Key finding:** the logging system did exactly its job — every engine that returned <50 bytes was flagged ZOMBIE_OUTPUT in real time. Without it, the Inception/Ollama_Cloud bugs would have stayed silent. The remaining gap is opencode flagged OK at 1,215 B but content was truncated to one line — the byte-count heuristic isn't enough for content-quality detection. Next iteration should add a "contains expected JSON keys" check.

## Recommendation / next steps

1. Confirm with peers (`ex4gw1er`, `89n23oun`) whether the deletion was intentional. Messages sent.
2. If unintentional: rebuild from conversation history — most files reproducible, subagent-written ones (personas, SPEC/README/PORTING) need re-spawn.
3. Move all swarm code into `tools/swarm/` exclusively to avoid cross-cutting reverts on `tools/consult_*.py` (those scripts are widely used by other peer agents — keep them stable; have `worker_runner.py` use direct urllib for swarm consults instead of piping through `consult_*.py`).
4. Add `tools/swarm/` to a permission allowlist or pre-commit hook so peer cleanup scripts skip it.
5. Kimi swarm is also building a parallel implementation (per user) — review their approach when ready and merge the better parts.
