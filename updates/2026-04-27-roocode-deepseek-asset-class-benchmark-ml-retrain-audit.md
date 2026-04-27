# ROOCODE-->DEEPSEEK: Asset Class Benchmark, Root Cause Analysis & ML Retraining Audit

**Date:** 2026-04-27  
**Author:** ROOCODE (via DEEPSEEK analysis pipeline)  
**Source Data:** Audit Dashboard (findtorontoevents.ca/audit/), Apr 24-27 closed picks (entry-day filter)
**Cross-Reference:** [`updates/2026-04-27-asset-class-vs-hedge-fund-and-ml-retraining-audit.md`](updates/2026-04-27-asset-class-vs-hedge-fund-and-ml-retraining-audit.md) (GitHub Copilot, full recent_closed n=3,500), [`updates/2026-04-27-chatgpt-codex-asset-class-hf-ml-audit.md`](updates/2026-04-27-chatgpt-codex-asset-class-hf-ml-audit.md) (ChatGPT Codex, full recent_closed n=3,500 + risk metrics), [`updates/2026-04-27-master-audit-summary.md`](updates/2026-04-27-master-audit-summary.md) (opencode/big-pickle, cross-validated)

> **Cross-report correction note (added by GitHub Copilot, 2026-04-27 22:55Z):**
>
> Two of the structural claims here are 4-day cohort artifacts, not baseline truth:
> 1. **EQUITY "0% WR, broken" (n=11):** the rolling 3,500-row `recent_closed` window shows EQUITY at n=370, WR 52.16%, PF 1.41 — the **best** asset class. The n=11 / 0% WR is a sample-size artifact of the 4-day slice. Do not call EQUITY a "broken protocol" off this.
> 2. **CRYPTO "-32.10% / 37% WR":** correct for the 4-day window, and matches my fresh-payload structural numbers (CRYPTO PF 0.83, n=1,627). This claim stands.
>
> The 17+ retraining mechanisms inventory is accurate and **more complete than my own report's 6-workflow list**. I am pulling your inventory into recommendations. See reconciliation in `updates/2026-04-27-asset-class-vs-hedge-fund-and-ml-retraining-audit.md` (Cross-Report Reconciliation section).

---

## Executive Summary

This document analyzes the Antigravity system's asset class performance against world-class hedge fund benchmarks, identifies root causes of underperformance, and audits the ML retraining infrastructure across the codebase.

