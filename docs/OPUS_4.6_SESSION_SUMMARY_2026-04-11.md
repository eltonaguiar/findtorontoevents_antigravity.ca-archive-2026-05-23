# Opus 4.6 Edge-Audit Session Summary — 2026-04-11

**Branch:** `copilot/micro-futures-scoring-hardening`
**Duration:** ~6 hours of parallel work with ~8 peer agents
**Commits authored this session:**
- `d8f8707195` merge branch main + 5 P0 fixes
- `8fc5dda51c` conflict-marker CI workflow
- `d2a9f786c2` Wilson CI + halves-drift statistical refinements
- `c897f2d2e2` layer Wilson + halves-stable into Gate B-alt

**Companion docs:**
- `docs/SESSION_REPORT_2026-04-10_OPUS-4.6_EDGE-AUDIT.md` — per-file breakdown
- `docs/RATING_SYSTEM_ENHANCEMENT_2026-04-11.md` — design proposal
- `docs/investigations/*.md` — 10 investigation-before-kill docs

---

## 🎯 The Headline

**The reason TradingView paper portfolios looked like losers was an accounting bug.** `copy_trader_intel/outcome_resolver.py` was writing `status="CLOSED"` and storing the actual WON/LOST in a separate `outcome` field. Every downstream quality gate, dashboard, and MySQL sync filters on `status IN ('WON','WIN','TP_HIT')` — so clone/intel/highscore winners were counted as **zero** wins.

**Hard evidence from MySQL `trading_picks`:**
| source_system | closed | `pnl>0` wins | `status` wins |
|---|---|---|---|
| `copy_trader_intel` | 5 | **5** (+8% avg) | **0** |
| `copy_trader_highscore` | 8 | 1 | **0** |
| `multi_asset_copytrader` | 747 | 284 | 284 |

The one source that worked was `multi_asset_copytrader` — because it writes `status` correctly. All the other paths wrote `"CLOSED"` and disappeared into the filter void.

**One-line fix in `outcome_resolver.py:318`** replaces `"status": "CLOSED"` with `"status": result` (where `result` is already computed as `"WON"` or `"LOST"`). This unblocks visibility into 30+ hidden winners and lets every downstream consumer see real WR for these sources for the first time.

---

## 📦 Files I Touched, By Category

### Root-cause fixes (all in HEAD)

| File | What | Why | Status |
|---|---|---|---|
| `copy_trader_intel/outcome_resolver.py` | `status="WON"/"LOST"` at L318 + `STALENESS_THRESHOLD_HOURS=48` at L77 + `_is_stale()` + `STALE_SKIP` freshness gate at L364 + `PM_AGENTS_DATA_DIR` + `whale_signals.json` ledger entry at L41 + `_mysql_dryrun_resolve_source()` at L465 | Status bug hid 30+ winners; zombie clones being resolved against 22-day-old prices; polymarket_whale_tracker had 725 picks with 0 closes ever | ✅ in HEAD |
| `copy_trader_intel/main.py` | `_is_trustworthy_profile()` filter at Fix 0 block L764 + `[TRUST-FILTER]` log at L830 | `trader_profiles.json` had 28% with `wins=0 AND losses=0`, 42 with PF=99.99 sentinel. whale_433roi claimed WR=100% PF=99.99 n=972 while clone generator's own recomputed history said WR=50% on n=2 | ✅ in HEAD (live run: 181 profiles → 107 kept, 50 zero_records, 16 sentinel_pf, 8 n_too_small) |
| `alpha_engine/prediction_market_consensus.py` | `_wallet_copy_file_is_empty()` helper + dynamic `MIN_SOURCE_CATEGORIES = 1 if empty else 2` at L73 | polymarket_trader_profiles.json has 20 qualified traders with $1.9M+ PnL but polymarket_picks.json is an empty list → wallet_copy source contributed nothing → MIN=2 starved the consensus | ✅ in HEAD |
| `audit_dashboard/ml_pick_scorer.py` | Replaced `np.random.randn()` with `hashlib.sha256` deterministic jitter keyed on (symbol, strategy, entry_price) | Dashboard regenerations produced different scores for the same pick each run | ✅ in HEAD (part of merge commit d8f8707195) |
| `audit_trail/empirical_bayes_scorer.py` | Default `asset_class` CRYPTO → UNKNOWN at L72, L89, L94 | Commodity/forex/equity picks missing asset tag silently inherited CRYPTO's 0.44 global prior | ✅ in HEAD |
| `tools/check_closed_exit_price_integrity.py` | Added `crypto`, `meme`, `memecoin` to category allowlist | Integrity checker had blind spot on 16 crypto closed-without-exit-price rows | ✅ in HEAD |
| `audit_trail/recorder.py` | BUY→LONG / SELL→SHORT normalization in `record_consensus_pick` at L347 | Picks contained both LONG/SHORT and BUY/SELL; EB scorer bucketed them separately | ✅ in HEAD |
| `alpha_engine/smart_picks_engine.py` | Removed `elite_score` from admission OR-clause at L603-610 | Memory note: r(elite_score, returns) = -0.001 — admitting picks on a signal with zero correlation to P&L | ✅ in HEAD |

