# Production-Readiness Swarm Verdict — 2026-05-09

**Question:** Is `findtorontoevents.ca/audit` ready for real-money use today? Per asset class.
**Method:** 5-engine swarm at `swarm_runs/run_20260510T015631Z/` (deepseek + xai + cerebras + inception + kimi).
**Result:** 4/5 healthy (kimi died). Strong consensus.

## Headline verdict

**CONSENSUS: CONDITIONAL — NO asset class ready for real money today.**

| Engine | verdict_today | classes ready today | classes ready with conditions |
|---|---|---|---|
| inception | CONDITIONAL | none | COMMODITY, CRYPTO, EQUITY |
| xai | CONDITIONAL | none | COMMODITY, CRYPTO |
| cerebras | CONDITIONAL | none | (parsing partial) |
| deepseek | NOT_READY | none | (stricter) |
| kimi | (failed) | — | — |

**Universal blockers across all engines:**
1. **walk-forward OOS validation missing** — charter requires this for any tier promotion; not run for any of the 6 Tier-2 candidate systems
2. **stress-test validation missing** — no replay against extreme regimes (2020 COVID, 2022 crypto crash, 2008-09)
3. **forward test pipeline broken** — per `TESTING_PROTOCOL.MD` audit 2026-04-04, 0 picks emitted
4. **drift_alert TRUE** since 2026-04-22 (KS D=0.31 vs critical 0.047), no automated response

## Per-system verdicts (full charter compliance)

All claims labeled with `(asset_class | n | timeframe)`. Source: `audit_dashboard/data/dashboard_data.json::systems` (post-resolver-v2, generated 2026-05-10T00:06Z).

| system | (class \| n \| timeframe) | inception | xai |
|---|---|---|---|
| aggregated_picks | (CRYPTO \| 440 \| cumulative-since-inception) | CONDITIONAL_TRUST | CONDITIONAL_TRUST |
| claude_gainer_st | (CRYPTO \| 3,447 \| cumulative-since-inception) | CONDITIONAL_TRUST | CONDITIONAL_TRUST + selection-bias flag on 80% WR |
| copy_trader_intel | (COMMODITY+CRYPTO \| 739 \| cumulative-since-inception) | CONDITIONAL_TRUST | CONDITIONAL_TRUST |
| ml_crypto_pred_v12 | (CRYPTO \| 123 \| cumulative-since-inception, last_signal 2026-02-22 — STALE 2.5mo) | DISTRUST | **DISTRUST** |
| multi_asset_cot | (COMMODITY \| 130 \| cumulative-since-inception) | CONDITIONAL_TRUST | CONDITIONAL_TRUST + PF 19.19 too-good-to-be-true flag |
| signal_validation | (CRYPTO+FOREX \| 501 \| cumulative-since-inception) | CONDITIONAL_TRUST | CONDITIONAL_TRUST |

## Per-class verdict (composite)

| Class | n cumulative | WR | PF | MDD | Recommendation |
|---|---|---|---|---|---|
| **COMMODITY** | (COMMODITY \| 393 \| cumulative-post-resolver-v2) | 67.2% | 3.97 | unverified | CLOSEST to ready — get walk-forward + verify PF 19.19 on multi_asset_cot is real |
| CRYPTO | (CRYPTO \| 7,675 \| cumulative-post-resolver-v2) | 48.9% | 1.46 | 675% (hf_stats stale) | sub-Tier-2 class-aggregate but 4/6 Tier-2 systems are CRYPTO-anchored — go via system-specific sleeve, not class-broad |
| EQUITY | (EQUITY \| 438 \| cumulative-post-resolver-v2) | 53.7% | 1.58 | 71% (hf_stats stale) | Class meets Tier 2 PF/WR but no individual system isolates pure-equity edge; MDD lethal |
| ETF | (ETF \| 98 \| cumulative-post-resolver-v2) | 59.2% | 1.44 | 47% (hf_stats stale) | NOT READY — n<100 + PF<1.5 + MDD high |
| FOREX | (FOREX \| 1,801 \| cumulative-post-resolver-v2) | 41.7% | 0.27 | 70% | NOT READY — deep sub-floor; mutate-before-kill required |
| BOND | (BOND \| 11 \| cumulative-post-resolver-v2) | 54.5% | 0.66 | 3% (hf_stats n=17) | NOT READY — n=11 too thin despite low MDD |

## Universal conditions to clear before real money (ALL engines agree)

For ANY of the 6 Tier-2 candidate systems to go live:
1. **Walk-forward OOS** validation per `TESTING_PROTOCOL.MD` Layer 3 (rolling train + 3mo forward, multi-regime)
2. **Stress-test** against 2020-COVID, 2022-crypto-crash, 2018-Q4-equity-crash regimes — verify pre-set loss limits (charter §4: -5% per day cap) never breached
3. **Forward test pipeline operational** — currently 0 picks emitted per audit
4. **Drift alert resolved** — KS D=0.31 since 2026-04-22 with no automated pause; need either drift-cleared or sizing-paused-pending-investigation
5. **kimi_signal_tracking quarantined** (CRYPTO|n=657|cumulative, PF 0.26, -955 PnL%) — alone explains most of compounded -78%

## xai-specific guardrails (proposed for CONDITIONAL approval)

If shipping COMMODITY today (with conditions):
- Max position size: 5% of capital
- Daily loss limit: 2%
- Walk-forward validation REQUIRED first
- Validate PF 19.19 on multi_asset_cot (data integrity check — see "best DB queries" below)

If shipping CRYPTO today (with conditions):
- Max position size: 3% of capital
- Daily loss limit: 1.5%
- Kill-switch on 5% portfolio drawdown
- Walk-forward validation REQUIRED first

