# Edge Action Plan + Peer-Review Workflow — `findtorontoevents.ca/audit`

**Date:** 2026-05-06
**Author:** Copilot Task Agent (Claude-class)
**Goal alignment:** Goal #1 — phenomenal performance across ALL asset classes on `/audit` (hedge-fund-grade Tier-2 minimum, Tier-1 long-run target). See `audit_dashboard/template.html:832-870`.
**Inputs synthesised:** ~12 May-2026 reports/updates (full input list in §9 References).
**Status:** PLAN ONLY — no code, no template, no resolver changes. Awaiting peer-review per §8 before any P0 PR.

---

## TL;DR

1. **The four "edge" surfaces on `/audit` claim more than the data currently proves.** `?Guide` overlay, 🔥 HIGH CONVICTION ⭐ button, 🧠 SMART PICKS button, and Verified Alpha tab all reference Score / Trust / FWD-WR thresholds — but the data those thresholds are computed from has a foundation gap.
2. **Foundation gap:** `closed_picks.json` is missing `score / trust_score / smart_score / grade / strat_fwd_wr / trust_tier` for **0/7,645** records (`updates/2026-05-05-round-2-execution.md` Area 8). Every "Score≥X = Y% WR" tooltip is currently unfalsifiable. Until this is fixed, no edge claim on Smart Picks / `?Guide` is verifiable on closed data.
3. **The real edge that *is* visible:** brute-force gate scan of 3,500+ closed picks identified `strat_fwd_wr ≥ 70 & trust_score ≥ 3` → **77.3% WR / PF 14.0 / n=128**. Add `PROVEN/RELIABLE & no_conflict` → **95.5% WR / PF 26+ / n=22**. The Mercury-style combo `(score≥50 & trust≥3)` is only 54.4% WR — coin-flip.
4. **Per-class state (post-resolver-v2 7d clean recompute, `updates/2026-05-05-post-resolver-clean-recompute.md`):**
   - **EQUITY** PF 1.42 / WR 52.8% / n=428 → T2-candidate (PF gap −0.08)
   - **CRYPTO** PF 1.26 / WR 44.8% / n=8,162 → sub-T2; `quan_engine` base drag still firing
   - **COMMODITY** PF 2.08 / WR 48.7% / n=816 → **T2 PF confirmed** (+17% vs pre-fix); lift WR to 50%+
   - **FOREX** PF 0.28 / WR 45.6% / n=1,249 → genuinely sub-floor; mutation-three-axis required
   - **ETF** PF 1.20 / WR 53.4% / n=88 → borderline; n→100 needed
   - **BOND** PF 1.72 / WR 55.6% / n=18 → meets thresholds; n<charter floor
5. **Per-asset R:R band (`reports/rr_band_per_asset_2026_05_04.md`):** COMMODITY 1.0–1.5 = PF 7.99 (with KC=F concentration check). FOREX has no profitable band. **92% of closed_picks tagged `asset_class="UNKNOWN"`** — this is the second foundation gap.
6. **Real-money proof:** today, the answer to "would HIGH CONVICTION picks profit if real money were on them?" is *unprovable* until the two foundation gaps close. §5 below specifies a 14-trading-day paper-trade harness with explicit pass/fail criteria.

---

## 1. Edge surfaces on `/audit` — what each one currently claims

| Surface | Template ref | Today's claim | Data backing |
|---|---|---|---|
| **?Guide overlay** | `audit_dashboard/template.html:983` | "PF > 1.5 with PF CI > 1.0 on `recent_closed`" — Mercury bar | Headline PF/WR/n in `dashboard_data.json::asset_class_health` (post-resolver-v2). **Verifiable.** |
| **🔥 HIGH CONVICTION ⭐** | `audit_dashboard/template.html:1162` | "Forward (FWD WR) + score + trust gates"; only crypto/equity/forex in strict mode; tooltip claims **82% WR** at score≥70 (`:1153`) | Mostly verifiable on the `picks.recent_closed` cohort returned by `dashboard_generator.py`. **Tooltip's 82% WR figure is currently unfalsifiable on closed data** (foundation gap §3.1). |
| **🧠 SMART PICKS** | `audit_dashboard/template.html:1160` | Live-feed overlay; tooltip *itself* admits: "closed-pick analysis shows the underlying confluence/score fields are missing from most historical records, so the Smart Picks filter cannot be verified as an edge on closed data" | None on closed data until §3.1 fix. Live overlay only. |
| **Verified Alpha** | `audit_dashboard/template.html:1161` | Prediction-market + audited pro-trader rows | `dashboard_data.json::verified_alpha`; only consensus rows reach active picks (`prediction_market_agents/orchestrator.py:377-393`). **Verifiable, narrow.** |
| Smart Picks tab | `audit_dashboard/template.html:1186` | Multi-factor (RSI / volume / momentum / Genesis / sector) | Live snapshot; closed-data verification blocked by §3.1 |
| MAJOR GOAL banner | `audit_dashboard/template.html:832-870` | Per-class PF/WR/n with tier colour coding | Sourced live from `asset_class_health`. **Verifiable.** |

