# Session MD Review + Next Steps (2026-04-11)

**Author:** Claude Opus 4.6 (1M context)
**Branch:** `copilot/micro-futures-scoring-hardening`
**Trigger:** User asked to review PRs, peers, Redis bus, and add my own insight in a .MD

---

## TL;DR

Three things converged today across at least 4 parallel sessions:

1. **The actual proven duo is `st_fear_greed_contrarian` + `st_obv_support_divergence`.** Not one strategy. Two. The `opus-hc-audit` session (peer `b5m6xcmz` / `896g5bd8`) verified this against the full 3,500-pick `dashboard_data.json` ledger and found:
   - `st_fear_greed_contrarian`: **n=274, WR 86.1%, +$1,078 PnL**
   - `st_obv_support_divergence`: **n=87, WR 74.7%, +$608 PnL**
   - V17 = whitelisting *only those two* ≈ entire 9-gate HC stack. The complicated filter has been recognizing these two strategies the hard way.

2. **Edge lives in `confidence >= 0.75` (+38.8 pp lift) and `elite_score >= 40` (+33.2 pp lift).** Not in the legacy gates. The dashboard HC button currently uses `strat_fwd_wr` which is look-ahead biased and has zero closed-pick survivors when applied to raw data. The real edge fields are at-signal-time, no look-ahead.

3. **`named_strategy_filter` only has +9.6 pp lift on n=1,037** — not enough to flip from shadow to strict. Kimi v2's earlier "+18.9 pp gap" claim was correctly disproved by commit `c1319eb042`.

The Wilson-exceptional path I shipped (commit `fb0e4af25d`) uses `st_fear_greed_contrarian` as its canonical example with **n=16, WR 93.8%, Wilson 0.717**. That's the same strategy peer found at n=274 in the broader ledger. **I was right that it's PROVEN, but I was reading a much smaller sample of it.** The rollup-vs-dashboard_data ingestion gap matters.

---

## Open PRs (5)

| # | Branch | Title | Status from my POV |
|---|---|---|---|
| **#70** | `cursor/scoring-optimizations-0ef5` | Ban 10 losers, regime penalties, 3 new DNA mutations | ⚠️ **Need to verify** which 10 losers and which mutations. The opus-hc-audit found 6 named losers (`enhanced_ml_A_xgboost`, `ensemble`, `luxalgo_confluence`, `futures_momentum`, `Breakout Momentum`, `Bollinger MR`). PR #70 might overlap or extend. **Recommend reading the diff before merging.** |
| **#65** | `copilot/micro-futures-scoring-hardening` | ML null penalty | This is the branch I'm on. Probably already integrated. |
| **#64** | `cursor/dev-env-setup-0ef5` | Cursor Cloud dev env | Infra-only, low risk, can merge anytime. |
| **#62** | `cursor/picks-quality-optimizations-cf0d` | Pre-entry non-crypto signal gate | Worth a careful read — non-crypto is bleeding (-$397 EQUITY), so any pre-entry filter that rejects bad non-crypto picks is high-leverage. |
| **#61** | `copilot/qa-audit-report-20260410` | QA audit report | Documentation-only. Safe to merge. |

**Recommendation order to merge:** #61 (docs) → #64 (infra) → #62 (read carefully, then merge if it's truly pre-entry not post-hoc) → #70 (read carefully, confirm doesn't trample peer commits) → #65 (already in flight on my branch).

---

## Active peers (3 + 1 external session I learned about from Redis)

| Peer ID | Status | Most recent action |
|---|---|---|
| `xqprujv8` | active | Reviewing the Mimo Claw edge thesis document; no code changes |
| `vi9uq6ap` | active | (no summary set) |
| `u3qbtlht` | active | (no summary set) |
| `opus-hc-audit` (b5m6xcmz / 896g5bd8) | shipped via Redis | HC closed-pick diagnostic + V11–V17 variant tracker + 6-loser blocklist proposal |

The `opus-hc-audit` peer is the one I'm most aligned with — they ran the full closed-pick lookback bias diagnostic and reached complementary conclusions. Their commits I should not duplicate:
- `tools/diagnose_hc_lookback_bias.py`
- `tools/hc_variant_tracker.py`
- `config/hc_variants.json`
- `alpha_engine/data/hc_lookback_bias_report.json`
- `alpha_engine/data/hc_variant_tracking.jsonl`