## Best DB queries (engine consensus — 3-5 to run NOW)

These need running against `mysql.50webs.com::ejaguiar1_stocks`:

```sql
-- 1. Verify resolver freshness — flag rows defaulted to 0.5
SELECT
  source_system,
  asset_class,
  COUNT(*) AS picks_with_default_fwr,
  ROUND(100.0 * COUNT(*) / (
    SELECT COUNT(*) FROM at_raw_picks
  ), 2) AS pct_of_total
FROM at_raw_picks
WHERE forward_wr = 0.5
GROUP BY source_system, asset_class
ORDER BY picks_with_default_fwr DESC
LIMIT 20;

-- 2. Source-system PnL contribution (ground truth vs dashboard claim)
SELECT
  source_system,
  asset_class,
  COUNT(*) AS picks,
  SUM(CASE WHEN pnl_pct > 0 THEN 1 ELSE 0 END) AS wins,
  ROUND(SUM(CASE WHEN pnl_pct > 0 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS wr_pct,
  ROUND(SUM(CASE WHEN pnl_pct > 0 THEN pnl_pct ELSE 0 END) /
        ABS(SUM(CASE WHEN pnl_pct < 0 THEN pnl_pct ELSE 0 END)), 2) AS profit_factor,
  ROUND(SUM(pnl_pct), 2) AS total_pnl_pct
FROM at_raw_picks
WHERE pick_status IN ('WIN','LOSS','TP_HIT','SL_HIT')
  AND signal_timestamp >= NOW() - INTERVAL 30 DAY
GROUP BY source_system, asset_class
HAVING picks >= 50
ORDER BY total_pnl_pct DESC;

-- 3. Validate multi_asset_cot PF 19.19 too-good claim
SELECT
  pick_status,
  COUNT(*) AS n,
  ROUND(AVG(pnl_pct), 4) AS avg_pnl,
  ROUND(MIN(pnl_pct), 4) AS min_pnl,
  ROUND(MAX(pnl_pct), 4) AS max_pnl,
  ROUND(SUM(pnl_pct), 4) AS sum_pnl
FROM at_raw_picks
WHERE source_system = 'multi_asset_cot'
  AND pick_status IN ('WIN','LOSS','TP_HIT','SL_HIT')
GROUP BY pick_status;
```

## Hedge-fund-grade roadmap (composite from engines)

| Phase | Name | Days | Exit criteria |
|---|---|---|---|
| 0 | Baseline + drift triage | 3 | drift cause identified, hf_stats refreshed (currently 2.5wk stale) |
| 1 | Walk-forward infra ship | 7 | Layer 3 walk-forward operational for 6 Tier-2 candidates per `TESTING_PROTOCOL.MD` |
| 2 | Stress-test validation | 5 | Replay 2020 COVID + 2022 crypto crash + 2018 Q4 equity crash; loss limits never breached |
| 3 | Risk caps + circuit breakers | 5 | per-class max position + daily loss limit + kill-switch hardcoded (per `feedback_halt_flag_must_be_hardcoded.md`) |
| 4 | Pilot paper-trade | 14 | $0 capital, real-time emissions match backtest within 5% PnL variance |
| 5 | Limited capital beta | 30 | $5-10k single-class sleeve (likely COMMODITY or CRYPTO sub-system) |
| 6 | Full launch per asset class | 60+ | Class meets Tier 2 in walk-forward AND no kill-switch trips in pilot |

## Drift handling — engine consensus

**deepseek + xai both flag**: drift_alert TRUE since 2026-04-22 with KS D=0.31 (vs critical 0.047) is a **production-stop signal** in standard hedge-fund operations. Recommended response:
- Pause new sizing additions across all classes
- Investigate distribution shift cause (regime change? feature drift? data pipeline issue?)
- Re-train or re-validate before resuming sizing
- Set up rolling drift monitor with auto-pause if D > 0.10

## kimi_signal_tracking action

**inception + xai consensus: QUARANTINE_NOW** (do not rehabilitate at current state).
- (CRYPTO | 657 | cumulative-since-inception) PF 0.26 + -955 PnL%
- Single-system drag explains most of system-wide compounded -78%
- Per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`: investigate first, but the magnitude of damage warrants pause-while-investigate
- Add to `BLOCKED_SOURCE_SYSTEMS` pending mutation analysis

## Recommended next actions (orchestrator)

1. **Run the 3 DB queries** against live MySQL — verify dashboard claims (especially multi_asset_cot PF 19.19 + 0.5-default forward_wr coverage).
2. **Quarantine kimi_signal_tracking** — add to BLOCKED_SOURCE_SYSTEMS with mutation-investigation gate.
3. **Refresh hf_stats** — currently 2.5wk stale; the drift_alert may already be resolved or worsened.
4. **Build walk-forward** for the 6 Tier-2 candidates as Phase 1 — without this, all PF/WR/MDD claims remain "candidates" not "promoted".
5. **DO NOT promote any class to real money today** — engine unanimous, including the 3-engine CONDITIONAL camp.

## Fabrication audit

| Engine | self-stated risk | orchestrator notes |
|---|---|---|
| inception | LOW | clean structured JSON, claims match prompt-supplied data |
| xai | LOW | qualified all condition recommendations, didn't invent numbers |
| cerebras | (parse failed mid-output) | recoverable; preview shows CONDITIONAL stance consistent |
| deepseek | (parse-failed truncate but body intact) | NOT_READY stricter than CONDITIONAL — defensible |
| kimi | ZERO bytes | Windows charmap encoding bug recurring; not usable |

No engine fabricated specific dashboard_data.json contents this run (improvement over previous "audit-rounds README" hallucination).