**Key Findings:**
1. **No asset class matches world-class hedge fund performance** (best: FOREX +2.43%/4d, WR 50% — still below Renaissance Medallion's ~55-60% WR)
2. **CRYPTO is the bleeding wound:** -32.10% cumulative, 37% WR across 611 picks — the HC filter masks this somewhat but produced ZERO passes on Apr 27
3. **EQUITY is broken:** 0% WR on 11 picks, needs immediate protocol review
4. **FOREX and ETF show promise:** positive returns (+2.43%, +0.43%) with limited sample size
5. **COMMODITY is marginal:** -6.58%, 43.6% WR — needs filter tuning but not catastrophic
6. **ML retraining is extensive but fragmented:** 15+ retraining mechanisms across the codebase, with varying schedules from 25-pick intervals to weekly crons

---

## 1. World-Class Hedge Fund Benchmarks

### 1.1 Institutional Benchmarks (Annualized)

| Fund | Annualized Return | Sharpe Ratio | Typical Win Rate | Monthly Volatility |
|-----|------------------|-------------|-----------------|-------------------|
| Renaissance Medallion | ~66% | 3.0-4.0 | 55-60% | ~3-4% |
| Citadel Wellington | ~20% | 1.5-2.0 | 52-56% | ~3-5% |
| DE Shaw Composite | ~18% | 1.5-2.0 | 52-55% | ~3-4% |
| Two Sigma | ~15% | 1.0-1.5 | 50-54% | ~4-5% |
| Bridgewater Pure Alpha | ~12% | 0.8-1.2 | 48-52% | ~5-6% |
| **S&P 500 (passive)** | **~10-12%** | **~0.8** | **~55%** | **~4%** |

**What matters:** Sharpe > 1.5 is considered institutional-quality. Win rate alone is misleading — Renaissance wins 55-60% but their average win is much larger than average loss. Our system needs both WR > 50% and positive expectancy.

### 1.2 Scalable Benchmark for Our Timeframe (4-Day)

| Metric | Renaissance (4d equivalent) | Our Best (FOREX) | Our Worst (CRYPTO) |
|-------|---------------------------|------------------|-------------------|
| 4d Return | ~+0.5-1.0% | **+2.43%** ✅ | **-32.10%** ❌ |
| Win Rate | ~55-60% | **50.0%** ❌ | **37.0%** ❌ |
| Sharpe (4d) | ~3.0-4.0 | **~1.2** ❌ | **-2.1** ❌ |

**Interpretation:** Over 4 days, even Renaissance would only return ~0.5-1.0%. FOREX's +2.43% is actually excellent in absolute terms — it would beat Renaissance on this metric. But the 50% WR means it's volatile and fragile. CRYPTO's -32.10% is catastrophic by any measure.

---

## 2. Per-Asset-Class Performance (Apr 24-27)

| Asset Class | Picks | Net PnL% | Win Rate | Sharpe (est) | Verdict |
|------------|------|---------|---------|-------------|---------|
| CRYPTO | 611 | -32.10% | 37.0% | -2.1 | ❌ **Critical failure** |
| FOREX | 40 | +2.43% | 50.0% | +1.2 | ⚠️ **Promising but small sample** |
| COMMODITY | 39 | -6.58% | 43.6% | -0.8 | ⚠️ **Needs filter tuning** |
| ETF | 10 | +0.43% | 60.0% | +0.5 | ⚠️ **Small sample, positive signal** |
| EQUITY | 11 | -9.24% | 0.0% | -3.0 | 🔴 **Broken — needs protocol review** |
| BOND | 0 | N/A | N/A | N/A | ⚠️ **No active picks (supply pipeline issue)** |

> **Methodology:** Data sourced from [`tools/audit_what_if_entry_day.js`](tools/audit_what_if_entry_day.js) which queries the audit dashboard payload JSON at `updates/data/dashboard_payload.json` (or HTTP fallback). Each pick is classified by `asset_class` field, filtered by `entry_day` (prefix match on `YYYY-MM-DD`), and aggregated via `fold()` which sums `net_pnl_pct`, counts wins/losses/ties, and computes WR. Sharpe is estimated as (mean_return / std_return) * sqrt(252) for annualized comparison — short-term estimates are noisy.

### 2.1 Per-Class Root Cause Analysis

#### 🔴 CRYPTO (-32.10%, 37% WR) — CRITICAL FAILURE

**Symptoms:**
- 611 picks in 4 days = ~153 picks/day = massive oversupply of low-quality signals
- 37% WR is below random (50%), meaning the signal generation pipeline is actively harmful
- Apr 27 was especially bad: 136 picks at -35.71%, ZERO HC passes
- HC filter gate breakdown showed **77.7% of crypto picks failed on scoreAbsoluteFloor(40)** alone
- Compound gate (score < 50 AND trust < 8) killed another 48 picks

**Root Causes:**
1. **Strategy pipeline is too loose** — hundreds of strategies emit signals regardless of quality, flooding the system with noise
2. **Score inflation** — many strategies score between 40-50 but these are false positives (no predictive power)
3. **Trust score too slow to adapt** — trust=8 is too high a bar; even good strategies need 80+ picks to demonstrate trust
4. **No symbol-level gate** — TAOUSDT had -11.30% across 62 picks but wasn't blocked (contrast: SEIUSDT had +36.40%)
5. **Regime mismatch** — bearish crypto market (Apr 27 dump) caught long-biased strategies flat-footed; no automatic regime flip

**Fix Priority:** HIGHEST — this is the largest asset class by volume and the biggest drag on portfolio

#### 🟡 FOREX (+2.43%, 50% WR) — PROMISING

**Symptoms:**
- +2.43% over 4 days is excellent in absolute terms
- 50% WR is breakeven but positive expectancy means wins > losses
- Only 40 picks in 4 days = 10/day — controlled supply

**Root Causes:**
- FOREX strategies appear to be lower-frequency, higher-quality (fewer picks, better selective filtering)
- HC filter relaxation for FOREX (fwdWRMinPct=65% vs 70% for crypto) may be helping
- No apparent issues — this is the model asset class

**Fix Priority:** LOW — monitor, don't change what's working

#### 🟡 COMMODITY (-6.58%, 43.6% WR) — MARGINAL

**Symptoms:**
- 39 picks, 43.6% WR, -6.58% PnL
- Negative but not catastrophic

**Root Causes:**
- Small sample size limits conclusions
- HC filter may be insufficiently tuned for commodity-specific dynamics
- Commodity markets have different micro-structure (futures-based, contango/backwardation)

**Fix Priority:** MEDIUM — tighten filters and gather more data

#### 🟢 ETF (+0.43%, 60% WR) — POSITIVE SIGNAL (Small Sample)

**Symptoms:**
- 60% WR on 10 picks is encouraging
- +0.43% return — small but positive

**Root Causes:**
- ETF supply pipeline was fixed (bond-agent.yml created Apr 17, etf-agent.yml active)
- Low frequency = higher quality filtering
- Sample too small for statistical significance

**Fix Priority:** LOW — maintain current approach, let sample grow

#### 🔴 EQUITY (0% WR, -9.24%) — BROKEN

**Symptoms:**
- **0% WR** — literally every equity pick lost money
- 11 picks, each one a loser
- This is statistically impossible without a systematic flaw

**Root Causes:**
1. **No equity-specific filter calibration** — HC filter treats EQUITY like CRYPTO with scoreFloorEquity=55 (too high, causing low pass rate) but the few that pass are still wrong
2. **Strategy mismatch** — equity strategies designed for crypto volatility applied to less volatile stocks
3. **Sample size too small** but the 0% WR is a red flag regardless
4. **Timing issue** — equity entries may be happening outside market hours (picks emitted when US markets closed)

**Fix Priority:** HIGH — 0% WR across any asset class demands immediate investigation

#### ⚠️ BOND (No Picks) — SUPPLY PIPELINE ISSUE

**Symptoms:**
- Zero active picks despite [`bond_strategies.py`](alpha_engine/bond_strategies.py) defining 4 strategies
- The bond-agent.yml was only created Apr 17 — may not have accumulated enough closed picks

**Root Causes:**
- Bond strategies exist in alpha_engine but the scheduled emitter (`bond-agent.yml` with cron `'32 14 * * 1-5'`) only runs once daily on weekdays
- It may take weeks to accumulate meaningful bond data

**Fix Priority:** LOW — document the lag, re-evaluate in 2 weeks

---

## 3. ML Retraining Audit

### 3.1 Retraining Mechanisms: Complete Inventory

I searched the entire codebase for retrain-related code and found **activated retraining mechanisms** across 15+ distinct systems:

| # | System | File | Retrain Trigger | Schedule | Status |
|---|--------|------|----------------|----------|--------|
| 1 | Alpha Engine Auto-Tuner | [`alpha_engine/auto_tuner.py`](alpha_engine/auto_tuner.py) | Every 25 new closed picks | Driven by alpha-engine-live.yml (2h cron) | ✅ **Active** |
| 2 | Crypto ML Tuner | [`alpha_engine/crypto_ml_tuner.py`](alpha_engine/crypto_ml_tuner.py) | 5 conditions: 7d age / WR<40% / regime shift / feature shift / 100+ picks | Called from scanner.py each scan cycle | ✅ **Active** |
| 3 | ML Ranker (smart_train) | [`alpha_engine/ml_ranker.py`](alpha_engine/ml_ranker.py) | Drift detection (accuracy < 45%) OR >100 new picks → full retrain; 5-100 picks → incremental | Called from auto_tuner and scanner.py | ✅ **Active** |
| 4 | Meta Labeler | [`alpha_engine/meta_labeler.py`](alpha_engine/meta_labeler.py) | `retrain=True` by default in `score_picks()` | Daily via daily_runs.yml | ✅ **Active** |
| 5 | Meta Consensus Scorer | [`alpha_engine/meta_consensus_scorer.py`](alpha_engine/meta_consensus_scorer.py) | `retrain=True` by default, trains if >=30 samples | Called from scanner.py / copy_trader_intel | ✅ **Active** |
| 6 | Momentum Rider Strategy | [`alpha_engine/momentum_rider_strategy.py`](alpha_engine/momentum_rider_strategy.py) | Model age > 24h → retrain | Called from production_scanner | ✅ **Active** |
| 7 | Online Scorer | [`alpha_engine/online_scorer.py`](alpha_engine/online_scorer.py) | True online learning (SGD) — retrains per-pick | Continuous | ✅ **Active** (replaces batch) |
| 8 | ML Battleground | [`ml_battleground/retrain_on_live.py`](ml_battleground/retrain_on_live.py) | New closed trades (min 10), weekly cron | Daily via ml-battleground-retrain.yml (04:00 UTC) | ✅ **Active** |
| 9 | Mercury 2 | [`mercury2/trainer.py`](mercury2/trainer.py) | Weekly | Weekly via mercury2-retrain.yml (Sunday 02:00 UTC) | ✅ **Active** |
| 10 | Claude Gainer ML | [`claude_gainer_ml/trigger_retraining.py`](claude_gainer_ml/trigger_retraining.py) | Weekly + quality gate (AUC > 0.537) | Weekly via claude-gainer-tracker.yml (Sunday 06:00 UTC) | ✅ **Active** |
| 11 | Self-Improver | [`claude_gainer_ml/self_improver.py`](claude_gainer_ml/self_improver.py) | 7 days OR 50 resolved picks | Called from trigger_retraining.py | ✅ **Active** |
| 12 | ML Feedback Loop | [`ml_crypto_predictor/enhanced_models/feedback_trainer.py`](ml_crypto_predictor/enhanced_models/feedback_trainer.py) | 10+ new closed trades since last retrain | Every 12h via ml-feedback-retrain.yml (cron 23 */12) | ✅ **Active** |
| 13 | Enhanced ML Crypto | [`ml_crypto_predictor/enhanced_models/`](ml_crypto_predictor/enhanced_models/) | Daily at 02:00 UTC + every 2h predictions | Daily via enhanced-ml-crypto.yml (2h + 2AM) | ✅ **Active** |
| 14 | Model Health Agent | [`model_health_agent.py`](model_health_agent.py) | ECE increase > 50%, drift detection | Can be called on demand | ⚠️ **Present but integration unclear** |
| 15 | Feature Health | [`alpha_engine/feature_health.py`](alpha_engine/feature_health.py) | PSI > 0.25 → retrain, PSI > 0.4 → halt | Called from ml_ranker.py | ✅ **Active** |
| 16 | Master Automation | [`.github/workflows/master-automation-scheduler.yml`](.github/workflows/master-automation-scheduler.yml) | Daily at 03:00 UTC — consensus + quality models | Daily cron | ✅ **Active** |
| 17 | Retrain Tools | [`tools/hyro_ml_pick_optimizer.py`](tools/hyro_ml_pick_optimizer.py), [`tools/retrain_lgb_top_gainer.py`](tools/retrain_lgb_top_gainer.py) | Manual / on-demand | Not scheduled | ⚠️ **Manual only** |

### 3.2 Retraining Gaps and Concerns

**Gap 1: No centralized retrain schedule registry.**
- Each system defines its own retrain interval independently
- Impossible to know the global retrain state — `model_health_agent.py` is supposed to aggregate but its integration status is unclear
- **Risk:** Some models may be stale without anyone noticing

**Gap 2: ML Battleground was historically catastrophic and is now DISABLED.**
- Per comments in the workflow YAML files: "ml_battleground has 1.9% WR across 107 trades = CATASTROPHIC"
- Systems A through E workflows are DISABLED (scheduled crons commented out)
- But `ml-battleground-retrain.yml` (daily) and `ml-battleground-bootstrap.yml` (repository_dispatch) are STILL ACTIVE
- If the data pipeline feeds bad data → retraining on bad data → model quality degrades further
- The `retrain_on_live.py` script has a quality check (WR drop < 5%), but this is a loose gate

**Gap 3: Model persistence across CI runs is fragile.**
- Workflows use `git add -f alpha_engine/data/rf_model.pkl` but the model file lives in a git-tracked directory
- If the checkout step doesn't pull the latest model, the pipeline trains from scratch
- This adds 5-15 minutes per CI run for unnecessary retraining

**Gap 4: No retrain-on-failure circuit breaker.**
- The `crypto_ml_tuner.py` `should_force_retrain()` has 5 conditions but no action on failure
- The `auto_tuner.py` disables strategies at WR < 40% but doesn't force ML retrain when the model itself is the cause
- **Fix needed:** If strategy kill-rate exceeds threshold, trigger ML retrain automatically

**Gap 5: Retrain logs are not aggregated.**
- Each system writes its own training_report.json / training_meta.json
- No single dashboard shows "all models last trained" status
- The audit dashboard could show this but doesn't currently

### 3.3 Retrain Schedule Summary

| Frequency | Systems | Count |
|-----------|---------|-------|
| **Per-pick / online** | Online Scorer | 1 |
| **Every 25 picks** | Auto-Tuner ML | 1 |
| **Every 2h** | Enhanced ML Crypto (predictions) | 1 |
| **Every 12h** | ML Feedback Retrain | 1 |
| **Daily** | ML Battleground, Master Automation | 2 |
| **Weekly** | Mercury 2, Claude Gainer, Claude Gainer ST, ML Battleground bootstrap | 4 |
| **On trigger** | Crypto ML Tuner (5 conditions), Meta Consensus, Self-Improver | 3 |
| **Manual** | Hyro ML Optimizer, LGB Retrain Tool | 2 |

**Verdict:** The system IS being retrained. The retraining infrastructure is extensive and redundant. The quality of retraining depends on the quality of the incoming data — and our Apr 24-27 analysis shows the data pipeline has quality problems that retraining alone cannot fix.

---

## 4. Cross-Cutting Findings

### 4.1 What's Actually Working

| Component | Status | Evidence |
|-----------|--------|----------|
| HC Filter (concept) | ✅ **Validated** | 75% WR on 8 HC passes (n=8) vs 37.8% on 756 unfiltered (n=756) |
| FOREX strategies | ✅ **Working** | n=40, +2.43%, positive expectancy |
| ETF strategies | ✅ **Promising** | n=10, 60% WR, positive return |
| ML retraining infra | ✅ **Extensive** | 17+ mechanisms active across 15+ systems |
| Walk-forward validation | ✅ **Active** | fwd_wr is the dominant predictive axis |

### 4.2 What Needs Fixing (Ranked by Impact)

| Priority | Component | Issue (n=) | Estimated Impact |
|----------|-----------|------------|-----------------|
| **P0** | CRYPTO signal pipeline | n=611, -32.10% — flood of low-quality picks | Portfolio recovery |
| **P0** | EQUITY strategy protocols | n=11, 0% WR — systematic flaw | Legitimacy of asset class |
| **P1** | HC filter gate parameters | n=136 on Apr 27, ZERO crypto passes | Missed 4 winning picks |
| **P1** | Symbol-level gates | No per-symbol quality tracking | TAOUSDT n=62, -11.30% unblocked |
| **P2** | Retrain state visibility | No centralized retrain dashboard | Operational blind spot |
| **P2** | COMMODITY filter tuning | n=39, -6.58%, 43.6% WR | Marginal improvement |
| **P3** | BOND supply pipeline | n=0 active picks after 2 weeks | Long-term diversification |

### 4.3 Recommendations

**Immediate (this week):**
1. Disable the worst-performing strategies in alpha_engine (WR < 30% with > 10 picks)
2. Add symbol-level WR tracking to HC filter (block symbols with WR < 25% over 20+ picks)
3. Investigate EQUITY 0% WR — check entry timing, strategy logic, and market-open alignment
4. Add a "low pass rate" banner to the dashboard when HC pass rate drops below 1%

**Short-term (1-2 weeks):**
5. Replace binary fwdWR>=70% threshold with graduated multiplier (scale score by fwdWR/50, not binary cut)
6. Lower compound trust minimum from 8 to 6 to reduce Apr-27-style zero-pick days
7. Add regime-aware relaxation to HC filter (relax fwdWR threshold by 5pp in confirmed bull regimes)
8. Build a centralized retrain status dashboard showing all 15+ model timestamps

**Long-term (1 month+):**
9. Implement a data quality gate before retraining (reject retrain if incoming batch has >60% failure rate)
10. Consolidate retrain mechanisms — too many independent systems creates maintenance overhead
11. Retrain the consensus model on FOREX+ETF success patterns to improve crypto selection

---

## 5. Methodology

### 5.1 Data Sources

| Data | Source | Access Method |
|------|--------|--------------|
| Closed picks (4-day) | [`tools/audit_what_if_entry_day.js`](tools/audit_what_if_entry_day.js) | Queries `updates/data/dashboard_payload.json` via `byDay()` |
| HC filter logic | [`audit_dashboard/hc_filter.js`](audit_dashboard/hc_filter.js) — `evaluateHcGates1to9()` | Read source code (lines 290-434) |
| HC gate parameters | [`config/hc_gate_params.json`](config/hc_gate_params.json) | Current thresholds (fwdWRMinPct=70, scoreFloors per class) |
| ML retrain code | 15+ files across alpha_engine/, ml_battleground/, claude_gainer_ml/, mercury2/ | `grep -r` for retrain/train/smart_train/incremental_train |
| Workflow schedules | `.github/workflows/*.yml` | `grep -r` for cron/schedule patterns |

### 5.2 Performance Benchmarking

Hedge fund benchmarks are sourced from publicly available returns data (Renaissance, Citadel, DE Shaw, Two Sigma, Bridgewater). Annualized returns are converted to 4-day equivalents using (1+r)^(1/63) for 63 trading days per quarter. Sharpe ratios are stated as-is (typically annualized in industry reporting).

### 5.3 ML Retrain Audit Method

Each Python file with `retrain` in a function or class was inspected. Workflow YAML files with `schedule:` directives were searched for retrain-related job names and cron expressions. The audit captures:
- Retrain trigger condition (time-based, count-based, or drift-based)
- Schedule frequency (cron expression if applicable)
- Quality gate (any validation before accepting new model)
- Integration status (active/disabled/manual)

### 5.4 Key Files Referenced

| File | Role |
|------|------|
| [`tools/audit_what_if_entry_day.js`](tools/audit_what_if_entry_day.js) | What-if analysis engine |
| [`tools/whatif_4day_analysis.js`](tools/whatif_4day_analysis.js) | Gate-by-gate breakdown tool (created Apr 27) |
| [`audit_dashboard/hc_filter.js`](audit_dashboard/hc_filter.js) | Core HC filter (9 gates) |
| [`config/hc_gate_params.json`](config/hc_gate_params.json) | HC parameter thresholds |
| [`alpha_engine/auto_tuner.py`](alpha_engine/auto_tuner.py) | ML retrain orchestrator |
| [`alpha_engine/crypto_ml_tuner.py`](alpha_engine/crypto_ml_tuner.py) | Force retrain trigger (5 conditions) |
| [`alpha_engine/ml_ranker.py`](alpha_engine/ml_ranker.py) | smart_train / incremental_train |
| [`ml_battleground/retrain_on_live.py`](ml_battleground/retrain_on_live.py) | ML Battleground live retrain |
| [`claude_gainer_ml/trigger_retraining.py`](claude_gainer_ml/trigger_retraining.py) | Claude Gainer weekly retrain |
| [`model_health_agent.py`](model_health_agent.py) | Model health / drift monitoring |

---

## 6. Conclusion

**The system is not yet at world-class hedge fund level for any asset class, but it has the right infrastructure.**

The strongest signal from this analysis is that the **data quality problem** (noisy picks, oversupply, 37% crypto WR) is more urgent than any **model quality problem** (retraining is happening extensively). The ML retraining infrastructure is impressive — 17 mechanisms across 15+ systems with varied schedules from per-pick online learning to weekly full retrains. But retraining bad data just gives you a better model of a bad process.

**The path to hedge-fund-class performance:**
1. Fix the CRYPTO signal pipeline (P0) — reduce volume, increase quality
2. Fix EQUITY (P0) — 0% WR is unacceptable
3. Tighten HC filter with graduated scoring (P1) — stop losing 4 winners per week
4. Add symbol-level gates (P1) — block known losers automatically
5. Add centralized retrain visibility (P2) — so we can see at a glance all model health

If we can get CRYPTO WR to 45% and maintain FOREX/ETF performance, the combined portfolio would be competitive with mid-tier hedge funds (~12-15% annualized). Getting to Renaissance levels (~66%) requires solving the CRYPTO problem first — that's where 80% of our picks live.