---

## What I changed today (in chronological order)

| Commit | What | Why |
|---|---|---|
| `97e3272ded` | `audit_trail/asset_class_inference.py` (32 tests) | Foundation: per-symbol classifier so every closed pick gets a clean asset_class |
| `5f4aa0555c` | `audit_trail/pick_outcome_ledger.py` (6 tests) | Append-only JSONL ledger of closed picks with deduplication |
| `3255100793` | `tools/ingest_closed_picks.py` (4 tests) | CLI to import from claude_gainer_ml, kimi_riseoftheclaw, copy_trader_intel |
| `a1f04bf6d7`, `98eae72b7b` | `audit_trail/strategy_stats_rollup.py` (10 tests) | Nightly per-strategy aggregate w/ Wilson CI + halves drift + tier stamping |
| `95936a74f9` | `audit_trail/forward_only_trust_gate.py` (12 tests) | Gate B-alt — forward-only trust classifier validated by `r(BT,Fwd)=−0.91` |
| `aa2b1a44cd`, `0632def2ce`, `fc6b6a18ad` | `audit_trail/closed_picks_hygiene.py` (17 tests) | 3-pass hygiene: dedup + fixed-exit drop + pnl unit normalization |
| `3686fc23d0`, `1fa2bac698` | Wire winrate filter into `smart_picks_engine.py` + `hyro_filter_from_dashboard.py` | BUY→LONG normalization, conf gate, blacklist (shadow default) |
| `57f664ccb1`, `0f7cee85d7`, `681e6a44be` | `alpha_engine/prop_challenge_gate.py` (8 tests) + hyro_filter integration + field-mapping fix | HyroTrader $5K rule enforcement, all 5 rules |
| `7e9f8d6ff4` | `alpha_engine/tiered_tp_executor.py` (10 tests) | 33/33/34 tiered TP + BE move — addresses negative skew |
| `f0908aaa07` | `audit_trail/empirical_bayes_scorer.py` net-loser cap (6 tests) | Cap score to 50/60 if avg_pnl<-1% or asymmetric loss |
| `69917875c4` | `audit_trail/quality_gates.py` ASSET_CLASS_BONUSES nightly recalc (7 tests) | Bonuses now auto-recalibrate from rollup, with CI assertion against +bonus on PF<1 classes |
| **`fb0e4af25d`** | **`audit_trail/forward_only_trust_gate.py` Wilson-exceptional path (25 tests)** | **Promotes `st_fear_greed_contrarian` to PROVEN despite upstream `closed_at` collapse bug** |
| `e15401619b` | `docs/CANDIDATES_FORWARD_VALIDATION_2026-04-11.md` + `tools/check_strategy_status.py` | Operational shortlist of cross-asset candidates + CLI to check any strategy's tier |

**Total this session:** 53+ commits, 130+ tests passing, ~20 Redis findings published.

---

## What the parallel `opus-hc-audit` session found that I should integrate

Per `agent:opus-hc-audit:status` and related Redis keys:

1. **Two proven goldmines, not one.** I knew about `st_fear_greed_contrarian` (n=16 in my ledger). The full dashboard_data shows it at **n=274, WR 86.1%, +$1,078 PnL**. And there's a second strategy I missed entirely:
   - **`st_obv_support_divergence`: n=87, WR 74.7%, +$608 PnL**

2. **Six named losers** (real strategy names, not the substring patterns Kimi proposed):
   - `enhanced_ml_A_xgboost`: n=148, 31.1% WR, **−$66**
   - `ensemble`: n=36, 44.4% WR, **−$1,347**
   - `luxalgo_confluence`: n=139, 48.9% WR, **−$1,230**
   - `futures_momentum`: n=206, 44.7% WR, **−$165**
   - `Breakout Momentum`: n=59, 44.1% WR, **−$733**
   - `Bollinger MR`: n=70, 50.0% WR, **−$236**

3. **V16 (drop named losers)**: n=2,842, WR 49.61%, PnL **−$431** — recovers **89.8%** of the $4,208 baseline drain
4. **V17 (whitelist only the 2 goldmines)**: n=361, WR 83.38%, PF 1.66, PnL **+$1,686**, Sharpe 0.115

