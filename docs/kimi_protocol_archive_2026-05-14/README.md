# Kimi Protocol Archive — 2026-05-14

Read-only archive of the original Kimi Code agent's "Backtesting to Live Trading Protocol" deliverable bundle from `C:\Users\zerou\Downloads\Kimi_Agent_Backtesting to Live Trading Protocol\`.

## Why this exists

Kimi shipped 5 GitHub PRs (#1017, #1018, #1019, #1020, #1022) containing this work. Per a 3/3 swarm-consensus review (cerebras / deepseek / xai / kilo / claude) on 2026-05-15, those PRs were **CLOSED unmerged** for:

1. Wire-Up Rule violation (19 new files, 0 importers in production path) per CLAUDE.md
2. Stale gate thresholds (R:R 1.5-2.0 floor, ml_score ≥ 0.90) refuted by `config/hf_quality_gates.json:15` live measurement
3. Kill-without-investigation (BOND elite_score 30→15, cta_commodity_momentum_term ban) skipped `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` + `docs/MUTATION_THREE_AXIS_PROTOCOL.md`
4. Stage-H Gate Ladder violation (#1020 ships OPTIONS while 0 asset classes have hit real-money pilot)
5. PR scope too large to review (~3.4K LOC per PR, mixed asset classes)

Full closure rationale: see PR #1017 closing comment at `https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/1017`. Swarm review artifacts at `swarm_runs/pr-disposition-20260515T020638Z/`.

## What's preserved here

| Path | What | Notes |
|---|---|---|
| `ENHANCEMENTS_PER_ASSET_CLASS.md` | 412-line per-class enhancement doc | Reference material for future smaller wired PRs |
| `PROTOCOL_GATE_TO_MONEY.md` | 982-line 6-Level Gate-to-Money framework | Maps onto the 8-stage Gate Ladder in `reports/expanded_enhancement_plan_2026-05-14.md` |
| `plan.md` | 40-line meta plan | The original Kimi-session execution outline |
| `pr_packages/pr1_core/` | 6 Python files | Real-money state machine + outcome resolver v2 + kill-switch + position sizer + daily edge report + tests |
| `pr_packages/pr2_crypto/` | 6 Python files | CRYPTO mutations + funding-arb + signal-quality ML + MEME-coin manager + tests |
| `pr_packages/pr3_equity_forex_bond/` | 5 Python files | EQUITY factor sleeves + FOREX carry + BOND yield-curve + gates |
| `pr_packages/pr4_commodity_futures_options/` | 6 Python files | COMMODITY triple-screen + FUTURES accumulation + OPTIONS defined-risk + CEF NAV + tests |

`__pycache__/` + `*.pyc` excluded.

## How to use this archive

**DO NOT** copy these files into `alpha_engine/v2_enhancements/` or any production tree without:

1. Re-rolling as smaller (≤1500 LOC) wired PRs with `## Wiring Plan` sections per CLAUDE.md Wire-Up Rule
2. Replacing the stale R:R/ml_score thresholds with the live empirical values in `config/hf_quality_gates.json` (1.25 / 3.0 / 0.82)
3. Adding investigation reports + mutation-three-axis output for any threshold change / strategy kill
4. Feature-flagging OPTIONS work behind `OPTIONS_PAPER_ENABLED=0` until at least one asset class clears Stage F (real-money pilot)
5. Re-testing against fresh `dashboard_data.json::recent_closed` (n=3,500 rolling), NOT the Foolproof §4.2 stale targets

**DO** use this archive as:

- Reference for ideas that have academic backing (e.g. Lustig-Roussanov-Verdelhan carry, Erb-Harvey term structure, Pontiff CEF discount)
- Source for skeleton code structure when re-rolling smaller PRs
- Comparison material when evaluating other agent submissions on the same topics

## Lineage

- Original author: Kimi Code agent (kimi-k2 family, OAuth bridge)
- Bundle delivered: 2026-05-14 (uploaded files to `C:\Users\zerou\Downloads\Kimi_Agent_Backtesting to Live Trading Protocol\`)
- PRs opened: 2026-05-14 (#1017-#1022)
- PRs closed: 2026-05-15T02:08:44Z per 3/3 swarm consensus
- Archived to repo: 2026-05-15 (this commit)

## Related reports + memory

- `reports/portfolio_review_2026-05-14/swarm_pr1024_opinion.md` — earlier swarm review on a different PR (same review pattern)
- `reports/MASTER_ACTION_PLAN_2026-05-15.md` — current consolidated action plan
- Memory: `feedback_confidence_is_not_edge.md`, `feedback_gate_at_execution_not_generation.md`, `project_hermes_phantom_work_2026-05-09.md`
