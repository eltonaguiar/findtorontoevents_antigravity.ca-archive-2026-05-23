# Trading Repo Audit — 13 PRs + Known Bugs — 2026-04-21

You are a senior quant doing a merge-queue review. I need your opinion under 700 words.

## Setup

Trading system: multi-asset (crypto/forex/equity/commodity/ETF/bond), ~600 strategies, multiple agents working concurrently. 13 open GitHub PRs, 4 critical infrastructure bugs surfaced in forensic audit today.

## The 4 known bugs (non-negotiable ground truth)

1. **Non-crypto resolver live-close bug** — `alpha_engine/outcome_resolver.py:384-405` closes non-crypto picks at live yfinance spot on every resolver run, not at TP/SL touch. Threshold at `:97` is 1bp. Result: ~1700+ closed picks across 15 strategies mislabeled. Crypto path (`forward_validator.py`) unaffected.

2. **Cycle10 aggregator unit-bug** — `.planning/cycle10/results.json` treats forex/commodity fractional pnl_pct as integer-%, triggers `>0.01` win threshold that 0 forex trades can hit. False 0% WR on non_crypto_consensus (true status-enum WR 51.7%) and 8.7% on cta_commodity_momentum_term (true 37.8%).

3. **HL leaderboard null-displayName collapse** — FIXED (commit `1dc8c79c83`, 1-line). Anonymous whales were collapsing into one `copy_hl_lb_None` strategy bucket.

4. **FOREX HC fallback parity drift** — FIXED (peer's PR branch `fix/hc-forex-fallback-parity` commit `4c7e67d438`). But 4th Python mirror `tools/hc_gates_python.py` still has CRYPTO/EQUITY drift (not FOREX).

## The 13 open PRs (titles abbreviated)

- **#314 DRAFT:** feed risk-metrics pipeline (author awaiting reviewer sign-off)
- **#311:** kill quan_engine_scalp, throttle ml_crypto_predictor, add elite_score ≥70 gate
- **#309:** regime × strategy-style matcher (replaces #305, complements #307)
- **#308 DRAFT:** codex autohedge swarm-intelligence
- **#307:** HF Quant Scorer — comprehensive hedge-fund-grade scoring engine
- **#306:** AutoHedge-inspired multi-agent prediction pipeline
- **#304:** persona-critic committee (Buffett/Munger/Druckenmiller/Taleb/Burry)
- **#303:** 5 advanced HF tools — Hurst, CUSUM, Vol-sizer, HRP, MTF ensemble
- **#301:** hedge-fund gap-fillers — claims 684 FLAT_CLOSE_BUG picks + 5 resolver-broken strategies
- **#298:** AutoHedge-style committee scorer (+1.30 PF lift on equity, mixed elsewhere)
- **#294:** Phase-1 TOD block extension + conf dead-zone gate
- **#288 DRAFT:** tighten active gates by asset class
- **#274:** dashboard + leveraged ETF enhancements

## Your task — 5 questions, concrete

1. **Merge queue ordering.** Rank the 13 PRs by the order you'd merge them, ASSUMING all pass their own tests. Top-3 must-merge-first; bottom-3 are "reject or rework." Justify each in one sentence.

2. **Non-crypto resolver fix priority.** PR #301 claims to address "FLAT_CLOSE_BUG" — if it truly fixes `outcome_resolver.py:384-405`, should it merge FIRST before any other PR, because all other PRs' metrics rely on its output?

3. **Committee/persona overfitting risk.** PRs #304 + #298 + #306 all introduce committee/persona-based selection. Given 600 strategies and multi-asset data, what's the concrete overfitting risk, and what's the minimum purged walk-forward discipline you'd require before approving? Give specific cutoffs.

4. **Conflict detection.** PR #311 wants to "kill quan_engine_scalp" — but our mutation analysis shows LONG 4368 trades @ 28.5% WR vs SHORT 345 @ 50.4% (22pp direction spread). Kill vs mutation-before-kill: which is right?

5. **Draft-handling.** PRs #314, #308, #288 are drafts. Should we still post holding feedback to them, or leave drafts alone until they're marked ready?

## Output format

```
### Q1 — Merge queue ordering
<ranked list, 1-sentence per>

### Q2 — Resolver fix priority
<1 paragraph>

### Q3 — Committee overfitting risk
<specific numeric cutoffs>

### Q4 — Kill vs mutation
<decision + reasoning>

### Q5 — Drafts
<yes/no + reasoning>

### Final one-liner
<the single most important thing you'd say at the merge-queue meeting>
```
