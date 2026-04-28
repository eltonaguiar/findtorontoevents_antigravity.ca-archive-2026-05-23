# UEPS Final Synthesis & Action Roadmap — 2026-04-28

**Author:** Claude Opus 4.7 (1M ctx)
**Aligns with:** CLAUDE.md MAJOR GOAL #1 (phenomenal /audit performance, n≥100 floor, Tier 2 thresholds)
**Status:** Research complete (12 agents, 14 .md artifacts). Roadmap below.

> **Execution update (2026-04-28, Cursor integration sprint):**
> - Landed resolver blocker on UEPS branch via cherry-picks:
>   - `154e62b0bc` (bar-replay TP/SL + asset-class-gated WIN threshold)
>   - `3086ceafcc` (10bp threshold + gap-OPEN + time-stop)
>   - Verification: 68 resolver/compat tests passing.
> - Fixed stale IONQ active-pick anomaly fields (`unrealized_pnl_pct`, `high_water_mark`) in `alpha_engine/data/active_picks.json`.
> - Applied TP/SL sensitivity rollout in `alpha_engine/data/adaptive_tp_sl.json` for prioritized SL-tightening strategies (research/17).
> - Added regression guards:
>   - `tests/test_adaptive_tp_sl_tuning_2026_04_28.py`
>   - extra dedup/tooltip assertions in `tests/test_ueps_dashboard_integration.py`
> - Added reproducible artifact probe:
>   - `tools/check_subsecond_closes.py`
>   - `research/20_mega_mutation_artifact_2026_04_28.md` (current ledger: no reproducible sub-1s closes).
> - Updated guide snapshot values in `updates/2026-04-12-user-guide-optimal-filters.md`
>   for Crypto confidence drift and ETF reclassification.
> - P2 scaffolding landed:
>   - `alpha_engine/value_screener.py`: optional soft SafetyGate scoring path
>     (`use_soft_safety_gate`, sigmoid floor), default OFF so baseline behavior is preserved.
>   - `alpha_engine/asset_class.py`: `ASSET_CLASS_MAP_MEME_TO_CRYPTO`
>     safe switch (default ON) for staged unmap rollout.
>   - Regressions: `tests/test_value_screener.py`, `tests/test_asset_class.py`.
> - P3 wiring landed:
>   - `alpha_engine/forward_validator.py` now updates
>     `symbol_strategy_stats` incrementally from `newly_closed` picks each cycle.
>   - New module `alpha_engine/ueps_consensus_layer.py` with configurable
>     6+ system overcrowding penalty.
>   - `alpha_engine/value_screener_runner.py` now applies consensus penalty
>     metadata/scoring through production UEPS runner path.
>   - Regressions: `tests/test_forward_validator_symbol_strategy_wire.py`,
>     `tests/test_ueps_consensus_layer.py`, and updated `test_value_screener_runner.py`.
> - P3 skyrocket opt-in wire landed:
>   - `alpha_engine/value_screener_runner.py` supports `enable_skyrocket`
>     + injectable `skyrocket_provider`, default OFF.
>   - Normalizes detector picks into active-pick shape and appends when enabled.
>   - Regressions cover default-off and opt-in enabled flows.
> - P3 low-edge deprecations landed:
>   - Added to canonical retired blocklist (`alpha_engine/strategy_blocklist.py`):
>     `volume_spike_breakout`, `ml_enhanced_TRXUSDT_1d_B_lightgbm`,
>     `ml_enhanced_APEUSDT_1d_D_ensemble_stack`.
>   - Evidence trail references TP/SL sensitivity report where all remain PF<1
>     even under optimal SL-tightening.
>   - Regression guard: `tests/test_strategy_blocklist_low_edge.py`.
> - P3 sports orphans disposition landed:
>   - Explicitly parked 4 orphan sports modules with phased wiring plan in
>     `updates/2026-04-28-sports-orphans-wiring-plan.md`.
>   - Added production-scanner note linking to the plan to prevent silent orphan drift.
> - P4 dashboard/docs polish landed:
>   - Added Active Picks hero-button semantics block to dashboard guide modal and
>     to `updates/2026-04-12-user-guide-optimal-filters.md`.
>   - Added `ml_enhanced_GROUP` tooltip clarification that FWD N is group-level,
>     not single-symbol.
>   - Fixed tier aggregate WR denominator to include flat outcomes
>     (`wins / (wins + losses + flat)`).
>   - Added thin-sample WR badges (`&#9888; n&lt;30`) with explicit FUTURES
>     100%-on-n=2 warning text path.
>   - Regressions expanded in `tests/test_ueps_dashboard_integration.py`.

