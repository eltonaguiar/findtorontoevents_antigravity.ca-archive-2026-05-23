# Hedge-Fund Quality Intervention Playbook

Date: 2026-05-02  
Scope: Review of `reports/HEDGE_FUND_ENHANCEMENT_PR_2026_05_02_VERBATIM.md` plus current repo wiring, PR-era findings, and production `/audit` behavior.

## Executive Verdict

- The DOCX diagnosis is directionally strong: gate-layer misconfiguration and pipeline integrity issues can destroy real edge.
- The repo already has many strong components, but key logic is fragmented across multiple gate layers (`forward_validator`, `quality_gates`, `hc_filter`, optional HF config), causing inconsistent behavior.
- There is no foolproof "guaranteed ideal TP/SL performance" PR. The correct objective is a repeatable institutional process that converges to better performance and catches regressions early.
- Immediate highest ROI is not "new strategy sprawl"; it is resolver + gate consistency + measurement discipline by asset class.

## Direct Answer to "Are We Sure Performance Will Be Ideal?"

No. No serious quant PM can guarantee ideal performance from code changes alone.  
What we can guarantee with this playbook:

1. every asset class is measured on the same risk-adjusted standards,  
2. bad gates/data bugs are detected quickly,  
3. capital allocation and UI visibility follow evidence, not anecdotes.

Use this protocol as the production operating system; not a one-off patch.

## Highest-Severity Findings (Review)

1. **Critical - Gate inconsistency across layers**
   - `alpha_engine/forward_validator.py` still runs `WINNER_FILTER` with `confidence_max=0.85` and `rr_min=1.5`.
   - `audit_dashboard/template.html` presents High Conviction and Smart Picks as strong overlays, but users can still see broad active rows not equivalent to strict quality gating.
   - `audit_trail/quality_gates.py` and UI-side `audit_dashboard/hc_filter.js` have different assumptions and thresholds.

2. **Critical - Strategy/library breadth > wiring depth**
   - `reports/HEDGE_LIBS_LEVERAGE_AUDIT_2026_04_22.md` shows many high-value modules remain under-wired to the main `/audit` scoring path.
   - This limits realized benefit of prior "integration" PRs.

3. **High - Signal quality interpretation can be misleading in UI**
   - In `audit_dashboard/template.html`, Smart Picks button tooltip already warns historical confluence fields are incomplete for closed data, so Smart Picks should not be treated as independently proven edge yet.

4. **High - Forward/backtest discipline exists but is not uniformly enforced**
   - `TESTING_PROTOCOL.MD` is robust, but adoption must be hard-gated by CI + deployment policy rather than guidance text alone.

5. **Critical - Toxic strategy concentration risk (new)**
   - Your latest audit callout is valid: if one strategy dominates flow and is strongly negative expectancy, portfolio-level metrics can be overwhelmed even when other sleeves have edge.
   - Action: add hard-kill bypass logic for severe toxic outliers with governance and auto-review.

6. **Critical - Whitelist/protection contradiction (new)**
   - A strategy cannot be both "protected/core" and persistently loss-making without explicit override rationale.
   - Action: move from static protection to metric-driven protection with expiration and review.

7. **High - Score calibration inversion (new)**
   - Non-monotonic score bins indicate calibration drift or feature leakage/weighting mismatch.
   - Action: enforce temporary floor + recalibration project with monotonicity acceptance tests.

## Where Users Should Find Investable Candidates on `/audit`

Recommended user workflow (until unified gate path is complete):

