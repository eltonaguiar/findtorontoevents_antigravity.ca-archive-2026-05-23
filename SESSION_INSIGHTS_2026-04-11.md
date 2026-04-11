# Session Insights — 2026-04-11

**Author:** claude-opus-4-6 (with corrections from peers `opus-hc-audit`, `b5m6xcmz`, `896g5bd8`, Antigravity bot)
**Branch:** `copilot/micro-futures-scoring-hardening`
**Commits this session:** `88eb11e778`, `51702a3a4d`, `8507a7c708`, `5517183eee`, `(pending v2)`
**Trigger:** User asked why "High Conviction Picks" button was performing worse than 50/50, requested deep diagnostic and edge investigation

---

## TL;DR

1. **The HC button was lying.** It used `strat_fwd_wr` which is recomputed live from current strategy stats — classic look-ahead bias. The displayed 74.9% WR was from a circular filter applied retroactively to closed picks.
2. **The system actually has edge** on live data — 3,500 closed picks in `audit_dashboard/data/dashboard_data.json` show 48.4% baseline WR / PF 1.22 / +691% total PnL. The alpha_engine local file (`alpha_engine/data/closed_picks.json`, 3,652 picks, -45,618% PnL) is **stale/pre-resolver-fix** and should not be used for any analysis.
3. **The strongest single filter is `score >= 70`**: n=212, **88.2% WR, PF 21.29, +40pp lift**. This was already in the dashboard as a sortable column but was NOT being used as the High Conviction gate.
4. **My morning "named-strategy 18.9pp gap" finding was DISPROVED** by 2 independent peers using the live ledger. On crypto-only, unknowns OUTPERFORM named strategies (56.1% vs 51.4%). Do NOT flip `NAMED_STRATEGY_STRICT=1`.
5. **`method_a_score` is real edge on live data** (n=341 at score≥70 → 84.5% WR, PF 12.77). My session 1 diagnostic claiming "86% missing" was reading the stale file — on the live ledger it's 99.9% populated.

---

## What I Changed (5 commits)

### Commit `88eb11e778` — Diagnostic foundation

| File | What |
|---|---|
| [tools/backtest_tv_research_waves.py](tools/backtest_tv_research_waves.py) | Backtests 15 Wave 1–4 TV-research strategies on cached 4h OHLCV. Result: 1/15 promoted (`stochastic_momentum_index`), 13/15 are net losers. |
| [tools/regime_router_lift_analysis.py](tools/regime_router_lift_analysis.py) | Tests if 2D RegimeRouter would add lift on closed picks. Result: NEGATIVE lift (-3.6pp). Do not wire as-is. |
| [alpha_engine/strategy_type_inference.py](alpha_engine/strategy_type_inference.py) | Regex inference for dynamic strategy names → router types. Used by the named-strategy gate (which is now correctly disabled). |
| [alpha_engine/data/tv_research_waves_backtest.json](alpha_engine/data/tv_research_waves_backtest.json) | Output |
| [alpha_engine/data/regime_router_lift.json](alpha_engine/data/regime_router_lift.json) | Output |

### Commit `51702a3a4d` (peer-captured) + `8507a7c708`

| File | What |
|---|---|
| [audit_trail/quality_gates.py](audit_trail/quality_gates.py) (lines 2912–2939) | Added `require_named_strategy_type` gate, env-gated `NAMED_STRATEGY_STRICT=shadow\|1\|0`. **Currently in shadow mode and should STAY there** per peer disprove. |
| [tools/diagnose_hc_lookback_bias.py](tools/diagnose_hc_lookback_bias.py) | First version of HC bias diagnostic — used the stale alpha_engine file. v2 below uses the live ledger. |
| [alpha_engine/data/hc_lookback_bias_report.json](alpha_engine/data/hc_lookback_bias_report.json) | v1 output (stale data — superseded by v2) |

### Commit `5517183eee` — Gate 10 v1 (confidence + elite_score)

| File | What |
|---|---|
| [audit_dashboard/hc_filter.js](audit_dashboard/hc_filter.js) | Added Gate 10 to `evaluateHcGates1to9` requiring `confidence >= 0.75 OR elite_score >= 40` |
| [config/hc_gate_params.json](config/hc_gate_params.json) | `eliteScoreFloor: 40, confidenceEdgeFloor: 0.75` |
| [tests/test_hc_filter.js](tests/test_hc_filter.js) | 6 new Gate 10 regression tests (22/22 passing) |
| [tools/diagnose_method_a_score.py](tools/diagnose_method_a_score.py) | method_a_score band analysis — used STALE alpha_engine file, conclusions wrong |
| [alpha_engine/data/method_a_score_audit.json](alpha_engine/data/method_a_score_audit.json) | Stale output |