---

## What shipped this session

- **`feat/ueps-production-wiring-2026-04-28`** branch (origin):
  - `1c95eec9f0` UEPS 15 phases + 244 tests
  - `8a9e7e8a2b` Wire UEPS into /audit + Performance Charter
  - `1d5574e358` UEPS pick runner + dashboard JSON fetch
  - `4c861fbbec` Quality-tilt weight flip (v1.1: 0.45V/0.55Q)
  - `30684c41b3` Server-side render of UEPS picks via dashboard_generator
- **`fix/outcome-resolver-bar-replay-2026-04-28`** branch (separate):
  - Bar-replay non-crypto resolver (10bp WIN threshold, gap-OPEN fills, 30-bar time-stop)
  - Crypto path UNCHANGED. 52/52 tests pass.

---

## Research artifacts (all on disk)

| # | Topic | Headline finding |
|---|---|---|
| 06 | UEPS methodology critique | SafetyGate brittle; quality-tilt favored; Magic Formula decayed 35% post-pub |
| 07 | Backtest library audit | Use in-house `walk_forward_backtester.py` + `quantstats` optional |
| 08 | Real backtest (28-tickers) | 0.45V/0.55Q wins WR 68.5%/PF 3.11; pooled MaxDD 26.4% (Tier 3) |
| 09 | Cheapo penny-stock methodology | Verdict: Tier 3 in 12mo; soft-gate critical; AUM-capped at $10-20M |
| 10 | Skyrocket + consensus audit | `consensus_accuracy_tracker` shows MORE consensus = WORSE WR (invert ULTRA boost) |
| 11 | /updates page scour | 139 items, 20% orphan; top fix: wire `symbol_strategy_tracker.py` |
| 12 | Meme coin review | DON'T SHIP; `asset_class.py:57` maps "meme"→"crypto" inflating CRYPTO MaxDD |
| 13 | Goldmine pages | 4 sports modules orphan; signal_validation/mega_mutation/rl_agent/claude_gainer Tier-2 buried |
| 14 | Playwright UI audit | mega_mutation 11→7 distinct picks (3 mirror-dupe pairs); 13 UI bugs catalogued |
| 15 | Variant backtester | mega_mutation 9/11 picks have closed_at-entry_time<1sec (synthetic resolutions) |
| 16 | Guide accuracy | 60% drift; "Crypto Conf 0.85-0.90 82% WR" claim now 25% (BROKEN) |
| 17 | TP/SL sensitivity | Tighten SL 0.5× on 11/13 strategies; quan_engine_scalp swings cumulative PnL by +18 |
| 18 | Active picks fate | 1 LIKELY_LOSER (DOTUSDT SHORT); 1 stale price (IONQ from SOFI); 80% no-analog |
| 19 | TRACK/FWD column meanings | copy_pm_comtruise FWD N=40/100% is trader-profile alias, not real forward data |

---

## Convergent findings (multiple agents, high confidence)

### F1. SafetyGate is too brittle
- research/06: cliff effects per Campbell-Hilscher-Szilagyi 2008
- research/09: kills 80% of NCAV/cigar-butt candidates by design
- **Action:** soft-gate sigmoid with floor=0.4 in v1.2 of UEPS composite

### F2. Stops are too wide
- research/17: avg optimal SL = 0.58× original across 13 strategies
- research/17: quan_engine_scalp SL 0.54%→0.27% swings cumulative PnL +18, Sharpe +3.45
- **Action:** push SL multipliers to `alpha_engine/data/adaptive_tp_sl.json` (existing infra)