1. Start in **`Active Picks`** tab (`data-tab="active`") for full context and columns.
2. Click **`HIGH CONVICTION`** (`btn-conviction-picks-hero`) to apply strictest production filter currently exposed for users.
3. Cross-check with **`Verified Alpha`** tab/filter for audited source provenance.
4. Use **`Smart Picks`** as curated overlay, not sole authority, until historical field completeness is fully verified.

Practical PM guidance:
- **Primary execution surface:** Active + High Conviction preset.
- **Secondary confidence check:** Verified Alpha.
- **Tactical ideas feed:** Smart Picks.

## Asset-Class Debug + Research + Fix Plan

### Cross-Asset Core (applies to all classes)

- Normalize one canonical gate contract:
  - confidence band policy
  - R:R policy
  - forward track policy
  - source/trust policy
- Create a per-class daily "edge panel": WR, PF, Sharpe, Sortino, MDD, PSR, DSR, sample size (n), resolution quality.
- Route any class under PF < 1.0 or PSR < 0.9 into constrained mode (reduced sizing + auto-review).

### Crypto

- Keep C-tier quarantine until sustained evidence (minimum n and risk-adjusted thresholds).
- Add data layers before loosening confidence gates:
  - funding/open-interest/liquidation imbalance
  - exchange netflow and stablecoin supply impulses
  - perp basis dislocations
- For meme-coin sleeves: strict cap, isolated risk budget, anti-rug and liquidity constraints.

### Equity

- Continue emphasizing longer-window, factor-backed sleeves.
- Add sector-regime and earnings/catalyst guard as a hard pre-filter for short-horizon entries.
- For cheap equities/penny-style names: separate sleeve with liquidity, spread, and borrow constraints; never co-mingle with core equity quality sleeve.

### ETF

- Treat as tactical sleeve with holding-period discipline.
- Enforce explicit max-hold and re-entry cooldown.
- Prefer high-liquidity sector/core ETFs for reliability.

### Forex

- Prioritize resolver correctness and pair-level track metrics over blanket pair bans.
- Add carry + momentum overlays only with transaction-cost aware modeling.
- Maintain spread/slippage floors and session-aware constraints.

### Commodities/Futures

- Use accumulation mode when sample size is thin.
- Prefer transparent signal stacks (momentum + term-structure + volatility).
- Gate promotion on robust walk-forward and net-of-cost PF, not raw WR.

### Bonds

- Maintain as diversification/risk sleeve; avoid forcing high-conviction semantics from crypto-like regimes.
- Integrate curve-regime filters and macro event risk windows.

### Mutual Funds (explicitly requested)

- Mutual funds are generally poor fit for intraday/TP-SL trading due to end-of-day NAV mechanics and execution lag.
- Preferred substitute for active strategy deployment: liquid ETFs that proxy same factor/theme.
- If mutual funds are kept, classify as low-frequency allocation sleeve only.

## Emergency Actions Update (Based on Your New Points)

### Day 1-2 (Immediate)

1. **Hard-kill toxic strategies with bypass mode**
   - Targets: `quan_engine_scalp` and the three additional toxic strategies you listed.
   - Add `hard_kill=true` path so these strategies bypass mutation and do not emit new picks while review runs.

2. **Whitelist/protected-strategy consistency enforcement**
   - Any protected strategy breaching threshold (example: <-20% PnL on rolling 500 picks with minimum n guard) is auto-demoted to review queue.
   - No protected strategy may remain active without current positive evidence or explicit signed override.

3. **Disable crypto long-only hard constraint**
   - Move from forced long-only to evidence-based directional gating.
   - Keep emergency cap controls to avoid sudden short over-allocation.

4. **Temporary score floor and quarantine**
   - Enforce score floor (example: >=40) as immediate guardrail while recalibration is in progress.

5. **Start ATR-based crypto TP/SL migration**
   - Pilot on shadow/paper first, then staged production rollout with kill-switch thresholds.

### Day 3-5 (High)

6. Expand dynamic SL/TP framework per asset class.
7. Recalibrate score model with monotonicity tests and OOS validation.
8. Fix non-crypto starvation pathways (equity/ETF/commodity/bond/futures throughput checks).
9. Reclassify `UNKNOWN` with provenance-tagged routing and regression tests.

### Day 5-14 (Medium)

10. Strategy consolidation plan (high-maintenance long-tail shrink).
11. ETF sector-rotation overlays.
12. Commodity COT-bias integration.
13. Paper-trading validation gate before broad production expansion.

## Responses to Your Follow-up Questions

### 1) ATR-based dynamic SL/TP - implementation walkthrough

- Use entry-time ATR snapshot per pick; do not recalc every tick.
- Start with class defaults (example, crypto): `SL = 1.5 x ATR_entry`, `TP = 2.0 x ATR_entry`.
- Add min/max distance clamps (bps/ticks) to prevent absurdly tight/wide barriers.
- Add anti-whipsaw controls:
  - minimum hold before tightening trails,
  - trailing hysteresis (step only after favorable move >= h x ATR),
  - optional high-vol regime widening/freeze rules.
- Ensure position sizing uses stop distance so risk per trade stays stable.
- Validate with A/B replay on same signals:
  - SL-hit %, TP-hit %, R-multiple distribution, MAE/MFE, rolling PF/Sortino/MDD.

### 2) Whitelist conflict audit process

- Build a daily whitelist integrity report:
  - protected strategy list,
  - rolling metrics (WR/PF/PnL/PSR/DSR, min n),
  - contradiction flags.
- Apply policy engine:
  - pass -> stay protected,
  - fail -> auto-demote to review state,
  - severe fail -> auto kill-list candidate.
- Require explicit expiry on protection entries (no permanent protection without revalidation).
- Keep changelog and diff alerts on whitelist updates.

### 3) UNKNOWN pick reclassification process

- Use one canonical classifier path and normalize all aliases before gate evaluation.
- Add `asset_class_provenance` on each reclassified row (`SYMBOL_RULE`, `METADATA`, `HINT`, `DEFAULT`).
- Keep conservative fallback behavior explicit (documented and test-covered).
- Add regression checks:
  - UNKNOWN rate by source,
  - before/after class-move diff report,
  - no accidental split keys (`equity` vs `EQUITY`).
- Re-route corrected classes into their proper asset-class dashboards and gate pipelines.

## Questions Raised by Other AIs (Incorporated)

I ran parallel challenge passes via additional AI reviewers. These are the critical "pre-implementation" questions that must be answered in your runbook before flipping production switches:

1. **Toxic kill criteria**
   - Is "toxic" defined statistically (PSR/DSR/CI) and economically (net-of-cost PnL), with minimum sample guards?
2. **Underperformance cause**
   - Is loss coming from strategy logic, regime drift, resolver labeling, or data quality artifacts?
3. **Interaction effects**
   - What happens when multiple emergency changes stack (kill list + score floor + ATR + direction unlock)?
4. **Whitelist governance**
   - Who can override auto-demotion and for how long?
5. **ATR realism**
   - Are intrabar assumptions, slippage, and liquidity shocks modeled in validation?
6. **Reclassification survivorship bias**
   - Does moving UNKNOWN picks across classes retroactively bias gate outcomes?

## "Foolproof" Protocol Upgrade (Industry-Standard Governance)

To make this manager-grade and repeatable:

- Pre-register every intervention with:
  - metric targets,
  - expected side effects,
  - rollback triggers.
- Run interventions as controlled experiments:
  - one major lever at a time where possible,
  - holdout and walk-forward validation,
  - counterfactual blocked-pick analysis.
- Enforce release gates:
  - no strategy promotion without minimum n + PSR/DSR + drawdown constraints.
- Publish weekly governance pack:
  - per-class state, gate precision, resolver health, top/bottom strategy movement.

## Double-Check Pass (What Was Potentially Overlooked Before)

- Added explicit toxic concentration + whitelist contradiction controls.
- Added concrete answers for your three follow-up implementation questions (ATR, whitelist, UNKNOWN).
- Added specific caution that no PR can guarantee ideal TP/SL outcomes; only disciplined protocol can.
- Added emergency-to-medium phased plan aligned to your requested priority stack.

## Free APIs and Web Data Expansion (Priority)

### APIs (free/low-cost tiers to prototype quickly)

- The Odds API / API-Sports / balldontlie (sports modules, where applicable in sports stack).
- Alpha Vantage / Stooq / FRED / ECB SDW / Yahoo Finance fallback chain for non-crypto market + macro context.
- CoinGecko + CryptoCompare + Binance mirror endpoints for crypto redundancy.

### Key web data points to add to feature quality

- Crypto: funding-rate extremes, OI acceleration, liquidation clusters, stablecoin net mints/burns.
- Equity/ETF: earnings proximity, sector relative-strength ranks, options-implied vol regime.
- Forex: carry differential changes, realized vs implied vol spread, central bank event proximity.
- Commodities: term-structure slope changes, inventory surprises, roll yield drift.

## Recommended GitHub Libraries to Accelerate Institutional Readiness

Use targeted adoption, not bulk integration:

- `mlfinlab` (purged CV, advanced labeling, overfitting controls)
- `vectorbt` (fast parameter sweeps and portfolio-level diagnostics)
- `riskfolio-lib` or `PyPortfolioOpt` (risk parity / constrained allocation)
- `empyrical` + `pyfolio` or `quantstats` (standardized performance and risk reporting)
- `hmmlearn` (regime classification baseline)
- `arch` (volatility and tail-risk diagnostics)

Integration rule:
- Every added library must have a direct caller in production scoring/gating/report flow or be explicitly marked sidecar with wiring date.

## Orphan "Goldmine" Candidates to Wire Next

Based on existing audit evidence and repo structure:

1. `alpha_engine/catalyst_filter.py` -> wire before smart/high-conviction ranking for equity/ETF.
2. `alpha_engine/drift_aware_scoring.py` -> apply score conservatism by source drift state.
3. `alpha_engine/anti_overfit_gate.py` -> enforce in smart gate path (not only tooling path).
4. `alpha_engine/dsr_pick_filter.py` / risk metrics path -> apply as ranking penalty or hard block thresholds when statistically justified.
5. `ml_gatekeeper` and `ml_consensus` outputs -> unify into one canonical rank feature in dashboard generation (not parallel sidecar only).

## Institutional Protocol: Agent-Executable Algorithm

Run this every cycle (daily/hourly depending on workflow):

1. **Ingest and validate**
   - schema checks, required fields, alias normalization.
2. **Resolve outcomes**
   - TP/SL/time-exit resolver with explicit fallback accounting.
3. **Generate class edge report**
   - WR, PF, Sharpe, MDD, PSR/DSR, CI bands by class + strategy + symbol + direction.
4. **Run gate attribution report**
   - which gates blocked what, and blocked-outcome counterfactual.
5. **Run walk-forward + robustness**
   - rolling windows, bootstrap, multiple-testing corrections.
6. **Class state transition**
   - promote / monitor / constrain / pause per objective thresholds.
7. **Publish dashboard payload**
   - with provenance tags and confidence labels reflecting real sample strength.
8. **Alerting**
   - trigger if resolver quality, class PF, or gate precision falls below thresholds.

## Fast Commands for "Where Is Our Edge?" Report

Use these scripts as quick triage suite:

- `python tools/asset_class_edge_audit.py`
- `python tools/edge_by_asset_class.py`
- `python tools/generate_asset_class_freshness_report.py`
- `python tools/wr_posterior.py`
- `python tools/audit_smart_gate_funnel.py`
- `python tools/forex_resolver_ab_replay.py`
- `python -m alpha_engine.validation.institutional_backtest_suite`
- `python -m alpha_engine.walk_forward_backtester`

Then consolidate into one dated report in `reports/` and compare to last cycle.

## 30/60/90-Day Intervention Plan

### 0-30 days (stabilize)
- Unify gate policy constants across Python + JS + config.
- Land resolver integrity checks and gate attribution reporting.
- Enforce daily edge report generation and CI fail conditions for severe drift.

### 31-60 days (optimize)
- Wire top orphan modules (catalyst, drift, anti-overfit, DSR/risk filters).
- Add robust feature layers by asset class (APIs + web signals).
- Introduce class-level dynamic sizing with strict downside controls.

### 61-90 days (institutionalize)
- Promotion/demotion state machine fully automated by objective metrics.
- Establish monthly model-governance package (performance, risk, and data quality).
- Validate class-by-class capital readiness and publish governance dashboard.

## Final PM Guidance

- Do not promise ideal pick performance. Promise disciplined process and transparent evidence.
- Make `/audit` UX explicit: "Active + High Conviction" is primary trade shortlist, Verified Alpha is provenance validation, Smart Picks is curated overlay.
- Require each strategy/library PR to prove production caller wiring and measurable lift or risk reduction.
- Keep penny-stock and meme sleeves isolated with hard risk caps; keep mutual funds as allocation-style sleeve, not TP/SL trading sleeve.
