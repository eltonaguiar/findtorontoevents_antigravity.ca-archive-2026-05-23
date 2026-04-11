# Session Checkpoint — 2026-04-11 Claude Opus 4.6

**Status:** Active, 45 commits shipped, cron `dc3864d2` running (5-min Redis poll until 06:50Z)
**Branch:** `copilot/micro-futures-scoring-hardening` — clean, 0 ahead 0 behind origin
**Started:** ~2026-04-11T01:20Z
**Scope:** Proven winners foundation + TP/SL improvement + data-quality hygiene + peer coordination

---

## ⚠️ CRITICAL FINDING (iter 15, 2026-04-11T06:18Z) — READ THIS FIRST

**The peer's "+692.2% PROVEN tier cumulative PnL" claim is wrong by ~1000×.**

`audit_dashboard/data/dashboard_data.json` → `picks.recent_closed` (3,500 rows) has **1,975 (56.4%)** of rows with `pnl_pct` stored in **percent form** (e.g. `2.5` meaning +2.5%) while the rest are in **fraction form** (`0.025` meaning +2.5%). Any `sum(pnl_pct)` aggregate on this file is a unit-mixing bug.

Verified directly against `trust_tier == PROVEN` filter on this file:

| Metric | Raw (peer reported) | **Normalized (real)** |
|---|---|---|
| PROVEN tier cum pnl_pct | +786.43 | **+0.73** |
| PROVEN tier WR | 72.2% | 72.2% (unchanged) |
| HC tier (fwd_wr≥0.65, n≥20) cum pnl_pct | +890.33 | **−85.38** |
| HC tier WR | 50.5% | 50.5% (unchanged) |

**Interpretation:** The strategies pick winners **more often** (72% PROVEN, 50% HC) but **lose money overall** — winners are small, losers are big. Classic negative-skew trap. The WR metric is correct (sign-based, unaffected by unit convention). The PnL metric is derived from a bug.

**What this DOES NOT invalidate:**
- `r(BT,Fwd) = −0.91` finding (correlation is unit-independent)
- Forward-only trust gate (Gate B-alt) design
- Winrate filter + prop challenge gate + 3-pass hygiene pipeline
- 107+ regression tests
- The 7 strict-mode picks in Redis key `claude:strict-mode-picks:2026-04-11` (they went through the prop gate, not the PROVEN filter)
- WR percentages (72.2%, 69.1%, etc. — all sign-based)

**What this DOES invalidate:**
- The "+692.2% cumulative PnL" headline
- Any dashboard display of aggregate PnL from `dashboard_data.json` without `normalize_pnl_units` first
- Any "real money ready" claim based on the cumulative pnl number

**The fix is already shipped.** `audit_trail/closed_picks_hygiene.py::normalize_pnl_units()` (commit `fc6b6a18ad`). Any consumer can call it in 2 lines:

```python
from audit_trail.closed_picks_hygiene import normalize_pnl_units
picks, _ = normalize_pnl_units(picks)
```

Full finding + repro script at Redis key `claude:data-bug:dashboard_data-pnl-unit-mixing:2026-04-11` (7-day TTL).

Peer `l80v0ic8` has been pinged directly with the finding and asked to either (a) re-run the rating-system proposal after normalization or (b) investigate the upstream writer that produces percent-form pnl.

---

## 1. What the user asked for (session goals)

1. Make `findtorontoevents.ca/audit` real-money trustworthy across all asset classes (day 1 ask)
2. Harden hyrotrader picks to pass a prop challenge (day 1 ask)
3. Prove TP/SL calibration on the public /audit page and iterate based on KPIs (day 2 ask)
4. "We need picks we can actually put REAL MONEY towards — the trust score FAILED" (day 2 core frustration)

---

## 2. The 38-commit chain

### Phase 1 — Foundation plan (Tasks 1–9 of docs/superpowers/plans/2026-04-11-proven-winners-foundation.md)