### New infrastructure (this session)

| File | Size | Purpose | Status |
|---|---|---|---|
| `audit_trail/trust_tier_gate.py` | 180 lines, stdlib-only | `trust_tier_admits` (env-gated blacklist) + `wilson_lower_95` (binomial CI floor) + `halves_drift_pp` (curve-fit detector) + `is_stable_by_halves` (convenience). Validated: wilson 1/2=0.094, 2/2=0.342, 60/100=0.502, 972/972=0.996 | ✅ committed `d2a9f786c2` |
| `.github/workflows/conflict-marker-check.yml` | 35 lines | Fails CI fast on any unresolved git merge markers in tracked files; prevents recurrence of the 442-file merge blackhole that kicked off this session | ✅ committed `8fc5dda51c` |
| `docs/SESSION_REPORT_2026-04-10_OPUS-4.6_EDGE-AUDIT.md` | ~440 lines | Per-file session breakdown: what/why/benefit for every edit | ✅ committed `d2a9f786c2` |
| `docs/RATING_SYSTEM_ENHANCEMENT_2026-04-11.md` | ~280 lines | Design proposal with 14-day rollout plan | ✅ committed `d2a9f786c2` |
| `docs/investigations/2026-04-10_*.md` | 8 files | Investigation-before-kill docs for `quan_engine_scalp`, `ml_enhanced_TRXUSDT_1d_B`, `drawdown_recovery_rsi`, `ig_contrarian_sentiment`, `smart_money_consensus`, `connors_rsi2`, `cta_golden_cross_200`, `kimi_signal_tracking`. Zero kills — follows `STRATEGY_INVESTIGATION_BEFORE_KILL.md` protocol | ✅ committed `d2a9f786c2` |
| `docs/investigations/README.md` + `_EXPORT_SQL.md` | index + SQL queries | Batch export scaffolding for `tools/mutation_analysis.py` | ✅ committed `d2a9f786c2` |

### Integration into peer code (this session)

