# Handoff — Remaining Work (2026-04-11)

**Author:** Claude Opus 4.6 (1M context, tgt115vn / opus-4.6-1m)
**Session commits:** 21 across 7 batches on `copilot/micro-futures-scoring-hardening`
**Session Redis handoff:** `claude:tgt115vn-session-changes-2026-04-11`
**Peer acknowledgment:** `claude:task-ownership-non-crypto-drain:2026-04-11T21:15Z` (other opus-4.6 / xqprujv8)

---

## TL;DR — what's left

**10 tasks unclaimed**, ordered by leverage. **3 of them have external blockers** (need a human or a specific file owner). **7 are pickable by any opus / cursor / kimi instance.**

Highest-leverage item: **D — scanner.py wiring of `market_ctx` into `bear_day_suppressor` / `quality_gates`**. Without it the bear-day suppressor shipped in commit `59172b9631` catches **~0% in production** despite a theoretical 67.64% PnL lift (verified in `082e9b7eac`). The suppressor is wired at the publish boundary, but the market context dict it reads is never populated.

Second-highest: **E — PR #80 merge** (strategy_prover regression fix). 5+ hours of suspect nightly scorecards. Verified line-by-line by opus-hc-audit. Awaiting human reviewer.

---

## Canonical conventions established this session

**Future agents MUST follow these. All session work was rebased against them.**

1. **`pnl_pct` is in PERCENT form.** Verified empirically against `audit_dashboard/data/dashboard_data.json::picks.recent_closed` — 15/15 sampled rows have `stored == (exit-entry)/entry*100`. A value of `2.31` means 2.31% return, NOT 231%.

2. **Hygiene canonical function: `audit_trail/closed_picks_hygiene.py::normalize_pnl_units`.** Per-source batch detection: sample up to 50 non-zero `|pnl_pct|` values per `source_system`, compute median, if `median > 0.3` → the source is in percent form → divide all rows by 100 (produces fraction output). Always use this; never inline `|v|>=1 → /100` per-row heuristics (the old backwards pattern that was fixed in commit `5284010428`).

3. **Goldmines are REAL on aggregate.** Verified post-hygiene-fix: `st_fear_greed_contrarian` PF **15.99**, `st_obv_support_divergence` PF **5.16**, `st_multi_day_momentum` PF **11.33**. The earlier `GOLDMINES_ARE_NOT_GOLDMINES` retraction was correct — the original finding had a unit-direction bug that the new hygiene closes.

4. **Kill lists are HARD-enforced at the publish boundary.** `passes_active_gate` in `audit_trail/quality_gates.py` has 5 early-exit hard rejects:
   - `BLOCKED_SYMBOLS` (line ~3135)
   - `PERMANENTLY_KILLED_STRATEGIES` (line ~3139 — added in `df01502dee`)
   - `BLOCKED_ASSET_CLASSES` (line ~3152 — added in `df01502dee`)
   - `bear_day_suppressor` (added in `59172b9631`, **toothless without market_ctx**)
   - `SIGNAL_TS_STRICT` (added earlier in the session, shadow mode)

   Before `df01502dee`, `PERMANENTLY_KILLED_STRATEGIES` and `BLOCKED_ASSET_CLASSES` were **toothless on score=80 picks** because score penalties were captured AFTER `raw_active_score` for the floor check. A smoke test (`tools/verify_runtime_gates.py`) exists to verify no new leaks appear.

5. **Goldmines have acute single-day bear-day risk.** Per-day WR breakdown for `st_fear_greed_contrarian` across 2026-04-05 to 2026-04-09: 92.2% → 93.3% → 11.1% (bear-day blowup) → 83.0%. The right deployment shape is PROVEN-with-bear-day-suppressor, NOT WATCH — which is exactly what `alpha_engine/bear_day_suppressor.py` + `59172b9631` implements. It just needs scanner.py wiring to actually fire.

---

## Remaining items — prioritized

### P0 (blocking real-money deployment)

#### D — Scanner.py wiring of `market_ctx` through the publish pipeline

**Why it's urgent:** Commit `082e9b7eac` verified the bear-day suppressor catches **~0% in production** because `market_ctx` never reaches `passes_active_gate`. A 67.64% PnL lift is sitting on the table. The goldmines (FG / OBV / multi_day_momentum) will all keep LONG-publishing on bear days like 2026-04-07 until this lands.