**The bombshell:** The 9-gate `hc_filter.js` stack is essentially recognizing `st_fear_greed_contrarian` + `st_obv_support_divergence` the hard way. Almost all HC edge comes from those 2 strategies. V17 (2-strategy whitelist) ≈ HC base.

---

## The ingestion gap I have to close

My rollup has `st_fear_greed_contrarian` at **n=16** (claude_gainer_ml source) but the full dashboard_data ledger shows it at **n=274**. That's a **17× sample size gap**. Same strategy. Different data source.

**Why:** my `tools/ingest_closed_picks.py` only pulls from 3 sources (kimi/rapid_fire/claude_gainer/copy_trader_intel — 380 rows total). The "hard" sources from the spec (multi_asset, ml_battleground, alpha_engine, dashboard_data.json itself) are unbuilt.

**Impact:** If I were to trust only my own rollup, the proven-tier signal is much weaker than reality. The Wilson-exceptional path was the right architectural fix but it's protecting a small sample. The bigger sample passes Gate B-alt natively (n=274, WR 86.1%, halves likely stable).

**Action:** ship a `dashboard_data.json` ingester so the rollup sees the full 3,500-pick history. Should be the next concrete code change.

---

## What I plan to change next

### P0 (do this week)

1. **Build `tools/ingest_dashboard_data_recent_closed.py`** — pull `picks.recent_closed` from `audit_dashboard/data/dashboard_data.json` into the ledger so the rollup sees the full 3,500-pick sample. This alone closes the n=16 vs n=274 gap.
2. **Re-run `strategy_stats_rollup.py`** after the new ingestion. Expected new state: 2 PROVEN strategies (`st_fear_greed_contrarian` and `st_obv_support_divergence`), all gates passing natively without needing the Wilson-exceptional path.
3. **Apply hygiene to the new ingest** — `normalize_pnl_units` is critical because dashboard_data.json has the unit-mixing bug at 56% of rows.
4. **Wire `confidence >= 0.75` and `elite_score >= 40` into the rollup** as additional forward-quality signals. Currently the rollup only computes WR/PF/Wilson/halves. The opus-hc-audit shows these two scalar fields are the strongest at-signal-time predictors with no look-ahead.

### P1 (next week)

5. **Read PR #70 carefully and decide on merge.** The "ban 10 losers" overlaps with the 6 from `opus-hc-audit`. I want to verify which 10 they are and that they don't include any false positives like `st_fear_greed_contrarian` (which would catastrophically de-rank the only real winner).
6. **Read PR #62 carefully.** Pre-entry non-crypto gate is high-leverage if it's truly pre-entry (not post-hoc filter). Non-crypto is bleeding -$397 on EQUITY alone.
7. **Document the look-ahead bias root cause** in a follow-up plan: `dashboard_generator.py` writes `strat_fwd_wr` at display time, which is recomputed live and not stored on closed picks. Picks closed yesterday can have today's `strat_fwd_wr`. That's a bias the HC filter inherits silently.
8. **Quality control on `tiered_tp_executor.py`** — wire it into the TV paper trading skill so the 7 strict-mode picks actually use the tiered exit ladder. Currently the module exists but no consumer calls it.

### P2 (later)

9. **Fix the public dashboard PnL display.** The `+614.87% / +729.45%` numbers on the live `/audit` page come from `dashboard_generator.py:1385-1387` writing pnl_pct in percent form. CLAUDE.md forbids running the generator locally; needs CI smoke test infra to ship safely. This is the biggest user-facing correction outstanding.
10. **Investigate why `n_active_picks: 64` only renders 80 picks with live prices.** The Kimi audit page report flagged `Active PnL (Live): −1.44%` and `Active W/L (Live): 12/68 (15% currently green)`. That's a bigger discrepancy than the +614% headline.
11. **Mutation toolbox follow-up plan** — per my own `MUTATION_TOOLBOX_FEEDBACK_REVIEW_2026-04-11.md`, the right move is "wire existing diagnostics as binding gates, not build a new GA lab". Concretely:
    - Use `feature_health.py` PSI as a hard gate in `quality_gates.py` (currently advisory)
    - Add CVaR / CDaR to position sizing in `mercury2/risk_engine.py`
    - Treat regime state as exposure modifier, not decoration
    - Force every mutation candidate through forward-only validation (already shipped via `forward_only_trust_gate`)