**Implication:** the strongest verifiable edge surface today is the **MAJOR GOAL banner + per-class headline PF/WR/n**, not the Smart Picks / Score tooltips. The HIGH CONVICTION button is structurally correct (gates work) but its 82-% WR tooltip is currently unaudited on closed data.

---

## 2. What the data actually proves — the edge inventory

### 2.1 Real high-conviction gate (Round-2 brute-force scan)

Source: `updates/2026-05-05-round-2-execution.md` Area 9, scan of 3,500+ closed picks.

| Gate | n | WR | PF | Verdict |
|---|---|---|---|---|
| `score≥50 & trust≥3` (Mercury) | ~500 | 54.4% | 2.35 | Overhyped — only ~4pp above coin flip |
| **`strat_fwd_wr≥70 & trust_score≥3`** | **128** | **77.3%** | **14.0** | **REAL high-conviction gate** |
| `strat_fwd_wr≥70 & PROVEN/RELIABLE & no_conflict` | 22 | 95.5% | 26+ | Super-golden (small n) |
| `consensus_in_strat & fwd_wr≥60` | 111 | 88.3% | 12.96 | Very strong |

**Action implication:** the HIGH CONVICTION button's gate path should default to `strat_fwd_wr≥70 & trust_score≥3` (already wired via `conviction_stack.py:min_forward_wr_pct=50.0` / `min_forward_wr_pct_strict=55.0`). The **70 strict threshold needs to be promoted from override to default** once §3.1 is fixed and the cohort can be audited continuously.

### 2.2 Per-class state — post-resolver-v2 (2026-05-05 7d clean recompute)

| Class | PF | WR | n | Tier | Δ vs pre-fix | Top driver |
|---|---|---|---|---|---|---|
| **COMMODITY** | **2.08** | 48.7% | 816 | T2 PF ✓ | **+0.30 (+17%)** | resolver-v2 reclassified noise-WON → FLAT correctly |
| **EQUITY** | 1.42 | 52.8% | 428 | T2-cand | +0.01 | `signal_validation` 63% WR / PF 2.58 |
| **BOND** | 1.72 | 55.6% | 18 | thresholds ✓ | 0 | n<charter; FRED scanner cron pending |
| **CRYPTO** | 1.26 | 44.8% | 8,162 | sub-T2 | +0.01 | drag: `quan_engine` base PF 0.66 (~21% vol), `unknown` PF 0.55, `kimi_signal_tracking` blocked |
| **ETF** | 1.20 | 53.4% | 88 | borderline | −0.04 | n→100; mostly cross-class via `alpha_engine` |
| **FOREX** | 0.28 | 45.6% | 1,249 | sub-floor | +0.01 | genuine losses; not resolver noise; needs §7 P1-B |

**Source:** `updates/2026-05-05-post-resolver-clean-recompute.md` §2.

**Diverging windows for the same class** (`HOURLY_AUDIT_2026-05-05_04Z.md` §2):

| Class | 24h PF | 7d PF | 30d PF | Long-run PF | Note |
|---|---|---|---|---|---|
| EQUITY | 1.76 (n=6) | 1.08 (n=30) | **3.05 (n=126)** | 1.42 | 30d window post-`goldmine_6x` cleanout |
| CRYPTO | 2.04 (n=90) | 1.65 (n=607) | 1.36 (n=1,499) | 1.27 | 7d trending up after PR #694 + #683 |
| FOREX | 0.62 | 0.41 | 0.66 | 0.28 | 7d improving from PR #687/#692; still catastrophic |
| COMMODITY | 1.42 | 1.30 | 0.89 | **2.11** | ⚠️ 30d sub-1 — `futures_momentum` regime change candidate |