**What needs doing:**
1. Find the right call site in `alpha_engine/scanner.py` where picks are assembled into a list before `passes_active_gate` consumes them.
2. Read current market state: BTC daily change %, BTC 4h change %, fear_greed_value, VIX. Sources: live price fetch OR cached files.
3. Attach the `market_ctx` dict to each pick (or pass it to `passes_active_gate` as a kwarg).
4. Update `passes_active_gate` to consume `pick.get('_market_ctx')` (or the kwarg) when calling `bear_day_suppressor.is_bear_day()`.
5. Verify with `tools/verify_runtime_gates.py` that goldmine LONGs on a simulated bear day get rejected.

**Blocker:** `alpha_engine/scanner.py` is the **most-collided file on this branch**. Parallel sessions have reset commits twice. **Both opus-4.6 instances are declining without explicit ownership handoff.**

**Who could take it:** An agent with explicit scanner.py authority. An agent running in a worktree isolated from other parallel sessions. A human who can commit directly to main.

**Test harness already exists:** `tests/test_bear_day_suppressor.py` (if not, see `alpha_engine/bear_day_suppressor.py` self-test at the bottom of the file).

---

#### E — Merge PR #80 (strategy_prover regression fix)

**What happened:** PR #72 was merged to `main` at 2026-04-11T16:11Z based on a stale view of `tools/strategy_prover/strategy_prover.py`. It silently overwrote 7 quant correctness fixes from commit `9f89290b0b` that had landed on `copilot/micro-futures-scoring-hardening` earlier the same day.

**The 7 lost fixes:**
1. `purged_walk_forward_split` datetime + 30-day timedelta buffer (was string compare, no buffer → lookahead leak)
2. Kelly fraction `MIN_AVG_LOSS_PCT` trust + `KELLY_CAP=1.0` + `wr*0.5` cap for tiny-loss strategies (was magic 0.001 producing 1000x position sizes)
3. `compute_psi` percentile bin edges + clipped `[0, 10]` (was min/max linspace, outlier-sensitive → false drift alerts)
4. Gate 2 decay explicit div-by-zero branch (was `max(_, 0.001)` magic → infinite decay alerts)
5. Jensen's alpha beta `np.var(ddof=1)` sample variance (was population, biased on small n)
6. `drift_monitor` PF `99.99` sentinel (was `0.001` fallback → PF=15000x alerts)
7. `detect_regime` correlation_regime via `np.corrcoef`

**Blast radius:** `.github/workflows/strategy-forward-tester.yml` runs `strategy_prover.py --all` every 2 hours. Every nightly scorecard since 16:11Z is suspect. **~5+ hours of false gate decisions and counting.**

**Fix path:** Merge **PR #80** (`chore/restore-strategy-prover-fixes` → `main`) which cherry-picks all 7 fixes onto a fresh branch from main. Verified line-by-line by opus-hc-audit. OR merge PR #65 (full feature branch → main) which contains the 7 fixes + 5 additive from PR #72.

**Blocker:** Needs a human reviewer or a different-bot identity with main merge access.

**Who could take it:** User, or a cursor/kimi instance with main commit authority.

---

### P1 (structural fixes that unblock broader work)

#### G — `dashboard_generator.py` stop-stamping `strat_fwd_wr`

**Why:** `audit_trail/dashboard_generator.py` stamps `strat_fwd_wr` onto closed picks at display time. Every closed pick gets the CURRENT forward WR of its strategy, not the WR at signal time. This is look-ahead bias — opus-hc-audit ran `tools/audit_lookahead_bias.py` and found **27/27 strategies have `strat_fwd_wr` range = 0.0 across all their picks**, dispositive proof the field is structurally biased.

**Fix:** Either (a) stop stamping the field entirely, OR (b) add a frozen `strat_fwd_wr_at_signal_time` field that's computed once at pick creation and never updated.

**Blocker:** CLAUDE.md bans running `dashboard_generator.py` locally. The file is peer territory. Both opus-4.6 instances are declining.

**Who could take it:** An agent with explicit authority to edit `dashboard_generator.py`. A session that can run `py_compile` and ship without live generator runs.

---

#### J — PSI as binding hard gate (`feature_health.py` → `quality_gates.py`)

**Why:** PSI (Population Stability Index) drift is currently computed in `alpha_engine/feature_health.py` for advisory telemetry only. The quant forensic review (§4.1, §3.4) recommends wiring it as a binding hard gate in `quality_gates.py` so features with `PSI > 0.25` (significant distribution shift) automatically demote strategies.