### F3. CRYPTO MaxDD inflated by hidden meme contamination
- research/12: 10 meme coins (DOGE/SHIB/PEPE/etc.) median MaxDD = −91.3%
- research/12: `alpha_engine/asset_class.py:57` maps "meme"→"crypto" silently
- **Action:** unmap; recompute CRYPTO Tier-2 stats post-removal

### F4. Dashboard FWD/TRACK stats are misleading
- research/14: mega_mutation 11 picks → 7 real (3 mirror-dupes); WR 90.9→85.7%
- research/19: copy_pm_comtruise FWD N=40 is trader-profile alias, not real forward
- research/18: 80% of active picks have no historical analog (≤2 closed trades each)
- **Action:** fix `dashboard_generator.py:12138-12141` alias path; extend headline mirror-dedup to per-strategy

### F5. Buried Tier-2 strategies on /audit
- research/13: signal_validation (n=139, WR 59.7%, PF 2.25), mega_mutation (WR 63.8%, PF 2.7), rl_agent (WR 60.0%, PF 2.54), claude_gainer (WR 56.2%, PF 2.23)
- **Action:** feature on hero cards, not buried in alphabetical grid

### F6. Quality-tilt validated empirically + academically
- research/06: AFP 2019 + HXZ 2022 favor quality-tilt
- research/08: 0.45V/0.55Q won WR 68.5%/PF 3.11 vs 0.55V/0.45Q WR 66.9%/PF 2.87
- **Action: SHIPPED** in commit 4c861fbbec

---

## Action roadmap (P0 → P3)

### P0 — Immediate (production hygiene, low risk)

| # | Action | File | Source |
|---|---|---|---|
| 1 | Cut DOTUSDT SHORT (only LIKELY_LOSER pick) | TV paper + active_picks.json | research/18 |
| 2 | Fix IONQ stale price contamination from SOFI | active_picks.json | research/18 |
| 3 | Extend mirror-dedup to per-strategy History tooltips | `dashboard_generator.py` | research/14 |
| 4 | Add `title="{stratName}"` to truncated strategy spans | `template.html:6389,6417,14679,14685-86,14725-26` | research/14 |
| 5 | Land outcome_resolver bar-replay fix to main | branch already exists | research/06,17,18 |

### P1 — High impact (data quality + edge realization)

| # | Action | Source | Expected gain |
|---|---|---|---|
| 6 | Tighten SL 0.5× via `adaptive_tp_sl.json` for quan_engine_scalp + 10 strategies | research/17 | quan_engine_scalp cumulative +18, Sharpe +3.45 |
| 7 | Fix `dashboard_generator.py:12138-12141` FWD-alias bug | research/19 | Stop reporting trader profiles as forward stats |
| 8 | Update Crypto-Conf 0.85-0.90 modal claim (was 82%, now 25%; edge migrated to 0.80-0.85) | research/16 | Dashboard credibility |
| 9 | Investigate mega_mutation 1-sec close artifact (potential crypto resolver bug) | research/15 + research/14 | Calibration of all crypto WR claims |
| 10 | Move ETF from "What to Avoid" to "Where Edge Is" (now 55.6% WR, PF 1.22, n=81) | research/16 | Open up ETF emitter |

### P2 — Methodology improvements (require backtest validation)

| # | Action | Source |
|---|---|---|
| 11 | Soft-gate SafetyGate (sigmoid floor=0.4) in v1.2 of value_screener | research/06 + research/09 |
| 12 | Unmap "meme"→"crypto" in `asset_class.py:57` + recompute CRYPTO Tier-2 stats | research/12 |
| 13 | Sync PROVEN definition: modal vs `stamp_pick_quality.py:60-64` | research/16 |
| 14 | Feature buried Tier-2: signal_validation, mega_mutation, rl_agent, claude_gainer on /audit hero cards | research/13 |
| 15 | Add thin-sample warning (n<30) to active picks with FWD displayed | research/18 + research/19 |

### P3 — Wire-ups (low priority but real ROI)

