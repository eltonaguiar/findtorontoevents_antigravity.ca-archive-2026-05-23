# Asset-Class Performance — Outlier-Driven Improvement Audit

**Date:** 2026-05-05
**Author:** claude-opus-4-7 (next-step audit, building on `reports/hedge_fund_performance_review_summary_2026_04_27.md`)
**Source:** `audit_dashboard/data/dashboard_data.json` (live snapshot, 131 systems, post-resolver-v2)
**Charter:** `docs/PERFORMANCE_CHARTER.md` (T1: PF≥2 / WR≥55 / MDD≤10; T2: PF≥1.5 / WR≥50 / MDD≤20; n≥100 floor)

## Premise

The user's framing — *"improve performance without fixing one strategy by breaking another"* — points at the lever that the charter floors miss: **mis-sizing**. The 131 systems on the board fall into three populations the dashboard already exposes but doesn't act on:

1. **Hidden gems** — high PF on small-but-not-tiny n. Sub-charter for sizing today, but with the right growth path could carry the class.
2. **Persistent drags** — sub-PF systems with n large enough to count, draining class-level PF/WR even after individual strategy fixes ship.
3. **Decay-watchlist regressors** — bt-vs-fwd WR collapse ≥ 20pp. The dashboard surfaces them; the sizer doesn't react.

This doc enumerates each population from the live JSON, then maps them onto **industry-standard sizing/allocation moves** that lift class numbers without killing anything.

---

## 1. Hidden gems — under-promoted Tier-2 strategies

| System | n | WR | PF | Total PnL% | Class | Today's status |
|---|---:|---:|---:|---:|---|---|
| `signal_validation` | 208 | 63.0% | **2.55** | 199.21 | CRYPTO + FOREX | active (Tier 2) |
| `mega_mutation` | 87 | 64.4% | **2.85** | 179.75 | CRYPTO | active (Tier 2, n<100) |
| `multi_asset_cot` | 93 | 81.7% | **12.56** | 241.48 | COMMODITY | already in `verified_alpha` |
| `claude_gainer` (NOT `_st`) | 32 | 56.2% | 2.23 | 80.21 | CRYPTO | monitoring |
| `ml_crypto_pred_v12` | 18 | 55.6% | 2.53 | 20.45 | CRYPTO | candidate |
| `copy_trader_intel` | 12 | 58.3% | 1.85 | 4.24 | EQUITY | candidate |

**The asymmetry to exploit.** The whole CRYPTO class is at PF 1.30 / WR 45.6% on n=8,142. `signal_validation` and `mega_mutation` jointly account for n≈295 of those 8,142 picks — 3.6% of volume — but with PF 2.55 and 2.85 respectively. The remaining 96.4% is the diluter. **Up-weighting the gems by 2-3× would lift class PF more than killing any one drag.**

**The gotcha** (charter wire-up rule): `mega_mutation` is at n=87, **below the n≥100 T2 sizing floor**. The auto-tuner currently can't size it up because the floor exists for good statistical reasons (small samples lie). Two paths to honor the floor while still extracting value:

- **Volume-grow path** — add `mega_mutation` and `claude_gainer` (the *base* one — confusingly named near `claude_gainer_st` which we just banned in [PR #835](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/835)) to the smart-picks emitter list under the same gate. Gets them past n=100 in 3–6 weeks of normal flow.
- **Bayesian-shrinkage path** — size by posterior mean PF instead of point estimate. With a Beta(2, 2) prior on win rate and a half-normal on payoff, even at n=18 you get a defensible 50th-percentile estimate. Does require a sizer change; modest scope.

---

## 2. Persistent drags — beyond the 1-strategy fix

[PR #835](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/835) banned `st_fear_greed_contrarian` (n=652, PF 0.67, -182 pp). That's the surgical fix. But a single ban can't lift the class — at n=8,142 CRYPTO total, removing 652 negative-EV picks lifts PF by only ~2-3%. The next-tier drags compound:

| System | n | WR | PF | Total PnL% | Status today | Recommendation |
|---|---:|---:|---:|---:|---|---|
| `kimi_signal_tracking` | 175 | 32.6% | **0.26** | **−958.50** | active | **Ban candidate** — worse than `st_fear_greed_contrarian` (`-958` vs `-182`). Not yet on any kill list. |
| `claude_gainer_st` (parent of #835's strat) | 637 | 35.2% | 0.67 | −155.18 | post-PR-#835 partial fix | Re-evaluate the rest of this system's strategies after #835 lands. |
| `alpha_engine_fast` | 267 | 39.7% | 0.62 | −127.58 | active across 7 classes | **Per-class allowlist** (parallel to PR #836's `SOURCE_SYSTEM_BLOCKLIST_BY_CLASS`). |
| `cta_replicator` | 147 | **8.8%** | 0.66 | −3.05 | active | EQUITY/COMMODITY/FOREX touch. WR 8.8% is far below random. **Ban.** |
| `crypto_winners` | 50 | 34.0% | 0.58 | −31.95 | active | Below n=100 floor for sizing decisions; flag for shadow-probation. |

**Net total drag: -1276 pp across 1276 picks** — and that's just the n≥50 systems with PF ≤ 0.7. The class-level PF lift from removing all five (vs. just one) is roughly proportional. The mass is in the cumulative drag, not any single strategy.

The doc-friendly action is **PR #2's pattern at scale**: extend `SOURCE_SYSTEM_BLOCKLIST_BY_CLASS` (already shipped in [PR #836](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/836)) to cover these five over a sequence of small PRs, each one anchored to its own n / WR / PF evidence. Same gate, same exit_reason, no new module.

---

## 3. Decay watchlist — already surfaced, never acted on

`audit_dashboard/data/dashboard_data.json::hf_decay_watchlist.rows` has **10+ strategies with bt-vs-fwd WR decay between -22pp and -31pp**. Top 5:

| Strategy | bt_wr | fwd_wr | Decay | bt_n | fwd_n |
|---|---:|---:|---:|---:|---:|
| `crypto_soc_proxy_decoupling_a03_v1` | 66.0% | 34.4% | **-31.6pp** | 79 | 64 |
| `crypto_soc_mtf_orb_pivots_a10_v1` | 51.0% | 20.7% | -30.3pp | 47 | 29 |
| `crypto_donchian_atr_breakout_retest_v1` | 52.0% | 23.8% | -28.2pp | 21 | 21 |
| `crypto_soc_vol_expansion_index_a03_v1` | 62.0% | 36.0% | -26.0pp | 45 | 25 |
| `crypto_soc_regime_filters_a03_v1` | 66.0% | 40.4% | -25.6pp | 73 | 47 |

All from the `baby_strats` source system. **`hf_threshold_a: true`** on every row means the dashboard's own decay-detection heuristic has flagged them. **No automated reaction.**

This is exactly the gap [PR #837](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/837) tries to close — but #837's trigger is `performance_alerts[*].type == STRATEGY_DEGRADATION` (a different alert pipeline). Recommendation:

- Either **extend #837's `_apply_alert_shadow_demotion()` to also read `hf_decay_watchlist.rows` where `hf_threshold_a: true`** — that picks up these 10+ rows automatically.
- Or ship a **sibling helper** `_apply_decay_watchlist_demotion()` that's identical-shape but reads from the decay path. Keeps the two demotion criteria separable for ops triage.

Either way the change is small (~30 lines) and the env-flag pattern already established by #837 carries over.

---

## 4. Industry-standard moves not yet wired

The 2026-04-27 hedge-fund review lists five industry plays we don't run. Status as of today:

| Industry play | What it does | Our status | Wire-up scope |
|---|---|---|---|
| **Vol-targeting at portfolio level** | Renaissance/Two Sigma cap annualised vol at 10–15%. CRYPTO MDD 178% is the proof we don't. | Not wired. `volatility_target` block in `dashboard_data.json` is informational only. | Position-sizer change — touches `regime_position_sizer.py` + `smart_picks_engine.py` Kelly application. **Medium PR.** |
| **Risk-parity per class** | Allocate by Sharpe, not WR. EQUITY Sharpe 0.1265 is 2.7× CRYPTO's 0.0465 → ~70% of risk budget should be EQUITY today. | Not wired. We size by class WR thresholds, not Sharpe weights. | New allocator module + caller change. **Larger PR — gate behind env first.** |
| **Walk-forward consistency gate** | Don't size up a class with OOS consistency < 50%. COMMODITY 34.8% / FOREX 48.4% would auto-throttle. | Data exists at `walk_forward_by_class[*].oos_consistency`; no consumer reads it for sizing. | One-line gate addition to `passes_smart_gate` / `passes_active_gate`. **Small PR.** |
| **Regime overlay for sizing** | Reduce size in unfavorable regime. `regime_terminal` source exists but doesn't alter Kelly multipliers. | Not wired. | New regime-aware multiplier in sizer. **Medium PR.** |
| **Single-source concentration cap** | Hedge-fund standard: no single source > X% of class volume. ETF currently has `kimi_riseoftheclaw` doing 95% of n. | Not wired. | New per-class source-share monitor + cap. **Medium PR.** |

Every one of these is a **per-class sizing/allocation lever** — they don't kill any strategy, they re-weight what's already running. Exactly the user's framing.

---

## 5. Recommended next-shipping order

Building on the 5 PRs already open today (#835/836/837/839/840), the next batch to consider:

1. **Walk-forward consistency gate** (smallest, biggest leverage). Adds one read of `walk_forward_by_class[*].oos_consistency` into the smart-gate pass. Throttles COMMODITY (34.8%) and FOREX (48.4%) automatically without banning any strategy. Same default-OFF env flag pattern as #837.
2. **Decay-watchlist auto-demote** (extend #837 or sibling). Reads the 10+ rows already in the dashboard and routes them through existing shadow-probation. Pure wire-up.
3. **Drag triage batch** (sequential) — `kimi_signal_tracking` first (it's the worst). Each in its own PR with its own evidence.
4. **Per-source concentration cap.** ETF over-relies on one source. CRYPTO over-relies on bad systems. Single config knob protects both classes.
5. **Vol-target + risk-parity** — the bigger architecture moves. Worth a design doc before code.

Items 1, 2, 3 are surgical and shippable in the same week. Items 4-5 are the foundation for the next 90-day plan.

---

## Cross-references

- **Hedge-fund review (charter source):** `reports/hedge_fund_performance_review_summary_2026_04_27.md` + `reports/hedge_fund_performance_review_detailed_2026_04_27.md`
- **Strong-strategy snapshot:** `updates/strong_strategy_per_asset_class_2026-04-20.md`
- **Mutation-before-kill protocol:** `docs/MUTATION_THREE_AXIS_PROTOCOL.md`
- **Investigation-before-kill checklist:** `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`
- **Live PRs from 2026-05-05 audit:** #835 (CRYPTO ban), #836 (COMMODITY block), #837 (auto-shadow-demote), #839 (hyro bridge regen), #840 (hyrotrader SL/TP gate)
- **Diagnosis history:** `CLAUDES_DIAGNOSIS.MD`, `REVIEWFORBUFF.MD`, `REVIEWFORBUFF_V2.MD`