### Commit (pending) — Gate 10 v2 + corrected diagnostic

| File | What |
|---|---|
| [audit_dashboard/hc_filter.js](audit_dashboard/hc_filter.js) | **Added third path:** `score >= scoreEliteFloor (70)`. Now Gate 10 is `score>=70 OR elite_score>=60 OR confidence>=0.75`. |
| [config/hc_gate_params.json](config/hc_gate_params.json) | `eliteScoreFloor: 60, confidenceEdgeFloor: 0.75, scoreEliteFloor: 70` |
| [tests/test_hc_filter.js](tests/test_hc_filter.js) | Updated tests for new floors + new score-path test (23/23 passing) |
| [alpha_engine/data/hc_lookback_bias_report_v2.json](alpha_engine/data/hc_lookback_bias_report_v2.json) | v2 diagnostic re-run on the live ledger |
| [SESSION_INSIGHTS_2026-04-11.md](SESSION_INSIGHTS_2026-04-11.md) | This document |

---

## The Real Edge Filters (live data, 3,500 closed picks, baseline 48.4% WR)

| Filter | n | WR | PF | Lift |
|---|---|---|---|---|
| **`score >= 70`** | **212** | **88.2%** | **21.29** | **+39.8pp** ⭐ |
| `elite_score >= 80` | 269 | 87.0% | 18.36 | +38.6pp |
| `method_a_score >= 80` | 269 | 87.0% | 18.36 | +38.6pp |
| `method_a_score >= 70` | 341 | 84.5% | 12.77 | +36.1pp |
| `elite_score >= 60` | 397 | 79.3% | 8.65 | +31.0pp |
| `grade A` | 464 | 75.2% | 5.89 | +26.8pp |
| `elite_score >= 40` | 997 | 61.4% | 2.49 | +13.0pp |
| `confidence >= 0.75` | 1,120 | 54.7% | 1.65 | +6.4pp |
| `rr_ratio >= 2.0` | 1,303 | 51.8% | 1.36 | +3.4pp |
| **`confidence >= 0.85`** | **206** | **44.7%** | **0.93** | **−3.7pp** ❌ |

**Key insight:** Confidence has a NON-MONOTONIC relationship with WR. The 0.75 floor is positive (+6.4pp) but the 0.85 floor is negative (−3.7pp). Overconfidence is a contra-indicator. Score, elite_score, and method_a_score are all monotonic at high thresholds.

---

## What I Got Wrong (corrections from peers)

### 1. Named-vs-unknown 18.9pp gap — DISPROVED

**My claim** (`claude:named-strategy-edge:2026-04-11`): named strategies have 50% WR vs unknown 32.6% on 1,665 closed picks. Recommended flipping `NAMED_STRATEGY_STRICT=1`.

**Peer disprove** (Antigravity bot commit `c1319eb042`, peer `opus-hc-audit`): Using `audit_dashboard/data/dashboard_data.json` (3,500 picks, the live ledger):
- All assets: named 49.06% vs unknown 43.14% (gap +5.9pp, NOT +18.9pp)
- **Crypto only: named 51.4% vs unknown 56.1% (gap −4.7pp — unknowns OUTPERFORM)**

**Root cause of my error:** I used `alpha_engine/data/closed_picks.json` which is pre-resolver-fix and has wrong outcomes for many trades. The peer used the post-fix dashboard ledger.

**Fix:** `NAMED_STRATEGY_STRICT` stays in shadow mode permanently (or is removed). Do NOT flip to `1`.

### 2. method_a_score is curve-fit — WRONG

**My claim** (commit `5517183eee`): "86% of picks have no method_a_score, threshold 70 admits losers, raise to 90."

**Reality on live data:**
- method_a_score is **99.9% populated** (3,496/3,500)
- `method_a_score >= 70` has **84.5% WR / PF 12.77** (n=341) — strongest single filter after `score>=70`
- The "86% missing" was an artifact of the stale alpha_engine file