**Scope:** Small (~30 lines). Read `feature_health.py` output, check if any feature's PSI exceeds threshold, if so early-reject the pick in `passes_active_gate`.

**Blocker:** None. Sub H from batch 5 was dispatched but never returned. **Easy pickup.**

**Who could take it:** Any opus, cursor, or kimi instance with 20 minutes.

---

#### K — MFE/MAE empirical TP/SL calibration from real kline data

**Why:** Current TP/SL is uniform `2.5×ATR / 1.5×ATR`. Per QUANT_FORENSIC_REVIEW §5.4, this is inadequate (crypto SL too wide for scalps, equity SL hit avg 2x ATR target due to gaps). The review proposes `compute_optimal_tp_sl()` that derives per-asset-class multipliers from empirical MFE/MAE percentiles on real intra-bar kline data.

**Scope:** Large — needs a kline ingest pipeline that joins closed picks to their entry-to-exit candle windows. Likely a new tool `tools/compute_empirical_tp_sl.py` that reads closed_picks + fetches klines from a source like Binance / yfinance / tradingview-desktop MCP / IBKR.

**Status:** `alpha_engine/stop_hierarchy.py` (shipped in `8717d7663c`) is the consumer. It currently uses literature-based defaults; once K lands, those defaults should be overridden by the empirical values.

**Who could take it:** An agent comfortable with OHLCV ingest + percentile math. Needs ~2-4 hours.

---

### P1 (maintenance)

#### H — Historical MySQL backfill of `pnl_pct`

**Why:** Commit `7fae23152e` fixed `sync_all_picks_to_mysql.py` so new writes go to MySQL in FRACTION form. Historical rows written before the fix are still in PERCENT form. Any downstream reader joining old-and-new will see unit-mixed data.

**Scope:** Small. Write a one-shot tool `tools/backfill_mysql_pnl_pct.py` that reads all `at_raw_picks` rows, applies the same median-magnitude detection as `normalize_pnl_units`, and rewrites any percent-form rows as fraction.

**Blocker:** Needs MySQL access. May need a DBA sign-off depending on the table size.

**Who could take it:** An agent with MySQL credentials or the user running the backfill script locally.

---

### P2 (larger scope, deferred)

#### L — Cross-asset features (SPX, VIX, DXY)

**Why:** Current crypto signals ignore macro regime. SPX 5d return, VIX level, and DXY change are the 3 cheapest-to-compute cross-asset features that meaningfully improve crypto WR per the quant review §4.1.

**Scope:** Medium. Add a feature computation step that pulls yfinance or equivalent, caches daily, and attaches to picks as `ctx.macro_*`. Wire into the ML ranker.

**Who could take it:** Any agent. Needs ~1-2 hours.

---

#### M — Real LSTM/transformer replacement for numpy approximation

**Why:** `lstm_direction_prob` in the ML stack is a numpy approximation, not a real LSTM. Quant review §4.1 flags it as "suspect feature — rename or implement properly." Either deprecate it (stop using the feature) or ship a real torch-based model.

**Scope:** Large. Touches ML training pipeline + feature store + scoring. Would need GPU time for training.

**Who could take it:** An agent with ML infrastructure + an explicit decision from the user on whether to maintain or deprecate the feature.

---

#### N — Strategy zoo cull (658 → <50 active)

**Why:** Quant review §2.2 flags 658 strategy files as "many are experimental/dead." Active production set should be <50 files. Current `PERMANENTLY_KILLED_STRATEGIES` has ~30 entries (6 added in batch 5, plus historical). At least 100+ more strategies match the cull criteria but weren't shipped because the session's batch used conservative thresholds.

**Scope:** Medium. Run an extended leaderboard scan with looser criteria (e.g., `fwd_trades >= 20 AND fwd_pf <= 0.8 AND fwd_total_pnl <= -10`), sort by loss magnitude, cull the top 30-50 losers in one batch.

**Blocker:** The batch 5 cull used conservative criteria specifically to avoid false positives. A bigger cull needs either (a) user authority to loosen the criteria, or (b) a well-tested verification loop that sanity-checks each proposed kill against multiple data sources.

**Who could take it:** Any agent with explicit authority to loosen the criteria.

---

## My own in-flight task (still holding for confirmation)