The page surfaces both `asset_class_health` (long-run, headline) and `hf_stats.by_asset_class` (recent 60–90d). They diverge — for sizing decisions, weigh the recent panel; for strategy validation, the long-run.

### 2.3 Per-asset R:R bands (`reports/rr_band_per_asset_2026_05_04.md`)

| Asset | Band | n | WR | PF | Verdict |
|---|---|---|---|---|---|
| **COMMODITY** | 1.0–1.5 | 72 | **84.7%** | **7.99** | Genuinely profitable — concentration check pending (KC=F drives 147% of class PnL per super-swarm) |
| EQUITY | 1.5–2.0 | 25 | 40.0% | 1.11 | Marginal |
| FOREX | 1.0–1.5 | 251 | 27.1% | 0.37 | Loss-making |
| FOREX | 1.5–2.0 | 198 | 23.7% | 0.35 | Loss-making (worst) |
| FUTURES | 1.5–2.0 | 31 | 0.0% | 0.00 | Halt-worthy |
| UNKNOWN | 1.5–2.0 | 3,561 | 27.1% | 0.36 | The big bad cohort — 76% of all data |

**Action implication:** withdraw any global R:R hard gate; replace with per-asset table (Option C from the rr_band reaudit) once §3.2 (asset-class tagger) is fixed.

### 2.4 Verified-alpha edge (already wired, narrow)

Per `prediction_market_agents/orchestrator.py:377-393` and `alpha_engine/copy_trader_bridge.py:319-369`:
- Only **consensus** prediction-market signals reach active picks (whale, momentum, Kalshi raw stay research-only).
- Non-crypto copy-trader rows are rejected before active_picks (only crypto USDT pairs pass).
- This is correct conservatism but means the Verified Alpha button surface is small.

---

## 3. Foundation gaps that invalidate edge claims

### 3.1 Closed-picks score fields 0% populated — **THE blocker**

| Field | Populated | Null |
|---|---|---|
| `score` | 0 / 7,645 | 100% |
| `trust_score` | 0 / 7,645 | 100% |
| `smart_score` | 0 / 7,645 | 100% |
| `grade` | 0 / 7,645 | 100% |
| `strat_fwd_wr` | 3 / 7,645 | 99.96% |
| `trust_tier` | 3 / 7,645 | 99.96% |

Source: `updates/2026-05-05-round-2-execution.md` Area 8.

**Root cause** (Item A in `updates/2026-05-05-swarm-mediated-action-plan-claude-opus-4-7.md`): fields are computed at signal time on `active_picks.json`, but the active→closed migration in `alpha_engine/outcome_resolver.py::resolve_outcomes` only writes `exit_price / exit_date / status / pnl`. The score fields are dropped at close.

**Why this kills every edge claim on closed data:**
- `?Guide` Mercury PF claims still hold because they're computed on PnL, not score bands.
- HIGH CONVICTION button's 82-% WR tooltip (template.html:1153) cannot be re-derived from `closed_picks.json`.
- Smart Picks tooltip explicitly admits the gap.
- Round-2's brute-force scan (§2.1) was run against a cohort that **had `strat_fwd_wr` populated** — most plausibly `dashboard_data.json::picks.recent_closed` (which retains the score fields the close-handler drops) or a join of active+closed snapshots. The headline `closed_picks.json` count of `strat_fwd_wr` populated rows is **3 / 7,645**. The 77.3% WR / PF 14.0 / n=128 figure is therefore a *directionally* trustworthy finding from a different / wider cohort, **but cannot today be reproduced from `closed_picks.json` alone**. P0-A fixes this by making `closed_picks.json` itself the canonical cohort.

**Swarm-consensus verdict** (deepseek + cerebras + xai, run `swarm_runs/run_20260505T011655Z`): SHIP-A is unanimous lowest-risk highest-impact. See §7 P0-A for QA gates.

### 3.2 Asset-class tagger 92% UNKNOWN — second foundation gap

| asset_class | rows | % of `closed_picks.json` |
|---|---|---|
| UNKNOWN | 6,886 | 92.2% |
| FOREX | 449 | 6.0% |
| FUTURES | 31 | 0.4% |
| EQUITY | 28 | 0.4% |
| COMMODITY | 74 | 1.0% |
| CRYPTO | 3 | 0.04% |

Source: `reports/rr_band_per_asset_2026_05_04.md` §"Data quality note".