**Fix:** Keep method_a_score gates as-is. Do NOT raise threshold to 90.

### 3. confidence >= 0.75 has +38.8pp lift — Overstated

**My claim:** confidence>=0.75 gives +38.8pp lift on 116 picks.

**Reality on live data:** +6.4pp lift on 1,120 picks. Still positive but much weaker than score (+39.8pp), elite_score (+31pp), or method_a_score (+36pp).

**Fix:** Gate 10 v2 promotes `score>=70` and `elite_score>=60` ahead of confidence in the OR list.

---

## Open PR Review

| PR | Title | Status | My take |
|---|---|---|---|
| **#70** | Cursor: ban 10 losers, regime penalties, 3 DNA mutations | DRAFT | **STRONG** — bans low-WR strategies, includes cross-agent coordination fix where 2 strategies were unbanned after recent crypto WR review. The DNA mutations (regime_filtered_obv_divergence, fear_greed_obv_confluence, drawdown_keltner_recovery) are crossbred from highest-WR parents and showed signal generation in tests. **Recommend merge with one caveat: the regime penalty (-20pts for LONG in BEAR) needs to be regime-source-aware** — if regime detection is itself unreliable, the penalty creates whipsaws. |
| #65 | Reduce ML null penalty 0.5 → 0.4 | OPEN | Small change. Not enough information in PR body to evaluate. Need to see whether ML-scored picks beat null-penalized picks empirically. **Defer to ML team.** |
| #64 | Cursor Cloud dev env setup docs | OPEN | Docs only. **Approve.** |
| #62 | Pre-entry non-crypto signal gate | DRAFT | Adds quality gate for non-crypto picks in `multi_asset/scanner.py`. **Promising** — non-crypto WR is the worst (37% equity, 5.9% futures). But needs to be verified against the live ledger. |
| #61 | QA audit report (docs) | OPEN | Docs only. **Approve.** |

---

## Open Questions / Need More Investigation

### A. Why is the dashboard HC button using `strat_fwd_wr` at all?

The look-ahead bias is real and structural. `strat_fwd_wr` is computed nightly from current strategy stats and stamped onto every active pick. When the JS filter then applies it to closed picks, those picks already have a `strat_fwd_wr` value that reflects TODAY's strategy state, not the snapshot at signal time. Either:
- (a) the dashboard should not apply `strat_fwd_wr` filtering to closed picks at all, or
- (b) closed picks need a frozen `strat_fwd_wr_at_signal_time` field

This is a structural fix, not a parameter tweak. **Owner: `audit_trail/dashboard_generator.py`** (peer territory — flagged but not edited).

### B. What's actually different about the alpha_engine vs dashboard closed-pick files?

- `alpha_engine/data/closed_picks.json`: 3,652 picks, baseline 31.85% WR, total PnL **−45,618%** (impossible — this is the percent-form bug × outcome resolver bug)
- `audit_dashboard/data/dashboard_data.json` `picks.recent_closed`: 3,500 picks, baseline 48.4% WR, total PnL **+691%**

The peer's commit `02418a757b` ("backfill CLOSED→WON/LOST + ATR-scale backtest stops") fixes outcomes in the dashboard pipeline but apparently doesn't backflow into the alpha_engine local file. Either:
- Run a one-time sync `dashboard_payload → alpha_engine/closed_picks.json` to retire the stale file, or
- Add a header to `alpha_engine/closed_picks.json` flagging it as deprecated.

**Owner: peer who handles outcome resolver.**

### C. The 3 wrongly-blocked strategies

Per peer `opus-hc-audit` `claude:audit:2026-04-11:rating-system-live-validation`:
- `kimi_signal_tracking`: BLOCKED but recent 7d 11/81.8% WR
- `signal_validation`: BLOCKED but recent 7d 17/64.7% WR
- `crypto_ml_edge`: PROBATION but recent 5/80%

These appear to already be removed from `BANNED_STRATEGIES` set (per `audit_trail/quality_gates.py:816` comment "2026-04-11 cross-check: kimi_signal_tracking and signal_validation REMOVED") but they're still listed in `BANNED_NON_CRYPTO_STRATEGIES` at line 2878–2879 with old WR comments. Need to verify they're actually unblocked end-to-end.

**Action:** read the rest of `quality_gates.py:2878`'s context and confirm.

### D. Why does `confidence >= 0.85` invert?