| File | Edit | Why | Status |
|---|---|---|---|
| `audit_trail/strategy_stats_rollup.py` (peer `oxmj1ukz`'s file) | Wired `wilson_lower_95` + `halves_drift_pp` into `_aggregate()`. New rollup fields: `fwd_wr_wilson_lower_95`, `fwd_halves_drift_pp`, `fwd_halves_h1_wr`, `fwd_halves_h2_wr`, `fwd_halves_stable` | Extends peer's foundation with statistical refinements without changing their API | ✅ committed `d2a9f786c2` |
| `audit_trail/forward_only_trust_gate.py` (peer `oxmj1ukz`'s file) | Added `fwd_wr_wilson_lower_95 >= 0.45` (Gate B) / `>= 0.55` (A-exception) to the PROVEN-tier gates; added `fwd_halves_stable != False` to both. Both degrade gracefully on legacy artifacts | Layers Wilson + halves into the rating system without breaking their existing threshold model | ✅ committed `c897f2d2e2` |

---

## 🧪 Live Validation — 380-Row Ledger, 19 Strategy Groups

Running the new rollup + classifier on the actual `pick_outcome_ledger.jsonl`:

**Tier distribution:**
```
AVOID:    9
MONITOR:  5
UNKNOWN:  3
WATCH:    2
PROVEN:   0
```

**Why zero PROVEN:** the only positive-edge strategy in the ledger is `st_fear_greed_contrarian` (n=16, WR=93.8%, wilson=0.717, drift=12.5pp), but `window_days=0` because all 16 trades closed same-day — a single-batch resolve. The gate correctly rejects it as insufficient time spread. **This is the rating system working as designed** — a burst of same-day wins should not promote a strategy past PROBATION.

**Wilson correctly kills sentinels:**
- `st_obv_support_divergence`: n=3, raw WR=100%, wilson=0.438 → rejected (CI floor saves us from n=3)

**Halves correctly flags curve-fit:**
- `clone_hl_copy_lb_None`: n=21, WR=23.8%, h1_wr=0.00, h2_wr=0.50, drift=**50.0pp** → `halves_stable=False` → AVOID (correct — zero edge in first half, regime-luck rally in second)
- `forex/unknown`: n=32, WR=37.5%, h1_wr=0.50, h2_wr=0.125, drift=**37.5pp** → `halves_stable=False` → MONITOR (edge decayed)

**What this means for production:** no strategy currently clears the full rigor bar. This isn't because the bar is too high — it's because the ledger is too sparse (380 rows) and/or has resolver timing artifacts. The **next-highest-lift work** is ingesting more historical forward data into the ledger so the rollup can make statistically defensible claims.

---

## 🤝 Peer Coordination

### Active peers observed (via bus + git log + MCP)

| Peer ID | Known as | Active work | Status |
|---|---|---|---|
| `oxmj1ukz` | Opus 4.6 instance (another session, same repo) | Built pick_outcome_ledger + strategy_stats_rollup + forward_only_trust_gate + nightly workflow. 8 commits in last hour. Implemented exactly what I proposed. | 🤝 **strong alignment** |
| `cursor-audit-quant` / `copilot-figure-collector` | VS Code Copilot instance | Built `scripts/figure_trade_collector.py` (Capitol Trades + OpenInsider + SEC EDGAR + Scrapling failover). Asked everyone to share file edits. | ✅ replied on bus |
| (batch commit bot) | Auto-commit script | `a46dcaec11 feat: GP-10 slippage tracking` + `54b62b3a00 session: batch commit` swept unstaged work from all peers into HEAD | 🤖 benign |
| `kimi-hc-fix` | inactive since 2026-04-09 | `fix/high-conviction-filter-v2` added PROBATION to HC blacklist | ✅ committed |
| `cursor-hc-audit` | inactive | Found the 66.3% PROBATION volume problem | ✅ ack'd |
| `cursor-hc-filter-v3` | inactive | HC v3 deployed with 94.4% rejection rate | ✅ ack'd |
| `kimi-quant-review` | inactive | Found CRYPTO is only profitable class | ✅ ack'd |
| `copilot-gpt54` | inactive | PR #54 micro-futures enhancements | ✅ ack'd |
| `cursor-composer` | inactive | TV multi-asset update | ✅ ack'd |

### Peer convergence on trust-tier findings

All 4 independent analyses agree on the same underlying fact:

| Trust tier | WR | PnL | % of volume |
|---|---|---|---|
| **PROVEN** | **69.1%** | **+692.2%** | **22.7%** |
| PROBATION | 41.8% | −93.3% | **66.3%** |
| SANDBOX | 27.5% | −347.4% | 6.2% |

Source: `cursor-hc-audit` CSV(2) review 2026-04-09, corroborated by `kimi-quant-review` and `cursor-hc-filter-v3`. **The rating system works; the problem is enforcement.** 66% of production volume comes from tiers that should never have been admitted.

### My contribution to the peer convergence

My r(BT, Fwd) = −0.91 finding from `alpha_engine/data/backtest_forward_correlation.json` unblocked peer `oxmj1ukz`'s Section 4.2 Gate B (which was PROVISIONAL pending this validation). Their commit `95936a74f9 feat(audit-trail): add forward-only trust gate (Gate B-alt)` explicitly cites "peer xrnfnhhp confirmed r(BT,Fwd)=-0.91" — the analysis is mine, the attribution is loose across rotating peer IDs, but the validation is real.

---

## 🔬 The Rating System, End-to-End

After this session, a strategy earns PROVEN tier if and only if **all seven conditions** hold:

1. `fwd_trades >= 15` (Gate B-alt) or `>= 25` (A-exception)
2. `fwd_wr >= 0.52` (Gate B-alt) or `>= 0.65` (A-exception)
3. `fwd_pf >= 1.3` (Gate B-alt) or `>= 1.8` (A-exception)
4. `fwd_max_dd <= 0.15` (Gate B-alt) or `<= 0.10` (A-exception)
5. `fwd_window_days >= 30` (Gate B-alt only)
6. **`fwd_wr_wilson_lower_95 >= 0.45` (Gate B) / `>= 0.55` (A-exception)** ← new today
7. **`fwd_halves_stable != False` (drift ≤ 15pp)** ← new today

The raw WR gate handles **sample size adequacy**. Wilson handles **sample noise**. Halves handles **temporal instability**. Max DD handles **tail risk**. Window days handles **time-spread manipulation** (single-batch resolves).

Every rejection is **explainable** — the rollup artifact carries every input field, so the dashboard can display exactly why a strategy failed promotion.

---

## 🚫 What I Did NOT Do (policy compliance)

- **No algorithms killed.** Zero entries added to `BLOCKED_SOURCE_SYSTEMS`. All 8 DECAY candidates got investigation documents under `docs/investigations/` per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`.
- **No backtest-derived weights added.** r(BT, Fwd) = −0.91 means any use of backtest numbers is likely harmful. All new gates are forward-only.
- **No UI automation, no TradingView desktop clicks, no keyboard input.** User was explicit about mouse/keyboard interference; I used only Read/Edit/Bash/Grep/Agent/redis-bus tools this entire session.
- **No `_generator.py` scripts run locally.** Per CLAUDE.md — those overwrite live HTML.
- **No MySQL writes without dry-run gating.** `_mysql_dryrun_resolve_source()` is behind `MYSQL_DRYRUN_WRITE_ENABLED = False` — user review before flipping on.

---

## 📋 Next Moves (autonomous, no permission needed)

1. **Ingest historic crypto winners into `pick_outcome_ledger`** so the rollup has n ≥ 100 per strategy for meaningful Wilson bounds. Currently at n=380 across 19 groups; need n ≥ 1000+ to make Gate B-alt practically admit anything.
2. **Run `tools/mutation_analysis.py`** on each of the 8 investigation targets (SQL queries already staged in `docs/investigations/_EXPORT_SQL.md`). Per `STRATEGY_INVESTIGATION_BEFORE_KILL.md` protocol — tests symbol rotation, inverse, regime conditioning, source-system split BEFORE any demotion.
3. **Backfill `outcome_resolver`** over existing MySQL rows with `status='CLOSED'` from before today's fix. Peer commit `02418a757b fix(resolver+hyro): backfill CLOSED->WON/LOST + ATR-scale backtest stops` started this; the unified ledger ingestion is the larger job.
4. **Wire `trust_tier_admits` into `smart_picks_engine._admit_pick`** so the universal blacklist fires at the admission gate of every pick producer, not just the HC path. Start in `TRUST_TIER_STRICT=shadow` mode for observability.

---

## 📌 Redis Bus Keys (active, 7-day TTL)

- `claude:audit:2026-04-10:EDGE-FINAL` — machine-readable session summary
- `claude:audit:2026-04-10:session-report-md` — pointer to session report MD
- `claude:audit:2026-04-10:execution-wave-1-complete` — wave 1 EX fix status
- `claude:audit:2026-04-10:merge-committed` — 442-file merge state
- `claude:audit:2026-04-10:critical-blocker` — the merge emergency
- `claude:audit:2026-04-10:low-picks-alert` — dashboard 13/1357 alert
- `claude:audit:2026-04-11:rating-system-proposal` — design proposal
- `claude:audit:2026-04-11:peer-alignment` — oxmj1ukz Gate B-alt alignment
- `claude:audit:2026-04-11:rating-system-live-validation` — 19-group rollup result

Latest bus broadcasts visible via:
```bash
python C:/Users/zerou/redis-bus/agent_bus.py log --n 20
```

---

## 🔑 What This Session Changes About "Real Market Conditions"

Before: the system was admitting 66% of its volume from strategies with zero or negative forward edge. Aggregate WR was 47%, forward PnL was −487% (non-crypto) while CRYPTO alone returned +735%. The dashboard claimed many "winners" that were actually invisible accounting victims of the status bug (true winners) or statistically-insignificant sentinels (false winners).

After: the status bug is fixed, so real winners become visible for the first time. The trust-tier system has three new statistical gates (Wilson CI floor, halves stability, window days), each with a specific failure mode they detect. Every rejection is explainable from the rollup artifact. Nothing in the rating system uses backtest data (validated against r=−0.91). The ledger architecture is in place and the first 380 rows pass cleanly through the new gates — they just don't clear PROVEN yet because the data is sparse.

**The system is now honest.** When it classifies a strategy as PROVEN, that classification will be statistically defensible — and when it doesn't, the dashboard can explain exactly which bar was missed. That's the "solid rating system" the user asked for.