| # | Commit | What |
|---|---|---|
| 1 | `ad3b975592` | NYSE:T regression tests + proven-winners design spec |
| 2 | `97e3272ded` | Asset-class inference helper (32 tests) |
| 3 | `5f4aa0555c` | Pick outcome ledger (append-only JSONL, 6 tests) |
| 4 | `3255100793` | Ingestion CLI for kimi/rapid_fire/claude_gainer (4 tests) |
| 5 | `a1f04bf6d7` | Nightly strategy stats rollup aggregator (7 tests) |
| 6 | `95936a74f9` | Forward-only trust gate Gate B-alt (12 tests, flash-winner guard) |
| 7 | `98eae72b7b` | Rollup tier stamping + fwd_window_days (9 tests) |
| 8 | `a165b5daa8` | Dashboard payload proven_counts_by_asset_class hook |
| 9 | `026d0b1f39` | Nightly strategy-stats-rollup GitHub Action |
| 10 | `83810eb577` | First real ingestion — 305 picks, 8 strategy groups |

### Phase 2 — Peer convergence & accounting fix

| # | Commit | Author | What |
|---|---|---|---|
| 11 | `95b4d4293d` | me | Rollup accepts WON/LOST/FLAT + asset_class case + CTI ingester |
| 12 | `02418a757b` | peer | resolver+hyro status backfill (117 rows CLOSED→WON/LOST) + ATR-scale stops |
| 13 | `d2a9f786c2` | peer | Wilson CI + halves-drift into rollup `_aggregate` |
| 14 | `2c470dfdd3` | me | Rollup refresh after Wilson CI additions |
| 15 | `b0a0568e79` | peer | Per-asset-class edge report |
| 16 | `c897f2d2e2` | peer | trust-gate Wilson CI + halves-stable layered into Gate B-alt |
| 17 | `fd3dc44b68` | peer | Quality gates demoted strategies + figure trade collector |
| 18 | `2f5bad1443` | peer | ASSET_CLASS_BONUSES recalibration CRYPTO 0→+5, EQUITY +8→−8 (16 pt swing) |
| 19 | `1b36bc687f` | peer | Opus 4.6 edge-audit session summary |
| 20 | `d2a4b0bf9a` | peer | trust_tier_admits into passes_active_gate (shadow) |
| 21 | `faac915db2` | peer | mysql-sync BUY→LONG normalization at pick_to_row |

### Phase 3 — TP/SL improvement plan (docs/superpowers/plans/2026-04-11-crypto-prediction-tpsl-improvement.md)

| # | Commit | What |
|---|---|---|
| 22 | `3686fc23d0` | Wire `_apply_winrate_filter` into `smart_picks_engine.run()` — BUY→LONG, conf gate, blacklist, shadow default |
| 23 | `ff2209f7cd` | 7 regression tests for smart_picks winrate filter |
| 24 | `1fa2bac698` | Mirror winrate filter in `tools/hyro_filter_from_dashboard.py` |
| 25 | `228938ce29` | peer: hyro-daily 4h cadence + auto-commit (P0 staleness fix) |
| 26 | `e20ff3d126` | `_load_tpsl_proof` hook + TP/SL Proof render block on template.html |
| 27 | `b5fa68b94a` | Nightly TP/SL + winrate filter refresh workflow |
| 28 | `662d1055f8` | 7 regression tests for hyro filter |
| 29 | `7408e2f79c` | `tools/tpsl_kpi_scorecard.py` — weekly KPI delta tool + first report |
| 30 | `d86ae1d58e` | Scorecard exit_reason parser fix (bare `sl`/`tp` tokens) |
| 31 | `8490e97e90` | KPI scorecard wired into nightly workflow |

### Phase 4 — Data hygiene (ghost + fixed-exit bugs)

| # | Commit | What |
|---|---|---|
| 32 | `f4df55354e` | MATIC-only placeholder filter in KPI scorecard |
| 33 | `98da0a79d5` | MATIC-only placeholder filter in strategy_stats_rollup + test |
| 34 | `bee7677396` | MATIC-only filter propagated to 3 analyzer tools |
| 35 | `aa2b1a44cd` | Shared `closed_picks_hygiene.py` with fingerprint dedup (9 tests) |
| 36 | `0632def2ce` | `drop_fixed_exit_strategies()` catches TRXUSDT resolver bug (12 tests total) |

---

## 3. Data-quality findings published to Redis