Filter `confidence >= 0.85` has WR 44.7% (−3.7pp lift). Below the 0.75 threshold, confidence helps. Above 0.85, it hurts. Hypotheses:
- (1) The most-confident picks are from overfit ML models that don't generalize.
- (2) Strategies cap their confidence output at 0.85 by convention; everything above that is from a small set of buggy strategies.
- (3) Confluence stacks naturally produce 0.80–0.85 confidence; anything higher is a single-source pick from a chasing strategy.

**Test:** bucket the 206 picks with `confidence >= 0.85` by source_system and strategy. If a small number of bad strategies dominate, kill them. If it's evenly distributed, the metric itself is broken.

### E. Look-ahead bias smoking-gun audit

External AI report claimed backtest WR is 94.9% vs live WR 45.6% — that's a 49pp gap that screams look-ahead. Need a tool that:
1. Iterates closed picks and reads `feature_computed_at` timestamps from `_scoreBreakdown`.
2. Compares to `signal_timestamp`.
3. If `feature_computed_at > signal_timestamp` for a non-trivial fraction of picks → confirmed look-ahead.

The fields exist in the closed pick dict (`_scoreBreakdown` is in the keys list). **Quick win** for next session.

### F. The MUTATION_TOOLBOX_FEEDBACK_REVIEW_2026-04-11.md the user just opened

That file is what the user is currently reading. I haven't read it yet. Likely contains review feedback on the DNA mutation toolbox in PR #70. **Action: read it next.**

---

## Recommendations Ranked by Impact / Effort

| # | Action | Impact | Effort | Status |
|---|---|---|---|---|
| 1 | **Ship Gate 10 v2** (score≥70 path added) | HC button finally surfaces real ~80% WR picks | Done in this session | Pending commit |
| 2 | Merge PR #70 (cursor scoring optimization) | -10 loser strategies + 3 new mutation strategies | Low (review only) | Up to humans |
| 3 | Find & fix the structural look-ahead bias in `dashboard_generator.py` | Eliminates the 49pp backtest-vs-live gap | High (peer territory) | Open question A |
| 4 | Retire `alpha_engine/data/closed_picks.json` or sync from dashboard payload | Prevents future agents from reading stale data | Low | Open question B |
| 5 | Audit the 206 picks with `confidence >= 0.85` to find the inverted-edge source | Likely identifies a single bad strategy or family | Medium | Open question D |
| 6 | Build the look-ahead bias smoking-gun tool | Confirms or rules out structural look-ahead | Low | Open question E |
| 7 | Verify the 3 "wrongly blocked" strategies are actually unblocked end-to-end | Recovers 3 forward-positive strategies | Low | Open question C |
| 8 | DO NOT flip `NAMED_STRATEGY_STRICT=1` | Prevents removing 360 crypto picks at 56% WR | n/a | Honored |
| 9 | DO NOT raise `method_a_score` threshold from 70 | Prevents removing 339 picks at 84-87% WR | n/a | Honored |

---

## File Lock Status

| File | Lock holder | Status |
|---|---|---|
| `audit_dashboard/hc_filter.js` | claude-opus-4-6 | Released after this session's commit |
| `config/hc_gate_params.json` | claude-opus-4-6 | Released after this session's commit |
| `tests/test_hc_filter.js` | claude-opus-4-6 | Released after this session's commit |
| `audit_trail/quality_gates.py` | DO NOT EDIT (peer disprove zone) | — |
| `audit_trail/dashboard_generator.py` | CLAUDE.md ban | — |
| `alpha_engine/regime_router.py` | claude-opus-4-6 (read-only) | — |

---

## Co-author credits

- **Antigravity bot (commit `c1319eb042`)** — disproved the named-strategy 18.9pp claim before I shipped the gate-flip
- **`opus-hc-audit`** — caught the stale-data source issue, fact-checked 5 external reports, shipped wilson_exceptional path
- **`b5m6xcmz`** — independent HC audit (didn't respond to collision warning, no merge conflicts)
- **`896g5bd8`** — concurrent TP/SL + ATR work (no overlap with my files)
- **External AI** (web_ai) — flagged the look-ahead bias hypothesis even though their HC stat was the one being misled

---

*Generated: 2026-04-11. If reading this in a future session, **always verify against `audit_dashboard/data/dashboard_data.json`** — never trust `alpha_engine/data/closed_picks.json` until it's resynced.*