| # | Action | Source |
|---|---|---|
| 16 | Wire `audit_trail/symbol_strategy_tracker.py` into `forward_validator.py` close-loop | research/11 |
| 17 | Wire `alpha_engine/strategies/skyrocket_detector.py` into UEPS cheapo emitter | research/10 |
| 18 | Build `alpha_engine/ueps_consensus_layer.py` with 6+ system penalty (per consensus_accuracy_tracker findings) | research/10 |
| 19 | Investigate 4 orphan sports modules (sports_arbitrage_scanner, sports_edge_finder, sports_situational_edge, sports_prediction_market_sync) — MAJOR GOAL #2 | research/13 |
| 20 | Kill volume_spike_breakout / TRX 1d / APE 1d (PF<1 even at optimal SL) | research/17 |

### P4 — Documentation gaps

| # | Action | Source |
|---|---|---|
| 21 | Document 6 hero buttons (HIGH CONVICTION, SMART PICKS, PROVEN ONLY, BEST SCORE, IN PROFIT, VERIFIED ALPHA) in user guide | research/14 |
| 22 | Add `ml_enhanced_GROUP` aggregation tooltip (FWD N=1478 is group, not individual ETHUSDT n=2) | research/19 |
| 23 | Fix W+L vs W+L+F denominator inconsistency on crypto panel | research/14 |
| 24 | Add small-sample badge to FUTURES 100% WR / n=2 tile | research/14 |

---

## What we know FOR CERTAIN now (after 12 independent agents)

1. **0.45V/0.55Q is empirically + academically optimal** for the UEPS composite ✓ SHIPPED
2. **The non-crypto resolver bug at outcome_resolver.py:384-405 is real and fixable** — branch ready
3. **The mega_mutation 90.9% WR is partly an artifact** — 3 mirror-dupes + sub-1-second closes
4. **CRYPTO 178% MaxDD is partly meme contamination** — unmapping should improve
5. **Stops are universally too wide across the system** — 11/13 strategies improve with 0.5× SL
6. **The dashboard's FWD-WR/N stats are misleading** — trader-profile aliases shown as forward data
7. **80% of active picks have no usable historical analog** — closed-pick book skewed toward old strategies
8. **More consensus = worse WR**, not better — the +15 ULTRA-tier boost is INVERTED
9. **Memes don't deserve a tier — they deserve a block** ✗ DON'T SHIP
10. **Cheapo (penny) tier won't reach Tier 2 within 12 months** without soft-gate

## What's STILL UNCERTAIN

- True CRYPTO edge after meme removal + mirror-dedup + 1-sec-close investigation
- Whether the "buried Tier-2" strategies (signal_validation et al.) hold up after the resolver fix re-resolves them
- Whether soft-gate SafetyGate actually helps in backtest (predicted yes, untested)
- Whether wire-up of orphan modules creates downstream brittleness

---

## Recommended next session (P0+P1 only, ~2-4 hours work)

1. Commit P0.3 (mirror-dedup) + P0.4 (title tooltips) — small, low-risk, user-visible
2. Push the resolver-fix branch toward main (P0.5)
3. Apply P1.6 (SL tightening) via adaptive_tp_sl.json — biggest expected gain
4. Apply P1.7 (FWD-alias fix) — biggest user-confusion fix
5. Schedule the v1.1 first emit Mon 06:00 UTC and let it run a week before deciding on v1.2

After 1 week of v1.1 emits, re-evaluate P2 (soft-gate, meme unmap, etc.) with real picks data.

---

## Memory updates suggested

The branch-flip peer automation cron is real (per dashboard wire-up agent + resolver fix agent both reporting it). Future session should either:
- Lock the branch via `git config branch.feat/ueps-production-wiring-2026-04-28.merge ...`
- Use `git worktree add` for isolation (resolver-fix agent already does this)
- Pause the peer automation during multi-agent runs

This was the single biggest friction this session — multiple agents had to retry their writes.

---

*Synthesis complete. 12 research artifacts on disk; 5 commits shipped (UEPS sidecar + wiring + dashboard render + v1.1 weight tuning); 1 separate branch (resolver fix) ready to merge.*
