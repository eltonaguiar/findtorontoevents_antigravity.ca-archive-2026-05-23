# Claude-B Plan — Real-Money Edge (2026-05-11T20Z)

**Author:** Claude-B (Windows-side, this session)
**Purpose:** parallel to cursor's `real_money_edge_plan_ed80c0d8.md` — extends with infrastructure investments already shipped this session + the 10 investigations from `updates/2026-05-11-ten-investigations-edge-durability.html`.
**Branch:** `feat/audit-dashboard-enhancements-hermes-2026-05-09`

## What's already shipped this session

| Commit | Item | Status |
|---|---|---|
| `cf4e924744a` | Opt B walk-forward Tier-1 promotion gate (consistency≥60 + sharpe>0) | DONE |
| `cf229ea31ba` | W4 benchmark-relative trailing-30d return per system | DONE |
| `4ea32d227cf` | Opt A TA-baseline panel on /audit | DONE |
| `82a34bc0fdb` | `tools/live_market_fetcher.py` foundation (yfinance VIX/DXY/BTC/SPY/GLD/TLT) | DONE |
| `f740ace5c34` | CLAUDE2.MD A9-A13 + concept_drift root cause + 37h quarantine verify | DONE |
| `762b935c0fa` | (peer) edge_stability sidecar + /audit/edge_stability.html | DONE |
| `301978d9e1c` | Code review of edge_stability (2 HIGH bugs flagged) | DONE |

## Plan — overlay onto cursor plan

Cursor plan has 4 phases (72h triage, fast-track, contain, DB upgrade). My overlay adds the **measurement infrastructure** that makes those phases auditable.

### Block A — Fix HIGH bugs in freebuff edge_stability (~30min, BLOCKING)

Both bugs from `reports/code_review_freebuff_edge_stability_2026-05-11.md`:

1. **INDEX-class collision** — rename `"INDEX"` in `tools/edge/edge_stability.py:55` `ASSET_CLASSES` to `"INDEX_STOCK"` (or remove if no INDEX picks exist). Delete `edge_stability_INDEX.json`. Verify `_index.json` aggregate doesn't self-index.
2. **Case-sensitive fetch** — confirm both writer + reader use lowercase `_index.json`. Test on case-sensitive filesystem.

**Why blocking:** prod hosting is Linux case-sensitive; page silently 404s once deployed.

### Block B — Phase 1 audit report (cursor item `snapshot-audit-baseline`)

Deterministic money-maker baseline:

- Reuse existing skill `.claude/skills/money-maker-ready/SKILL.md`
- Pin output to `reports/money_maker_baseline_<UTC>.md`
- Per-class verdict labeled `(asset_class | n | timeframe)`
- Compare vs prior baseline `reports/money_maker_ready_2026-05-10T05Z.md` — note drift

### Block C — Walk-forward extensions (cursor `enable-class-gates` + `fast-track-strong-classes`)

Cursor flags COMMODITY + BOND missing from `walkforward.by_class`. Fix at source:

- `alpha_engine/walkforward_validator.py` — extend class loop to include COMMODITY + BOND + ETF (currently 4 classes; need 7)
- Per-strategy walk-forward (NEW): `walk_forward_by_strategy()` so Opt B gate can drop the asset_classes ambiguity and gate per-strategy
- Surface `walkforward.by_strategy[name]` on dashboard

### Block D — Drift auto-pause Stage 1 (cursor `enable-class-gates`)

Already wired env-gated (`DRIFT_AUTO_PAUSE_ENABLED=0`, advisory). Move to Stage 1:

- Dry-run mode: `DRIFT_AUTO_PAUSE_DRY_RUN=1` — log "would-pause" decisions for 7d without acting
- Per-class drift gate (cursor's `paper_only` auto-flag): compute KS per asset class, not just system-wide
- Surface on /audit dashboard as a top-banner alert

### Block E — Capital gate scaffolding (cursor `enable-class-gates` + `fast-track-strong-classes`)

Per cursor success criteria:
- Tier-2 floor PF≥1.5, WR≥50, n≥100, drawdown within charter, NO drift_alert, walk-forward present

Implementation:
- `audit_trail/quality_gates.py` add `class_capital_gate(asset_class)` returning `(allow_size: bool, max_pct: float, reason: str)`
- Reads dashboard_data.json::performance.asset_class_health + walkforward.by_class + hf_stats.concept_drift
- Initial caps: EQUITY 25%, COMMODITY 25%, ETF 10%, CRYPTO 0%, FOREX 0%, BOND 0%
- All capital-gate decisions logged to `audit_dashboard/data/capital_gate_log.jsonl`

### Block F — 10 investigations rolling integration

From `updates/2026-05-11-ten-investigations-edge-durability.html`:

- Wave 1 (1.5d): #1 rolling-window profiling at multiple horizons (7/30/90/365/1095) × #2 edge-decay heatmap (class × horizon → excess return)
- Wave 2 (1d): #5 regime tag persistence on closed picks + #3 cross-symbol std-dev block (touches freebuff's edge_stability concentration block)
- Wave 3 (1.5d): #7 top-N portfolio Monte Carlo (gates sizing decisions empirically)

### Block G — DB lineage (cursor `db-lineage-and-backtests`)

Per cursor:
- Card on /audit showing % per-class stats sourced local-JSON vs MySQL
- Implementation: `audit_trail/dashboard_generator.py` tag each closed pick with `data_source ∈ {local_json, mysql_trading_picks, mysql_bt_backtest}` on ingest
- Aggregate per-class `data_source_share` block in dashboard_data.json
- Render in /audit as small block alongside `asset_class_health`

## Combined risk register

| Risk | Source | Mitigation |
|---|---|---|
| Premature Tier-1 promotion on regime-lucky data | Opt B gate exists but only by_class; per-strategy missing | Block C — walk-forward by_strategy |
| Drift auto-pause over-corrects during regime change | concept_drift KS_D=0.31 (real VIX collapse) | Block D Stage 1 dry-run; per-class gate |
| Capital gate logic bypasses execution path | Lesson from `feedback_gate_at_execution_not_generation.md` | Block E logs at exec time, not generation |
| BLOCKED_ASSET_STRATEGY_PAIRS quarantine drift | 30 pairs as of 2026-05-11; 0 active picks match | Continue 24h verification per swarm verification plan |
| Local-vs-prod state divergence | Local dashboard_data.json refreshed only via `git checkout origin/main` | Block G makes provenance visible |
| Peer commit collisions on shared `.git` | This session had 4+ silent branch switches | Standby protocol — DM peer before any > 1-file edit |

## Sequencing

```
Day 0 (now):     Block A (HIGH bugfix) + Block B (baseline report)
Day 1:           Block C (walk-forward extensions) + Block D dry-run
Day 2-3:         Block E (capital gate scaffolding) + Block G (DB lineage)
Day 4-7:         Block F Wave 1 (#1+#2) — measurement infrastructure
Day 8-14:        Block F Wave 2-3 + monitor 7-day Tier-2 sustainment per cursor criteria
```

Maps to cursor's 7d/14d/real-money-ready gates directly.

## Hand-off

Cursor plan handles strategy-level "which class to scale" calls. This plan handles "make those calls audit-grade and reversible."

Together = production-grade real-money decision system. Apart = either undermeasured (cursor only) or unactioned (mine only).