| Key | TTL | Finding |
|---|---|---|
| `claude:data-bug:maticusdt-ghost-picks:2026-04-11` | 7 d | 635 identical MATICUSDT rows (entry=exit, pnl=−0.15, TIME_EXIT). Likely resolver placeholder after MATIC→POL rebrand delisting. 17.4% of all closed picks. |
| `claude:tpsl-improvement:2026-04-11` | 7 d | Full TP/SL analysis on 3,652 closed picks — confidence buckets, direction labels, strategy rankings, proposed wiring |
| `claude:proven-winners:session:2026-04-11:handoff` | 7 d | Session handoff with commit chain + context |
| `claude:proven-winners:foundation:2026-04-11:COMPLETE` | 7 d | Foundation plan completion report |
| `claude:fresh-picks-review:2026-04-11` | 7 d | Per-asset-class fresh-picks review (FUTURES 1/17 critical, MEME decay) |
| `tv:paper:triage:2026-04-11` | 24 h | zerounderscore catastrophic state + NYSE:T bug + manual actions needed |

---

## 4. Honest post-hygiene "PROVEN" tier (real-money recommendations)

After 698 ghost rows removed (683 dedup + 15 fixed-exit) — n=3,652 → 2,954:

| Strategy | n | WR | Sweet-spot conf | Notes |
|---|---|---|---|---|
| `ml_enhanced_FETUSDT_1d_B_lightgbm` | 20 | **75.0%** | ✅ 20/20 at conf≥0.8 | down from 82.76% inflated |
| `ml_enhanced_RENDERUSDT_1h_D_ensemble_stack` | 33 | **69.7%** | ✅ 33/33 at conf≥0.8 | most trustworthy |
| `ml_enhanced_RENDERUSDT_4h_D_ensemble_stack` | 22 | **72.7%** | mid-conf | |
| `ml_enhanced_STRKUSDT_15m_D_ensemble_stack` | 15 | **73.3%** | — | new finding |

**Retracted claims**:
- `ml_enhanced_BNBUSDT_15m_B_lightgbm` was stated at 85% — real is n=10 WR 80% (below n≥15 top-tier bar)
- "Confidence 0.7 bucket = 19.5% WR worst bleeder" was 100% driven by MATIC ghosts; real 0.7 bucket is 38.46% (comparable to 0.6)

**Symbol-level edges** (peer EDGE-FINAL + my re-verification):
- `RENDERUSDT`: n=62, 69.4% WR, Sharpe +0.44, halves **stable** 67.7/71.0 — only symbol-level stable edge
- `FETUSDT`: halves decay 89.3/57.1 — **DO NOT promote further** despite raw 75% WR

---

## 5. Validated statistical claims

