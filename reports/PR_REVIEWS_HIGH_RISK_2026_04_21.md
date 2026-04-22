# High-Risk PR Review — 2026-04-21

Forensic review of 5 open PRs against local ground truth (`audit_dashboard/data/dashboard_data.json`, `audit_trail/data/universal_resolved_picks.json`, `alpha_engine/outcome_resolver.py`).

**Reviewer:** Claude (forensic audit thread, e39354a369 branch)
**User auth:** explicit authorization to post PR comments

---

### PR #311: feat(picks): kill quan_engine_scalp, throttle ml_crypto_predictor, add elite_score >=70 gate
**Verdict:** BLOCK_RECOMMENDED
**Key claim:** Kills quan_engine_scalp (0% WR / -794%), throttles ml_crypto_predictor (min conf 0.70), adds global elite_score >= 70 gate (claimed 73.7% WR vs 42.1% below).
**Evidence check:**
- `quan_engine_scalp` absent from `audit_dashboard/data/dashboard_data.json → picks.recent_closed[]` (n=0). Present in `audit_trail/data/universal_resolved_picks.json` as n=9, but **8 of 9 are duplicate MATICUSDT +2.5% LONG wins at identical entry/exit prices (artifact/dupe), and 1 SHORT loss** — i.e. +17.5% cumulative, *not* -794%. Cannot reproduce the PR's WR claim anywhere in the repo.
- Closely related `quan_engine` in `recent_closed` (n=5): **LONG=0/3 WON (0%), SHORT=2/2 WON (100%)** — a 100pp direction spread. Matches my prior mutation finding (4,368 LONG vs 345 SHORT, 22pp spread). **SHORT side is profitable.**
- Elite-score gate impact: of 82 active picks today, **0 pass elite >= 70**. Of 3,500 closed picks, only 11 passed. The "73.7% WR" is computed on n=11 — not statistically supportable.
- `ml_crypto_predictor` absent from `recent_closed` as standalone strategy; only surfaces in super/moderate consensus blends. Hard min-conf 0.70 may not hit the intended population.
**Risk flags:**
1. Kill target (`quan_engine_scalp`) cannot be validated against either data source (dashboard or audit_trail); the -794% PnL claim is unreproducible.
2. Violates CLAUDE.md "mutate-before-kill" protocol (`docs/MUTATION_THREE_AXIS_PROTOCOL.md`) — clear direction asymmetry (LONG-only is the bleeder, SHORT side wins) was not investigated before blacklisting.
3. Elite-score >= 70 gate filters 100% of current active picks and is back-tested on n=11. This is a production pick-pipeline choke, not a filter.
4. `ml_crypto_predictor` throttle applies only to the literal strategy key; consensus blends that include it (super/moderate) are unaffected — enforcement gap.
5. No fwd-sample / purged walk-forward validation on the elite >= 70 threshold; sample sizes of 11 cannot generate a 3.59 PF with any confidence.
**Hold reasoning:** The kill premise does not match either ground-truth data source, and the elite-score gate would empty the pipeline. At minimum: convert `quan_engine_scalp` to a LONG-side-only block (mutation) and lower the elite gate to a shadow threshold with n>=100 historical confirmations.
**Recommended comment to post:** see posted comment below.

---