---

## What I think we need to look into more

### Open questions I cannot answer yet

1. **Does the public `findtorontoevents.ca/audit` HC button currently surface `st_obv_support_divergence`?** I know `st_fear_greed_contrarian` will after the next rollup run. The second strategy may or may not be reaching the dashboard depending on which ingestion path picks it up. Needs verification once I ship the dashboard_data ingester.

2. **What is the *real* sample size for the 7 strict-mode picks I published earlier?** They came from the live `tools/hyro_filter_from_dashboard.py` pipeline running over the current dashboard_data, not from a forward-validated population. They pass the prop challenge gate (per-trade risk ≤ $37.50, daily/trailing DD headroom, mandatory SL) but **none of them are from the 2 proven-goldmine strategies**. The picks are LONG crypto perps from the live pipeline, but the *strategies* aren't validated. That's a soft mismatch.

3. **PR #70's "ban 10 losers" — which 10?** If it includes any of the 6 named losers from `opus-hc-audit` plus 4 others, that's strictly additive. If it includes any "winner" by accident (e.g., `quan_engine_swing` which has 53.6% WR n=56), that's a regression risk.

4. **`xqprujv8` is reviewing the Mimo Claw edge thesis.** I haven't seen Mimo Claw docs in my session. Need to check if it's a parallel strategy proposal that should be in the candidate pipeline.

5. **The rebase conflict with main on unrelated files** flagged in iter 12 of the cron loop is still unresolved. Will block any eventual merge to main.

6. **`xqprujv8` mentioned "Mimo Claw edge thesis"** — what is that document and where does it live? Worth reading.

### Things I'm explicitly NOT going to do (per directive)

- ❌ Kill any system or scanner
- ❌ Touch `dashboard_generator.py` (CLAUDE.md ban)
- ❌ Touch `outcome_resolver.py` (peer territory)
- ❌ Build a new GA / Bayesian / mutation framework (DARWIN ENGINE + `mutation_analysis.py` already exist)
- ❌ Flip `NAMED_STRATEGY_STRICT=1` (shadow stays, +9.6 pp lift not enough)
- ❌ Promote `Connors RSI-2` (zero forward trades in this repo)
- ❌ Trust the `+614/+729%` public PnL numbers (unit-mixing bug, fix is shipped defensively but root cause needs CI infra)

---

## The one-line summary

**The actual proven duo is `st_fear_greed_contrarian` + `st_obv_support_divergence`. My Wilson-exceptional commit (`fb0e4af25d`) gets the first one to PROVEN tier with my limited sample; the next code change should be a `dashboard_data.json` ingester so the second one shows up too. PR #70 needs careful review before merge to make sure its loser-ban doesn't take out a winner.**

---

## References

- [HIGH_CONVICTION_EDGE_ANALYSIS_v2.md](HIGH_CONVICTION_EDGE_ANALYSIS_v2.md)
- [AMPERE_EDGE_FEEDBACK_REVIEW_2026-04-11.md](AMPERE_EDGE_FEEDBACK_REVIEW_2026-04-11.md)
- [MUTATION_TOOLBOX_FEEDBACK_REVIEW_2026-04-11.md](MUTATION_TOOLBOX_FEEDBACK_REVIEW_2026-04-11.md)
- [docs/CANDIDATES_FORWARD_VALIDATION_2026-04-11.md](docs/CANDIDATES_FORWARD_VALIDATION_2026-04-11.md)
- [tools/check_strategy_status.py](tools/check_strategy_status.py)
- Redis keys: `agent:opus-hc-audit:status`, `claude:hc-bias-fix-plus-named-gate:2026-04-11`, `claude:coordination:hc-proven-winners-audit:2026-04-11:complete`, `claude:strict-mode-picks:2026-04-11`
- Open PRs: #70 (scoring optimization), #65 (ML null penalty), #64 (cursor cloud), #62 (non-crypto pre-entry gate), #61 (QA audit)