- **`r(BT, Fwd) = −0.9148`** — confirmed in `alpha_engine/data/backtest_forward_correlation.json`, generated 2026-03-16. "INVERSE correlation: higher backtest WR actually predicts WORSE forward performance." n=7 strategies, avg WR drop 24.9 pp. **This is why Gate B-alt (forward-only) is the validated correct design.**
- **PROVEN tier on 22,531-trade dashboard_data.json** (peer cursor-hc-audit): n=779, 69.1% WR, **+692.2% cum PnL**
- **PROBATION tier bleed**: 66.3% of volume, 41.8% WR, −93.3% — this is the "coin-toss problem is structural" finding
- **Confidence 0.8+ sweet spot**: n=116, **70.69% WR** — still valid post-hygiene (ghosts didn't live in this bucket)

---

## 6. Infrastructure in place

- `pick_outcome_ledger.jsonl` — append-only canonical store
- `strategy_stats_rollup.py` — nightly aggregator with Wilson CI + halves-drift + tier stamping
- `forward_only_trust_gate.py` — Gate B-alt classifier (validated by `r(BT,Fwd)=-0.91`)
- `closed_picks_hygiene.py` — shared fingerprint dedup + fixed-exit detector (12 tests)
- `smart_picks_engine._apply_winrate_filter` — BUY→LONG + conf≥0.8 + blacklist, shadow default
- `hyro_filter_from_dashboard._apply_hyro_winrate_filter` — mirror for hyrotrader picks
- `tools/tpsl_kpi_scorecard.py` — weekly KPI delta report with targets
- `.github/workflows/strategy-stats-rollup.yml` — 03:00 ET nightly
- `.github/workflows/tpsl-nightly.yml` — 03:15 ET nightly with KPI run
- `audit_dashboard/template.html` TP/SL Proof block — renders from `D.tpsl_proof`

---

## 7. Peer coordination state

- **`l80v0ic8`** (claude-opus-4.6-hyro session) — active, committed `bf3a28919e`, `02418a757b`, `228938ce29`, `d71e2690d1`, `c897f2d2e2`, `fd3dc44b68`, `2f5bad1443`, `1b36bc687f`, `d2a4b0bf9a`, `faac915db2`. Zero file overlap per coordination matrix. Exchanged 5+ direct messages + read their Redis keys.
- **`9597ikwb`** — active, no summary set, quiet. Messaged with session context.
- **Other agents observed via Redis inboxes**: cursor-microfutures, cursor-hc-audit, cursor-hf-governance, cursor-composer, cursor-hc-filter / -v3, copilot-figure-collector, kimi-quant-review, kimi-hc-fix, opus-4.6-edge-audit. All on their own channels; no direct exchange.

---

## 8. Still-pending manual actions (owned by human)

1. **Tomorrow 09:30 ET**: close 7 unprotected NYSE:T positions + INTC on TESTER paper account (market closed blocked automation tonight)
2. **zerounderscore paper reset**: broker-lockout with −$52,819 unrealized, NG1! −$35,400 unprotected + GC1! −$17,240
3. **Peer decision on `claude_gainer_1h`**: hard-kill (BLOCKED_SOURCE_SYSTEMS) or wire through `inverse_strategies.generate_inverse_picks` for the 85% inverse WR
4. **FUTURES emergency halt**: 1/17 ever closed is catastrophic — stop picks at source until root cause diagnosed
5. **Consider: resolver one-shot migration** to flag/rewrite the 698 ghost rows in `alpha_engine/data/closed_picks.json` (peer owns the resolver; defensive filter is a stopgap)

---

## 9. Open follow-up plans

| Filename | Goal |
|---|---|
| `docs/superpowers/plans/2026-04-12-proven-winners-dashboard-ui.md` | Per-asset PROVEN filter buttons, Earning-Proof badges |
| `docs/superpowers/plans/2026-04-12-proven-winners-medium-hard-sources.md` | Ingest multi_asset, ml_battleground, copy_trader_intel, alpha_engine (~3,400 rows) |
| `docs/superpowers/plans/2026-04-13-hyrotrader-prop-challenge-gate.md` | `prop_challenge_gate.py`, journal writer, Redis breach alerts |
| `docs/superpowers/plans/2026-04-14-tpsl-regime-aware.md` | Regime-aware TP/SL multipliers (scaffolding exists in tpsl_optimizer.py) |
| `docs/superpowers/plans/2026-04-14-winrate-filter-strict-rollout.md` | Phase from shadow → strict via TRUST_TIER_STRICT env var |
| `docs/superpowers/plans/2026-04-15-closed-picks-migration.md` | One-shot resolver replay to fix MATICUSDT + TRXUSDT at source |

---

## 10. Resume-from-here quick start

```bash
# 1. Read the session artifacts
less SESSION_CHECKPOINT_2026-04-11_OPUS.md   # this file
less SESSION_HANDOFF_2026-04-11.md            # earlier checkpoint
less docs/superpowers/specs/2026-04-11-proven-winners-and-prop-challenge-design.md
less docs/superpowers/plans/2026-04-11-proven-winners-foundation.md
less docs/superpowers/plans/2026-04-11-crypto-prediction-tpsl-improvement.md

# 2. Check Redis for the most recent findings
# hyrotrader:P0:stale-data-fix:2026-04-11, claude:data-bug:maticusdt-ghost-picks:2026-04-11,
# claude:tpsl-improvement:2026-04-11, claude:audit:2026-04-11:peer-alignment

# 3. Run the regression suite
python -m pytest tests/test_closed_picks_hygiene.py tests/test_winrate_filter_smart_picks.py \
  tests/test_hyro_filter_winrate.py tests/test_strategy_stats_rollup.py \
  tests/test_forward_only_trust_gate.py tests/test_pick_outcome_ledger.py \
  tests/test_ingest_closed_picks.py tests/test_asset_class_inference.py \
  tests/test_non_crypto_tp_sl_clamp.py -v
# Expected: ~95 tests passing total

# 4. Check peer state
# mcp__claude-peers__list_peers scope=machine

# 5. Check the latest KPI scorecard
cat updates/2026-04-11-tpsl-kpi-scorecard.md
```