**Implication:** `asset_class_health` numbers in §2.2 are computed on the `dashboard_data.json::picks.recent_closed` cohort (which *does* have asset_class), not on raw `closed_picks.json`. The disagreement between these two surfaces is precisely what `audit_dashboard/template.html:856-860` warns about ("Two PF/WR figures may appear per class on this page"). Fixing the tagger collapses the two surfaces into one.

**Likely fix site:** `audit_trail/dashboard_generator.py` source-system normalize path, or a new `audit_trail/asset_class_tagger.py` that runs on resolver output. Investigation pre-PR.

### 3.3 R:R "INVERTED" comment vs live tooltip

`audit_trail/quality_gates.py:2492-2511` carries a comment claiming the historical R:R relationship was inverted (high R:R picks have lower WR). The live `/audit` page tooltip claims **R:R≥2.0 = 58% WR PF 3.06**. These two are not necessarily contradictory (one is system-wide aggregate; the other is the post-gates cohort), but they look contradictory on the page. **Action:** re-run `tools/mutation_analysis.py` against the current `closed_picks.json` and either update the comment or update the tooltip — but ship a definitive document either way.

### 3.4 Pre-2026-04-28 picks still labeled with old resolver thresholds

Resolver-v2 (`alpha_engine/outcome_resolver.py:115-126`) ships per-class noise floors (CRYPTO 0.1bp, others 5bp). Picks closed before 2026-04-28 carry the old labels. `re_resolve_historical_v2.py` is pending. Until it ships, `closed_picks.json` is a chimera of two label conventions.

---

## 4. Backtesting + drift-control methodology — what we run today, what's missing

### 4.1 Already in production (good)