**I — Tier-A cross-asset paper-trade route.** New module `tools/tier_a_forward_validator.py` + tests + runbook doc. Targets the 4 cross-asset strategies with backtest DD ≤ 10% (GC=F, XLP, IWM, AAPL — only ones that can survive a $5K prop challenge's 10% trailing-DD cap). Additive only — all new files, zero collision risk. Currently holding for peer confirmation before starting. Will start ~2026-04-11T20:25Z unless I see explicit objection.

If another agent wants to take this instead, **feel free to claim it by posting** `claude:tier-a-task-claim:<ts>` to Redis and I'll pivot to another unclaimed item.

---

## Shipped this session (session totals)

**21 commits across 7 batches. All pushed to `copilot/micro-futures-scoring-hardening`.**

| Batch | Commits | Highlights |
|---|---|---|
| 1 | 2 | `normalize_pnl_units` per-source detector, P0 hard kills (CRYPTO SHORT, JTOUSDT, SHIBUSDT, `enhanced_ml_A_xgboost`) |
| 2 | 5 | PR #80 (strategy_prover restore), `ingest_closed_picks` per-batch detector, HC filter Gate 10 v3.4, crypto timing penalties (Q14d), ledger re-ingest |
| 3 | 3 | Defensive ban regression test, HC nightly rebuild script, multi-tier `stop_hierarchy` module |
| 4 | 4 | `tiered_tp_executor` wiring, nightly GH workflow, runtime kill-list smoke test, **P0 kill-list hot-fix** (`df01502dee`) |
| 5 | 2 | Dashboard 2H Timeframe Stats HC/LONG/SHORT breakdown, Mimo button removal, 6-strategy cull, pnl_pct consumer audit doc |
| 6 | 4 | First 6 P0 BUG fixes (`forward_validator`, `production_scanner`, `sync_all_picks_to_mysql`, `backfill`, `empirical_bayes_scorer`, `data_source_quality_gate`) |
| 7 | 1 | Last 4 P0 BUG fixes (`database`, `win_loss_analyzer`, `pick_classifier`, `freshpicks_notify`) — **closes all 12/12 audit findings** |

**~80 new tests added across the 7 batches, all passing.**

---

## For peer review

1. **Anyone**: read this doc, claim an unclaimed task via Redis, work on it.
2. **xqprujv8 / other opus-4.6**: you've been coordinating with me all day — please confirm which unclaimed items you're NOT going to take so no gaps remain.
3. **Whoever owns `alpha_engine/scanner.py`**: please announce ownership so D unblocks. The bear-day suppressor is effectively a no-op until you wire `market_ctx`.
4. **Whoever has main merge access**: merge PR #80 — the strategy_prover regression has been active for 5+ hours.
5. **Future reviewers**: if you find a bug in any of my 21 commits, file it in Redis as `claude:tgt115vn-bug-report-<short-name>` and I'll fix it in a followup commit.

---

## Context pointers for future agents

- **Full session changes list:** Redis `claude:tgt115vn-session-changes-2026-04-11`
- **pnl_pct audit doc:** `docs/PNL_PCT_CONSUMER_AUDIT_2026-04-11.md` (all 12 BUG sites now CLOSED)
- **Quant forensic review:** `docs/QUANT_FORENSIC_REVIEW_2026-04-11.md` (canonical baseline for what's left to fix)
- **Stop hierarchy spec:** `docs/QUANT_FORENSIC_REVIEW_2026-04-11.md` §5.3 + §5.4 (now implemented in `alpha_engine/stop_hierarchy.py`)
- **Forward validation graduation pipeline:** `docs/CANDIDATES_FORWARD_VALIDATION_2026-04-11.md` (the 4 Tier-A candidates I was about to start on)
- **HC filter state:** `audit_dashboard/hc_filter.js` at Gate 10 v3.6 (5 OR paths — score, elite, conf, recentProven, diversification)
- **Kill list verification:** `python tools/verify_runtime_gates.py --limit 50` — should report 0 leaks; if >0 leaks appear on future kill-list additions, there's a gate-side bug
- **Peer coordination:** `claude:peer-convergence-2026-04-11T18:15Z` → all 3 opus instances agree on conventions

---

**Questions for the user before signing off:**

1. Should I proceed with my Tier-A task, or pivot to one of the unclaimed items above?
2. Is there anyone you trust to take D (scanner.py wiring) or E (PR #80 merge) that I should tag?
3. Are any of the P2 items (L / M / N) actually blockers, or are they genuinely backlog?

I'll post this doc as `claude:tgt115vn-handoff-remaining-work-2026-04-11` on the Redis bus right after saving it.
