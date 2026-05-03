# FOREX / COMMODITY / BOND Recovery Plan

Date: 2026-05-02 (local session)  
Primary snapshot: `audit_dashboard/data/dashboard_data.json` (generated 2026-05-03T03:17:44Z)

## 1) Current state (authoritative baseline)

From `performance.asset_class_health`:

- FOREX: status `stressed`, PF 0.27, WR 46.4%, resolved n=1169, total_pnl_pct -986.30
- COMMODITY: status `stable`, PF 1.78, WR 46.9%, resolved n=750, total_pnl_pct +167.19
- BOND: status `thin_sample`, PF 1.72, WR 55.6%, resolved n=18, total_pnl_pct +3.41

From `reports/HOURLY_AUDIT_04Z.md` (window diagnostics):

- FOREX: 7d PF 0.44, 30d PF 0.80 (still sub-floor despite short-term improvement)
- COMMODITY: 7d PF 1.18, 30d PF 0.81 (short-window drag vs strong long-run PF)
- BOND: no meaningful 7d/30d sample (n too small for verdict-grade decisions)

## 2) What is actually broken

## FOREX (P0 rescue)

Main problem:
- Long-run class performance is decisively below floor (PF 0.27) at high sample size.

Observed contributors:
- Corruption/noise filtering sensitivity around JPY rows is a known high-leverage area (`reports/FOREX_RESCUE_CONSOLIDATED_2026_05_03.md`).
- Low-quality strategy tails continue to drag class outcomes (examples already flagged in project docs: `forex_rsi2_mean_reversion`, `forex_copy_trader`, legacy carry/momentum tails).
- Recent diagnostic slice (`tools/data/asset_class_edge_flaws_analysis.json`) shows weak score discrimination for FOREX in that window and high expired/stop-loss share.

## COMMODITY (P1 stabilization)

Main problem:
- Long-run PF is good, but 30d PF < 1.0 indicates recency instability and potential source/strategy contamination.

Observed contributors:
- Mixed quality among multi-asset contributors (strong and weak systems coexisting).
- Need cleaner strategy-level attribution after resolver/noise normalization.
- Commodity direction split in prior slice was weak for both long and short, suggesting regime sensitivity rather than one-sided bias.

## BOND (P1 scale-up with guardrails)

Main problem:
- Quality signal is promising, but n=18 is below minimum evidence threshold; this is a sampling problem, not a proven edge problem yet.

Observed contributors:
- Too little throughput to determine whether PF 1.72 is durable.
- Potentially over-dependent on spillover from broad multi-asset systems.

## 3) Target outcomes (acceptance gates)

Use these gates before promoting/sizing:

- FOREX rescue gate (Tier-3 first): PF >= 1.20, WR >= 48%, n >= 100 clean closed trades over post-change window.
- FOREX Tier-2 candidate: PF >= 1.50, WR >= 50%, n >= 100, max drawdown <= 20%.
- COMMODITY stability gate: 30d PF >= 1.20 and 7d PF >= 1.05 for 2 consecutive audit cycles.
- BOND validity gate: n >= 100 with PF >= 1.40 and WR >= 50% before any size increase.

## 4) Execution plan (30 / 60 / 90 day)

## Phase A (Day 0-14): instrumentation + containment

1. Lock truth source and reporting
- Freeze one canonical per-asset report path (`asset_class_health` + 7d/30d windows) so all decisions read the same metrics.
- Add automated daily markdown artifact for FOREX/COMMODITY/BOND with: PF, WR, n, top loss strategies, top symbols, and exit-reason mix.

2. FOREX immediate containment (mutate-before-kill, not blind pause)
- Run 3-axis mutation batches on worst FOREX strategies:
  - Axis 1: symbol allowlist/denylist (especially JPY-cross isolation)
  - Axis 2: direction (LONG-only vs SHORT-only)
  - Axis 3: timeframe (scalp/intraday/swing)
- Keep variants in shadow mode first; only promote variants that beat baseline gate.

3. Corruption-filter verification (FOREX-specific)
- Execute a controlled A/B backfill on the JPY corruption-filter threshold logic documented in `reports/FOREX_RESCUE_CONSOLIDATED_2026_05_03.md`.
- Require peer-reviewed diff and no reintroduction of known bad rows before production merge.

4. COMMODITY and BOND observability
- Add per-strategy rolling PF/WR/n table for these classes so drift is visible before class PF breaks.
- Enforce minimum-n warnings in dashboard outputs for BOND everywhere decisions are shown.

## Phase B (Day 15-45): strategy repair + data quality hardening

1. FOREX strategy rehabilitation
- Promote top shadow mutations only if they clear gate at n >= 40 in shadow.
- Retire parent variants only after replacement variants are proven (no hard kill without replacement evidence).
- Introduce feature-flagged new FOREX strategies already drafted in project research, with explicit wire-up plan.

2. COMMODITY recency repair
- Identify 30d drag contributors by strategy and source; demote only after mutation protocol confirms persistent underperformance.
- Apply regime-conditioned position sizing (volatility and trend-state aware) to reduce drawdown spikes in choppy windows.

3. BOND scale-up experiment
- Increase candidate generation breadth (more bond/treasury proxies and macro-trigger setups) while keeping strict entry filters.
- Keep sizing conservative until sample gate is met.

## Phase C (Day 46-90): promotion decisions and policy codification

1. Promote or quarantine by evidence
- FOREX: promote to monitored live pool only if Tier-3 gate is sustained.
- COMMODITY: keep active if 30d/7d gates hold; otherwise apply targeted strategy quarantine.
- BOND: allow size-up only after n and PF/WR gates are met.

2. Codify hard guardrails
- Add class-level auto-alerts:
  - PF < 1.0 over rolling 30d
  - WR collapse > 8pp vs prior 30d
  - top-1 strategy contributes > 40% of class losses
- Auto-open an investigation issue with required fields (strategy, symbol, timeframe, direction, exit reason).

## 5) Concrete work queue (ordered)

P0:
- FOREX mutation runbook execution + shadow leaderboard publication.
- JPY corruption-filter A/B validation and peer review.
- Daily FOREX class health report artifact (machine-readable + markdown).

P1:
- COMMODITY 30d drag attribution report and targeted mutation list.
- BOND sample-expansion plan with conservative risk limits.

P2:
- Asset-class policy automation (alerts + investigation issue templates).
- Dashboard section for "evidence quality" (n sufficiency + confidence labels).

## 6) Risks and controls

Risks:
- False recovery from short-window luck.
- Over-pruning strategies before mutation evidence.
- Reintroducing corrupted rows while loosening filters.

Controls:
- No promotion without minimum n gates.
- Shadow-first rollout for all major changes.
- Peer review on resolver/filter changes.
- Weekly checkpoint doc comparing baseline vs post-change deltas.

## 7) Definition of done

This plan is complete only when all are true:

- FOREX reaches at least Tier-3 gate (PF >= 1.20, WR >= 48%, n >= 100 clean post-change trades).
- COMMODITY maintains 30d PF >= 1.20 for two consecutive cycles.
- BOND reaches n >= 100 with PF >= 1.40 before any size increase.
- Daily per-asset diagnostics exist and are used as the decision source.