- **Walk-forward by class** — `alpha_engine/walkforward_validator.walk_forward_by_class()` (PR #654). Surfaces in `dashboard_data.json::walkforward.by_class` (currently `[]` in the live payload — refresh cadence drift, not a code bug).
- **Per-class noise filter** — resolver-v2 (above).
- **Mutate-before-kill protocol** — `docs/MUTATION_THREE_AXIS_PROTOCOL.md` + `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`. Three axes: signal mutation, position sizing, time-filter. Required for any `BLOCKED_SOURCE_SYSTEMS` expansion.
- **Hourly audit cadence** — `reports/HOURLY_AUDIT_*` files cross-check 24 h / 7 d / 30 d / long-run windows; flags monotonic deterioration (e.g. COMMODITY 30 d 0.89 vs long-run 2.11 = regime alarm).
- **DSR (deflated Sharpe)** — `reports/dsr_audit_with_real_N_2026_05_02.md`.
- **Contrarian consensus / multi-AI gate** — `alpha_engine/contrarian_consensus.py`.

### 4.2 Missing or weak (this is where the action plan adds)

- **OOS Sharpe staleness:** ETF +6.37 OOS Sharpe with decay 10.8 on only 12 folds → likely overfit. Don't size up ETF on Sharpe alone; require n=100+ headline (per `ASSET_CLASS_PERFORMANCE_EVAL_2026_05_03_1310Z.md`).
- **Backtest-to-live drift detector:** no automated job today compares `dashboard_data.json::asset_class_health` headline vs the realised PnL of picks emitted in the same window. §5 specifies one.
- **Closed-cohort score-band auditor:** blocked by §3.1.
- **Symbol-concentration guard for COMMODITY:** §2.3 KC=F drives 147% of class PnL — if the COMMODITY 1.0–1.5 R:R band is also KC=F-concentrated, the headline PF 7.99 is single-instrument fluke.

---

## 5. Real-money proof protocol — would HIGH CONVICTION profit if we put money on it?

**Target audience:** the user's central question.
**Honest answer today:** *We do not know with statistical confidence*, because:
1. Score-band claims are unauditable on closed data (§3.1).
2. 92% of closed picks carry `asset_class="UNKNOWN"` (§3.2).
3. The HIGH CONVICTION button's tooltip (82% WR at score≥70) cannot be reproduced from raw closed data.

What we *can* defensibly say: per-class headlines (post-resolver-v2) → COMMODITY, EQUITY, BOND meet some/all T2 thresholds; CRYPTO, ETF are sub-T2 borderline; FOREX is genuinely sub-floor.

### 5.1 Proposed harness — 14-trading-day paper-trade convergence test

**Mechanism:**
1. Every dashboard refresh (`audit-dashboard.yml` cadence), capture the active HIGH CONVICTION cohort (rows passing `hc_filter.js` gates).
2. Auto-emit them as paper trades on the **TradingView SCALPER paper account** via `.claude/skills/tv-paper-trade/SKILL.md` (already wired). Use the pick's own TP/SL/entry — no override.
3. Hold for the pick's stated horizon (or close on TP/SL hit, whichever first).
4. Daily, compare realised PF/WR on the closed paper cohort vs `dashboard_data.json::asset_class_health` predicted PF/WR for the same class.
5. Per-class acceptance criteria (after 14 trading days, n≥30 per class):

   | Pass | Realised PF within ±20% of predicted **AND** 7-d trend non-negative |
   | --- | --- |
   | Conditional pass | Realised PF within ±35% AND positive cumulative PnL → continue another 14 days |
   | Fail | Realised PF outside ±35% OR cumulative PnL negative → halt sizing for that class; deep-dive (`reports/deep_dive_<class>_*.md` per Goal #1 charter) |

**Why this is the right frame:**
- TradingView paper is forward-only — it cannot be over-fit to.
- It's apples-to-apples with the prediction (same gates, same TP/SL).
- It's cheaper than a backtest in agent-time and gives the user the answer in calendar weeks, not months.
- The acceptance criteria are pre-registered (this document is the registration).

### 5.2 Already-shipped supplementary signals to layer in

- **`signal_validation` template** (CRYPTO PF 1.59 / EQUITY PF 2.58) — port to FOREX, COMMODITY, ETF as sibling strategies.
- **FRED BOND scanner workflow** (`.github/workflows/etf-bond-scanner.yml`, FRED_API_KEY now set) — cron 14:00 Z; should add 3–5 picks/wk to BOND, lifting n from 18 → charter-floor 50.
- **Polymarket / Kalshi consensus** — narrow but verified-alpha; already in active picks via consensus path.

---

## 6. Free-data + AI supplements — already-wired, underused

| Supplement | Wired at | Underused because |
|---|---|---|
| FRED API (BOND signals) | `.github/workflows/etf-bond-scanner.yml` | n=18 → need cron to actually fire daily |
| Polymarket + Kalshi consensus | `alpha_engine/prediction_market_consensus.py` | Only consensus rows reach active picks (correct conservatism); narrow surface |
| `signal_validation` cross-asset edge | Top performer in EQUITY (PF 2.58) and CRYPTO (PF 1.59) | Not yet ported to other classes |
| Hedge-fund libs (`mlfinlab`, `skfolio`, `fingpt`, …) | 21 modules per `WIRE_UP_AUDIT_2026_05_04.md` | **20/21 orphan rate** — imports + tests pass, no callers in production pick path |
| MIT harvest cyclical features | `MIT_QUANT_BIBLE_HARVEST_2026_05_03.md` recommends sin/cos hour encoding for `_forex_session_boost` | Not implemented |
| Regime detection | Various `regime_*.py` modules | Currently offline — 0 trades labeled per `swarm-mediated-action-plan` Item G |

**Action implication:** the highest-leverage free-data move is *not* adding more sources — it's **wiring already-imported modules into the production pick path**. The Wire-Up Rule in `AGENTS.md` exists for this exact reason.

---

## 7. Prioritised action queue

> Each item has: severity, file:line owner, done-criterion, and a peer-review gate. Numbers in parens are evidence sources from §9.

### P0 — Foundation (ship before any new edge claim is made)

#### P0-A — Backfill closed_picks score fields (Item A, swarm-unanimous)
- **File:line owner:** `alpha_engine/outcome_resolver.py::resolve_outcomes` (~L891)
- **What:** preserve `score / trust_score / smart_score / grade / strat_fwd_wr / trust_tier / ml_score / confidence / rr / rr_ratio` from the active record at close-write time. Add idempotent `tools/backfill_closed_pick_fields.py` for historic backfill (joins to `dashboard_data.json::picks.recent_closed` which retains the fields).
- **Done criterion:** new pytest `test_close_path_preserves_score_fields` green; `outcome_resolver` next scheduled run produces non-zero `score` field on ≥80% of new closed records; Playwright spot-check on `/audit` closed-pick tooltip shows non-zero score; backfill script run on historic produces non-empty count.
- **Why P0:** every other edge claim on closed data is unfalsifiable until this lands. Unanimous swarm verdict (`swarm_runs/run_20260505T011655Z`).
- **Risk:** Low. Pure additive write; rollback is single-commit revert.
- **Reference:** `updates/2026-05-05-swarm-mediated-action-plan-claude-opus-4-7.md` §"Item A".

#### P0-B — Fix asset-class tagger (92% UNKNOWN → <5%)
- **Investigation site:** `audit_trail/dashboard_generator.py` source-system normalize, or new `audit_trail/asset_class_tagger.py` running on resolver output.
- **What:** ensure every closed pick gets `asset_class ∈ {CRYPTO, EQUITY, FOREX, COMMODITY, ETF, BOND, FUTURES}` based on symbol + source-system pattern.
- **Done criterion:** UNKNOWN share of `closed_picks.json` < 5%; per-class n on `closed_picks.json` matches `dashboard_data.json::picks.recent_closed` ±2%.
- **Why P0:** unblocks per-asset R:R gating (P1-A), per-asset deep-dives, and accurate `asset_class_health` aggregation.
- **Risk:** Medium — touches the canonical tagger. Behind a feature flag for one cycle.
- **Reference:** `reports/rr_band_per_asset_2026_05_04.md` §"Data quality note".

#### P0-C — `quan_engine` base block (CRYPTO drag)
- **File:line owner:** `alpha_engine/smart_picks_engine.py:215,243` extends `BLOCKED_SOURCE_SYSTEMS`. **Gated by `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` + `docs/MUTATION_THREE_AXIS_PROTOCOL.md`** — do *not* silently kill.
- **Evidence:** `quan_engine` base PF 0.66 on n=314 in `recent_closed` for CRYPTO (`updates/2026-05-05-post-resolver-clean-recompute.md` §4); only `_position` and `_scalp` variants currently blocked.
- **Done criterion:** investigation MD shipped (`reports/strategy_investigation_quan_engine_base_2026-05-XX.md`); 5-experiment mutation grid attempted; if all fail, kill via shadow → block.
- **Projected effect:** CRYPTO PF 1.26 → ~1.30+ (per the closed-without-merge PR #461 analysis).

### P1 — Per-class lift

#### P1-A — Per-asset R:R gate (replace global RR hard gate)
- **File:line owner:** `audit_trail/quality_gates.py` R:R block + reconcile comment at `:2492-2511`.
- **What:** ship Option C from `reports/rr_band_per_asset_2026_05_04.md` — `RR_BAND_BY_ASSET = {COMMODITY:(1.0,1.5), EQUITY:(1.5,2.0), FOREX:None, FUTURES:None, CRYPTO:None}`. Picks with `asset_class=UNKNOWN` pass-through until P0-B lands.
- **Pre-req:** symbol-concentration guard for COMMODITY (verify the n=72 PF 7.99 cohort is not 100% KC=F).
- **Done criterion:** `feat/rr-hard-gate-shadow-2026-05-04` branch repointed and shadow-logged for 14d; promoted to enforce only after non-concentration confirmed.

#### P1-B — FOREX deep-dive (mutation-three-axis)
- **Deliverable:** `reports/deep_dive_FOREX_2026-05-XX.md` per Goal #1 process.
- **Targets:** `kimi_signal_tracking` (PF 0.26, n=177, USDCHF=X concentrated), `ig_contrarian_sentiment`, `myfxbook_retail_contrarian`, `cta_cross_asset_tsmom`, `forex_rsi2_mean_reversion`.
- **Mechanisms:** SHORT-only inverse tests; per-pair gates (post-mutation only); cyclical sin/cos hour encoding for `_forex_session_boost` (per MIT harvest).
- **Done criterion:** report shipped; 5-experiment grid run; per-strategy verdict (mutate / kill / keep with sizing cap).
- **Reference:** `reports/audit_asset_feedback_2026-05-05T0121Z_FOREX.md`.

#### P1-C — `alpha_engine_fast` kill-or-mutate
- **Evidence:** n=358 PF 0.62 −127% PnL (`updates/2026-05-05-swarm-mediated-action-plan-claude-opus-4-7.md` Item D).
- **Process:** investigation MD → mutation 3-axis → kill if all axes fail.

#### P1-D — `signal_validation` template port
- **What:** clone the EQUITY/CRYPTO `signal_validation` strategy (PF 2.58 / 1.59) as siblings for FOREX, COMMODITY, ETF.
- **Pre-req:** P0-B (asset-class tagger).

### P2 — Edge proof + drift detection

#### P2-A — Live-money paper-trade harness (§5.1)
- **Components:**
  - Daily `tools/edge_proof_harness.py` snapshots HC cohort → emits TradingView paper trades via `tv-paper-trade` skill.
  - `tools/edge_proof_compare.py` runs nightly; appends row to `reports/edge_proof_realised_vs_predicted.csv`.
  - 14-day acceptance gate (§5.1 table) drives a daily `/audit` banner + GitHub Issue if any class fails.
- **Done criterion:** 30 days of clean ops + at least one class with statistical convergence (realised PF within ±20% of predicted).

#### P2-B — Backtest-to-live drift detector
- **What:** automated nightly comparison of `walk_forward_by_class()` OOS Sharpe vs realised same-window Sharpe per class.
- **Trigger:** divergence > 1.5 σ → audit dashboard alert.

### P3 — Polish + technical debt

#### P3-A — Verify (and if needed update) the HC legend sentence
- **Status:** the "small-sample edge-validation tier under reconstruction post-2026-04-20 trust-tier correction" sentence flagged in `reports/HC_VERDICT_EVIDENCE_2026_05_03.md` §Claim 2 **no longer appears in `audit_dashboard/template.html`** as of 2026-05-06 (`grep -n "under reconstruction post-2026-04-20" audit_dashboard/template.html` → no match). Likely shipped between 2026-05-03 and 2026-05-06.
- **Action:** confirm with `git log --diff-filter=D -S "under reconstruction post-2026-04-20" audit_dashboard/template.html` which PR removed it; if removal was clean, this item is **DONE — no work needed**. If a different stale wording remains, replace with: "Forward-WR-gated tier (`strat_fwd_wr ≥ 70 & trust_score ≥ 3` cohort: 77% WR / PF 14, n=128)" once P0-A makes the cohort recomputable.

#### P3-B — Wire-Up follow-through on 20 orphan integration modules
- **Reference:** `reports/HEDGE_LIBS_LEVERAGE_AUDIT_2026_04_22.md` (20/21 orphan rate).
- **Constraint:** `AGENTS.md` Wire-Up Rule — every new integration module must include a production caller or be labeled opt-in with a wiring plan.

#### P3-C — Reconcile R:R "INVERTED" comment vs live tooltip (§3.3)

#### P3-D — Re-resolve historical pre-2026-04-28 picks (§3.4)

---

## 8. Peer-review plan

The user's instruction: get this `.MD` peer reviewed via `tools/swarm/` and `.ruflo/` swarms.

### 8.1 TOOLS/SWARM fan-out (deepseek + xai + cerebras, JSON-strict)

```bash
# From repo root, with API keys exported (DEEPSEEK_API_KEY, XAI_API_KEY, CEREBRAS_API_KEY):
python tools/swarm/swarm_run.py \
    --config tools/swarm/examples/edge_action_plan_review_2026_05_06.yaml
```

The YAML lives at `tools/swarm/examples/edge_action_plan_review_2026_05_06.yaml`; it points at the prompt body `tools/swarm/prompts/edge_action_plan_peer_review_2026_05_06.md` which references this very document. Output lands in `swarm_runs/run_<TS>/` with one `<engine>.json` per engine plus `_summary.json`.

**Convergence acceptance (pre-registered):**
- ≥ 2 / 3 engines must agree on the **P0 ordering** (A → B → C).
- Any engine raising a *new* foundation gap not covered in §3 escalates to a `reports/edge_action_plan_peer_review_synthesis_2026_05_06.md` author-merge step.
- Cost cap $0.50; max parallel 3.

### 8.2 RUFLO swarm review (researcher + quant)

```bash
# WSL bridge from Windows host (per RUFLO_SWARM_GUIDE.MD):
wsl bash -c "cd /mnt/c/findtorontoevents_antigravity.ca && \
    python3 .ruflo/orchestrator.py --swarm audit --tier paid \
    --doc updates/2026-05-06-edge-action-plan-and-peer-review.md"

# Or from Linux/macOS directly:
python3 .ruflo/orchestrator.py --swarm audit --tier paid \
    --doc updates/2026-05-06-edge-action-plan-and-peer-review.md

# Output:
ls swarm_runs/ruflo-insights/
cat swarm_runs/ruflo-insights/COMPILED_latest.json | python3 -m json.tool
```

The ruflo `audit` swarm runs `audit_researcher` + `audit_quant` (per `.claude/commands/swarm-ruflo.md`). Tier `paid` uses DeepSeek/Cerebras/xAI/Inception via `tools/swarm/api_consult.py`; tier `free` uses OpenRouter free models via Hermes; tier `hybrid` falls back.

### 8.3 Author-merge step

After both swarms return, synthesise into `reports/edge_action_plan_peer_review_synthesis_2026_05_06.md`:
- 3-engine TOOLS/SWARM verdict on P0 ordering
- 2-agent RUFLO verdict (researcher + quant convergence/divergence)
- Net additions / removals to the §7 queue
- Sign-off: at least one human + one swarm consensus per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` for any P0 that touches gates or kill-lists.

### 8.4 What this document explicitly does NOT do

- It does **not** modify `template.html`, `outcome_resolver.py`, `quality_gates.py`, or any strategy gate.
- It does **not** add new dependencies (Wire-Up Rule).
- It does **not** authorise expansion of `BLOCKED_SOURCE_SYSTEMS` without `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` + 3-AI consensus.
- It does **not** promote any class to "real-money sized" without §5.1 acceptance criteria met.

---

## 9. References

| # | File | Used for |
|---|---|---|
| 1 | `reports/HOURLY_AUDIT_2026-05-05_04Z.md` | §2.2 24h/7d/30d windows |
| 2 | `reports/HC_VERDICT_EVIDENCE_2026_05_03.md` | §1 HC button reality check; §7 P3-A legend fix |
| 3 | `reports/ASSET_CLASS_PERFORMANCE_EVAL_2026_05_03_1310Z.md` | §2.2 per-class state |
| 4 | `updates/2026-05-05-post-resolver-clean-recompute.md` | §2.2 post-resolver-v2 numbers; §3.4 |
| 5 | `updates/2026-05-05-swarm-mediated-action-plan-claude-opus-4-7.md` | §3.1 Item A swarm verdict; §7 P0-A QA gates |
| 6 | `updates/2026-05-05-round-2-execution.md` | §2.1 real HC gate; §3.1 score-field gap |
| 7 | `reports/audit_asset_feedback_2026-05-05T0121Z_*.md` | per-class GPT-5.5 verdicts; §7 P1-B |
| 8 | `reports/rr_band_per_asset_2026_05_04.md` | §2.3 per-asset R:R; §3.2 92% UNKNOWN; §7 P1-A |
| 9 | `reports/HEDGE_FUND_PHASE0_ACTION_PLAN_2026_05_02.md` | 9/13 emergency items already done baseline |
| 10 | `reports/dsr_audit_with_real_N_2026_05_02.md` | §4.1 DSR cadence |
| 11 | `reports/MIT_QUANT_BIBLE_HARVEST_2026_05_03.md` | §6 cyclical features |
| 12 | `reports/WIRE_UP_AUDIT_2026_05_04.md` | §6, §7 P3-B orphan rate |
| 13 | `reports/super_swarm_synthesis_2026_05_04.md` | §2.3 KC=F concentration alert |
| 14 | `audit_dashboard/template.html:832-870, 983, 1146-1186, 1230-1260` | §1 surface map |
| 15 | `alpha_engine/outcome_resolver.py:115-126` | §3.4 per-class threshold table |
| 16 | `prediction_market_agents/orchestrator.py:377-393` | §2.4 verified-alpha consensus path |
| 17 | `alpha_engine/copy_trader_bridge.py:319-369` | §2.4 non-crypto rejection |
| 18 | `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` + `docs/MUTATION_THREE_AXIS_PROTOCOL.md` | §7 P0-C, P1-B gating |
| 19 | `RUFLO_SWARM_GUIDE.MD`, `.claude/commands/swarm-ruflo.md` | §8.2 |
| 20 | `tools/swarm/swarm_run.py`, `tools/swarm/examples/asset_class_audit.yaml` | §8.1 invocation pattern |

---

## 10. Sign-off

This is a **planning document**. No code changes accompany it; the deliverables are this `.MD`, the swarm prompt at `tools/swarm/prompts/edge_action_plan_peer_review_2026_05_06.md`, and the swarm config at `tools/swarm/examples/edge_action_plan_review_2026_05_06.yaml`.

The author (Copilot Task Agent) recommends **P0-A (closed_picks score backfill) ships first**, on swarm-unanimous evidence, with the QA gates from `updates/2026-05-05-swarm-mediated-action-plan-claude-opus-4-7.md` §"QA gates". Once §3.1 + §3.2 close, every other action item in §7 becomes verifiable on closed data, and the §5.1 real-money paper-trade harness can begin its 14-trading-day clock.

— end —