### PR #307: feat(audit_dashboard): HF Quant Scorer — comprehensive hedge-fund-grade scoring engine
**Verdict:** REQUEST_CHANGES
**Key claim:** 850-line unified scorer with 6 sub-engines (RMT, seasonality, hybrid fitness, vol-sizer, MTF, macro) wired as optional layer on top of `ml_pick_scorer.py`. Backtest claims not quantified in PR body; only 20 unit tests pass.
**Evidence check:**
- `audit_dashboard/ml_pick_scorer.py` integration looks graceful (falls back when module unavailable), but this PR ships *production* files (`audit_dashboard/hf_quant_scorer.py` imported by `ml_pick_scorer.py`) with no shadow flag — any enabled import path re-sorts picks by `hf_score`.
- Hard filters `fitness < 0.15 AND n>=10` and `mtf < 0.30` are untuned thresholds — no sensitivity analysis, no walk-forward on closed_picks.
- Overlaps PR #303 (vol-sizer is FIX-9) and PR #304 (similar MTF confirmation) — three PRs deploying overlapping sizing logic simultaneously is a correlation risk, not independent validations.
- "Empirical from closed trades" seasonality depends on `closed_picks.json` which uses the buggy resolver path (PR #301's 684 FLAT_CLOSE_BUG finding) — any DOW/month learning is contaminated upstream.
**Risk flags:**
1. No env flag guard — merging installs a production layer on top of `ml_pick_scorer.py`.
2. Seasonality engine learns from contaminated closed-pick data (resolver live-close bug not fixed yet — see `alpha_engine/outcome_resolver.py:384-405`, 1bp threshold at `:97`).
3. Six composite weights (30/20/15/15/10/10) asserted without ablation or OOS discipline.
4. Macro regime alignment hard-rejects `CRISIS + LONG` — no definition of how CRISIS is detected, and no historical check on how many picks this would silently drop.
5. Parsimony penalty `<20 trades` may interact badly with new/mutated strategies needing a fresh history window.
**Hold reasoning:** Worth shipping behind `HF_QUANT_SCORER_ENABLED=shadow` for 7+ days first, and only after the resolver bug (PR #301 diagnostic → unshipped fix) is patched, since every learned weight depends on clean closed-pick labels.
**Recommended comment to post:** see posted comment below.

---

### PR #304: exp: persona-critic committee (Buffett/Munger/Druckenmiller/Taleb/Burry)
**Verdict:** APPROVE (experimental; no production wiring)
**Key claim:** 5 deterministic personas; committee backtest shows PF 1.14 at k=3 on 10/3,500 approved picks, WR 43.2% at k=2 on 481 approved.
**Evidence check:**
- PR is tool-only (`tools/persona_critic_committee.py` + tests + docs). `No production files modified.` confirmed from PR body and diff.
- k=3 result (n=10, PF 1.14, +1.30% cum) is statistically weak. k=2 (n=481, WR 43.2%, cum -621% vs -1,097% baseline) is a meaningful improvement in WR but still net negative — the committee shrinks the loss, it does not produce edge.
- Backtest uses same closed-pick data contaminated by resolver bug — FOREX 57.1% WR @ n=7 is not enough to draw any conclusion.
**Risk flags:**
1. Heuristics are hand-coded, not learned — high risk of over-fitting to recent data if authors tuned thresholds while inspecting outcomes.
2. k=3 sample size n=10 cannot support the "first filter with PF > 1" headline.
3. No production wiring — **safe to merge as diagnostic**, but reject any follow-up that flips the env flag past shadow without a 30-day fwd window.
**Hold reasoning:** Tool-only, no production side-effect. Approve, no hold comment needed.
**Recommended comment to post:** none (approve-only; spec says don't post approval comments).

---

### PR #303: exp: 5 advanced HF tools — Hurst, CUSUM, Vol-sizer (FIX-9), HRP, MTF ensemble
**Verdict:** APPROVE (experimental; no production wiring)
**Key claim:** 5 tool modules + 31 unit tests. No production files modified, all gated behind shadow env flags in proposed Phase 1.
**Evidence check:**
- HRP delta on FOREX is -5.5pp (WR drops from 12.3% to 6.8%) — this is a RED flag the PR buries inside the summary. HRP would down-weight forex appropriately, but the "+5.8pp COMMODITY" gain masks the -5.5pp FOREX loss.
- CUSUM "79.6% bar reduction" is on synthetic data — not reproducible on production feeds in this PR.
- Vol-sizer (FIX-9) overlaps PR #307's `TargetVolSizer` — merge order matters (whichever lands second must integrate with the first).
- Hurst regime uses returns-based R/S correctly (per test comment), but no asset-class-specific threshold tuning.
**Risk flags:**
1. HRP's forex down-weighting is presented as a win but reduces WR there; needs asset-class-level sign-off before Phase 2.
2. Vol-sizer overlap with PR #307 creates a two-PR drift risk.
3. CUSUM claim is synthetic; defer production wiring until live-bar validation.
**Hold reasoning:** Experimental, no production wiring. Safe to merge. Flag the vol-sizer overlap with PR #307 so whichever lands second integrates.
**Recommended comment to post:** none (approve-only; spec says don't post approval comments).

---

### PR #301: exp: hedge-fund gap-fillers — 684 FLAT_CLOSE_BUG picks found, 5 resolver-broken strategies
**Verdict:** APPROVE (diagnostic only; merge first among these 5)
**Key claim:** Triple-barrier labeler identifies 684/3500 (20%) closed picks as FLAT_CLOSE_BUG; 5 strategies at 60-100% flat-close rate (non_crypto_consensus 88/88, cta_fx_multifactor 11/11, cta_commodity_momentum_term 37/46, ema_stack_momentum 8/11, cta_cross_asset_tsmom 36/57). Also ships risk-parity allocator, meta-labeler scaffold, risk metrics. No production files modified.
**Evidence check:**
- Matches and **independently confirms** my prior finding: `alpha_engine/outcome_resolver.py:384-405` closes non-crypto picks at live yfinance spot every run; the 1bp threshold at `:97` (`PNL_WIN_THRESHOLD = 0.00001`) produces random WON/LOST labels. 
- Strategy list (non_crypto_consensus, cta_fx_multifactor, cta_commodity_momentum_term, ema_stack_momentum, cta_cross_asset_tsmom) is a superset of the 4 I flagged this session — PR surfaces ema_stack_momentum and cta_fx_multifactor that I had not yet enumerated.
- Risk-parity "COMMODITY 44.3% target" flip is defensible (commodity is genuinely low-vol) but depends on the same contaminated closed-pick data — correct *direction* even with noisy WR labels because vol estimation uses pnl magnitudes, which survive label errors better.
- EQUITY PSR 0.9954 headline: plausible but requires independent reproduction; PSR is exquisitely sensitive to input series choice.
**Risk flags:**
1. `No production files modified` — this is a diagnostic-only PR. Safe.
2. **New finding I had not surfaced:** `ema_stack_momentum` 72.7% flat-close and `cta_fx_multifactor` 100% flat-close (11/11). Adds two strategies to my "resolver-polluted metrics" list.
3. Meta-labeler is a scaffold (no model trained) — do not wire until real classifier is plugged in.
**Hold reasoning:** Tool-only, independently replicates my resolver bug finding, extends the broken-strategy list with two new ones. **This should be merged FIRST** — then the actual resolver fix (separate PR) can land with a validated test harness.
**Recommended comment to post:** none (approve-only; spec says don't post approval comments).

---

## Summary

| PR  | Verdict             | Post comment?         |
|-----|---------------------|-----------------------|
| 301 | APPROVE             | No                    |
| 303 | APPROVE             | No                    |
| 304 | APPROVE             | No                    |
| 307 | REQUEST_CHANGES     | Yes (hold)            |
| 311 | BLOCK_RECOMMENDED   | Yes (hold)            |

**Merge-first recommendation:** PR #301 — diagnostic-only, independently confirms resolver bug, surfaces 2 additional broken strategies (ema_stack_momentum, cta_fx_multifactor). Its triple-barrier labeler becomes the validation harness for whatever resolver-fix PR follows.

**Net new findings surfaced by PRs (not in my prior audit):**
- PR #301 extends the broken-strategy list to include `ema_stack_momentum` (72.7% flat-close) and `cta_fx_multifactor` (100% flat-close, 11/11) — neither was in my 4-strategy list.
- PR #303's HRP backtest shows FOREX WR drops -5.5pp under risk parity — a previously uninvestigated downside of the HRP approach.
- PR #311 exposes that `elite_score >= 70` gate would filter 100% of currently active picks — a policy that would halt the live pipeline.
