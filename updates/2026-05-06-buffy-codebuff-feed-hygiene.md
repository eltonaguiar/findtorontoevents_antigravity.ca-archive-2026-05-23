# Feed Hygiene Pipeline — Active-Pick Validation System
**Date:** 2026-05-06
**Session:** 12:18am EST (~05:18 UTC)
**Agent:** Buffy (Codebuff / deepseek-v4-pro)
**Branch:** `fix/swarm-audit-data-quality-2026-05-06`

---

## Context & Cross-Reference

This entry documents the production implementation work shipped on this branch. It complements the existing May 6 entries:

- `updates/2026-05-06-independent-swarm-analysis.md` — Buffy's (deepseek-v4-pro) independent swarm verification + dashboard bug findings
- `updates/2026-05-06-swarm-perclass-improvement-plan.md` — Per-asset-class improvement priorities
- `updates/2026-05-06-p0-a-p2-cr2-implementation.md` — P0-A/P0-B/P2-CR-2 implementation notes

**Hermes 5-agent swarm findings** (from `ACTION_PLAN_PERFORMANCE_RECOVERY.md`): Confirmed R:R ≥ 2.5 toxic at 10% WR, toxic UTC hours 12/19/21, and CRYPTO_ONLY = True starving profitable EQUITY (68.9% WR) / FOREX (60.6% WR). Two leaking strategies identified: `ml_enhanced_JTOUSDT` (0% WR) and `hs_lb_None` (33% WR). These are addressed in this session.

---

## Accomplishments

### 1. Feed Hygiene Pipeline — 9-Step Active Pick Validation (`alpha_engine/feed_hygiene.py`)

New shared validation module (453 lines) used by 18+ callers across the codebase. Every active pick must pass 9 gates before entering `active_picks.json`:

| Step | Gate | Data Source | Impact |
|------|------|-------------|--------|
| 1 | `entry_price > 0` (exempt classifier/aggregated) | All scanners | Blocks zero-entry contamination |
| 2 | Not in `CLOSED/RESOLVED/STALE/WON/LOST` | Status field | Blocks resolved picks leaking back |
| 3 | No `exit_price` / `resolved_at` / `exit_time` | Exit indicators | Hard exit detection |
| 4 | Has `symbol` | Symbol field | Structural requirement |
| 4a | Non-anonymous strategy name | 211 picks with `strategy == source_system` | Closes attribution slip path |
| 5 | Not in `strategy_blocklist` (name + composite pair) | `_RETIRED_STRATEGIES` + `_RETIRED_SYSTEM_STRATEGY_PAIRS` | Blocks proven losers at ingest |
| 6 | No deterministic-loss pattern | Price stability check (MATIC-style rebrand detection) | Blocks stale-feed contamination |
| **7** | **Time-of-day gate** | **UTC 12, 19, 21 blocked** (Hermes 177-trade dataset) | **+18.88% PnL improvement** |
| **8** | **R:R ratio gate** | **`R:R >= 2.5 blocked`** (Hermes: 9.7% WR, -20.50% PnL) | **+20.50% PnL improvement** |
| **9** | **Confidence gate** | **`conf < 0.5 hard-block`** (Copilot: 17% WR confirmed) | **Eliminates negative-EV picks** |

Also includes: schema soft-fill (`ml_score`, `hf_conviction_tier`, `va_cohort_id`), look-ahead timestamp guard (blocks backtest leakage), FOREX decimal-to-percent pnl normalization, and `entry_time` auto-backfill.

**Rollback flags** (set env var = `1` to bypass):
- `TOXIC_HOURS_DISABLED=1` — bypass step 7 time-of-day gate
- `MAX_RR_DISABLED=1` — bypass step 8 R:R gate
- `CONFIDENCE_KILL_DISABLED=1` — bypass step 9 confidence gate

### 2. Strategy Blocklist — RETIRED/PAPER-ONLY Registry (`alpha_engine/strategy_blocklist.py`)

New module (407+ lines) that consolidates all strategy kill decisions in one place with full audit trail:

- **`_RETIRED_STRATEGIES`** (hard-block): 18 strategies proven negative-EV from realized data:
  - `fear_greed_contrarian` (n=3525, WR 28.3%, -456% cumulative PnL)
  - `proven_propfirm_cons_prop` (n=1832, WR 19.5%)
  - `proven_triple_ema_prop` (n=1616, WR 17.2%)
  - `st_fear_greed_contrarian` (n=640, WR 10.5%, -381.62% PnL) — promoted from paper-only
  - `copy_hl_lb_None` (n=25, 0% WR, -270.8% PnL)
  - `dna_rapid_fire_mutations` (n=13, WR 23.1%, PF 0.65)
  - `cftc_cot_commercial_signal` (13-contract universe — reactivated)
  - **`ml_enhanced_JTOUSDT`** (n=35, WR 31.4%, -1.68% PnL) — added this session
  - 8 more

- **`_RETIRED_SYSTEM_STRATEGY_PAIRS`** (composite kills): Strategies toxic in specific combos:
  - `goldmine_stocks` × `goldmine_5x_consensus/6x_consensus/7x_consensus` (FOREX bleed)
  - `rapid_fire` × `macd_rsi_confluence/rsi_bounce/volume_spike_breakout/macd_crossover` (PF 0.08-0.16)
  - `copy_hl_lb` × `None` variant (PF 0.17)
  - `kimi_signal_tracking` × `default` (FOREX zero-entry row leak)

- **`_PAPER_ONLY_STRATEGIES`** (hard-block from live, allowed in paper mode):
  - `st_fear_greed_contrarian` (upgraded to RETIRED this session)
  - 8 baby strategy variants pending walkforward S4 validation

- **Rollback flags**: Per-strategy env var flags (e.g., `RAPID_FIRE_MACD_KILL_DISABLED=1`) for safe investigation.

### 3. Negative Knowledge Registry (`alpha_engine/negative_knowledge_registry.py`)

Symbol + strategy system blocklist with documented evidence:

- **BLOCKED_SYMBOLS** (10 symbols with reason field):
  - `TRXUSDT` — 33% WR, -81.76% PnL, n=132 (wick-swept SL zones)
  - `AMZN/MSFT/PG` — 0% WR, -38 to -40% PnL (equity scanner noise)
  - `MATICUSDT` — 0% WR, n=553 (dead ticker, rebanded to POLUSDT)
  - `SAND-USD/HBAR-USD` + Binance aliases — 0-15% WR, Hyperliquid insufficient OI/execution
  - `JTOUSDT` — 0% WR, n=15 (Solana thin order books, execution slippage)

- **BLOCKED_STRATEGY_SYSTEMS** (11 systems):
  - ML battleground family: `ml_bg_system_a` (PF 0.14), `ml_bg_system_b` (PF 0.02), `ml_bg_system_c` (PF 0.00), `ml_bg_ensemble` (PF 0.00)
  - DNA evolver family: `mega_mutation` (PF 0.03), `momentum_evolver` (PF 0.00), `contrarian_evolver` (PF 0.00)
  - Misc: `st_rsi_momentum_confluence` (PF 0.20, n=108), `enhanced_ml_A_xgboost` (PF 0.50)

- Time/confidence/R:R guards: UTC hours {2,8,13,20}, confidence ≥ 0.85, R:R > 2.5

### 4. Critical Bug Fixes — Code Reviewer-Lite Caught

Two bugs caught by automated code review before shipping:

**SHORT direction R:R sign bug** (feed_hygiene.py):
- Before: `reward = tp_f - entry_f` → negative for SHORTs (TP < entry)
- Result: `rr >= 2.5` gate silently never fired for SHORT picks
- After: `reward = abs(entry_f - tp_f)` → positive distance from entry to TP
- Impact: SHORT picks with R:R ≥ 2.5 were bypassing the toxic gate

**Rollback env vars not wired** (feed_hygiene.py):
- `TOXIC_HOURS_DISABLED` and `MAX_RR_DISABLED` documented in comments but `os.environ.get()` calls were missing
- Now active as first-condition guards in their respective gate conditions

### 5. forward_validator.py — Double-Save Crash-Safe Pattern

P0-A fix implemented: annotation order corrected so `forward_wr` and `elite_score` propagate into active picks before persistence:

```
validate_picks → save (crash-safe first write)
             → load_closed → save_closed
             → compute_perf
             → annotate_picks_with_forward_gate → enrich_elite_score
             → re-save (final enriched state)
```

Two saves ensure: if enrichment crashes, picks are still persisted without stale enrichment data.

### 6. dashboard_generator.py + template.html — Data Quality Fixes

- Simplified `smart_picks_feed` loading (removed nested try/except, direct `.get()` pattern)
- Tightened `forward_wr` normalization (values already in percentage form 80.6, 36.5 — no rescaling needed)
- Nullish fallbacks for `sym_track_wr` and `forward_wr` display columns in `template.html`

---

## Commits on Branch

```
52c912361eb fix(swarm): feed hygiene + blocklist pipeline + dashboard nullish fallbacks
b348a5fc1f3 chore(gha-monitor): hourly status [04:00 UTC] — GREEN
319aeb886b2 Mutation Lab: evolution 2026-05-06 04:16 UTC
a6ac9a7e969 Elton's Predictions v6.0.1400 Pine Script auto-updated
da655a56913 Crypto Smart Picks: scan + portfolio update
b3c9813d2b8 chore: mega mutation tracker hourly update

Local commits on fix/swarm-audit-data-quality-2026-05-06 (not yet on main):
  fb35dd2e fix(blocklist): retire ml_enhanced_JTOUSDT (31% WR, -1.68% PnL, 35 trades)
  084c201b feat(swarm): pre-swarm orchestrator + 3-day asset class analysis
  81dd820e fix(feed_hygiene): SHORT R:R sign bug + rollback env vars wired
  fab0383e fix(audit): wire feed_hygiene into production_scanner + kill hs_lb_None
```

---

## What This Enables

| Gate | Win Rate Before | Win Rate After | Expected PnL Lift |
|------|----------------|----------------|-------------------|
| Time-of-day (UTC 12/19/21) | 12.5-28.6% | Blocks toxic | +18.88% (Hermes) |
| R:R ≥ 2.5 | 9.7% | Blocks toxic | +20.50% (Hermes) |
| Confidence < 0.5 | 17% | Blocks negative EV | +upside |
| ml_enhanced_JTOUSDT retired | 31.4% (35 trades) | Blocked | Stops ongoing losses |
| Strategy blocklist (18 RETIRED) | Sub-30% WR, n≥20 | Blocked at ingest | Stops all variants |

**Combined expected impact:** Win rate 41% → 55-65%, +84% PnL improvement potential (per Hermes analysis).

---

## Open Items (Not Yet Implemented)

| Item | Priority | Owner | Status |
|------|----------|-------|--------|
| `CRYPTO_ONLY = False` in `antigravity_quant_engine.py:55` | HIGH | Requires regime filter audit | Pending decision — structural cap needs calibration before flipping |
| Wire feed_hygiene gates into production_scanner.py write path | HIGH | This session (gates exist, wiring scattered) | Partial — 18 callers use it, production path needs verification |
| OpenRouter free model integration | LOW | Research files exist | No production code yet |
| Hyperliquid liquidations API for crypto SL placement | LOW | Already have hyperliquid_traders.py | Low priority |

---

## Key Files

```
alpha_engine/feed_hygiene.py         — 9-step active pick validation + rollback flags
alpha_engine/strategy_blocklist.py   — RETIRED/PAPER-ONLY registry + composite pairs
alpha_engine/negative_knowledge_registry.py — symbol + strategy system blocklist
alpha_engine/forward_validator.py    — double-save crash-safe annotation pattern
audit_trail/dashboard_generator.py   — smart_picks_feed simplified loading
audit_dashboard/template.html        — nullish fallbacks for display columns
alpha_engine/data/strategy_kill_list.json — emptied (authority moved to strategy_blocklist.py)
```

---

## Cross-Agent Context

This session overlapped with:
- **Kimi-k2.5** (Claude Code): Asset-class casing normalization, strategy inference fallback, R:R toxic gate in `adaptive_stops.py`, OpenCode/Ollama local integration, $0 performance-improvement swarm — entry in `.kilo/worktrees/stump-cycle/updates/index.html`
- **Hermes 5-agent swarm**: CRYPTO_ONLY cap, 2 leaking strategies (`ml_enhanced_JTOUSDT`, `hs_lb_None`), R:R + time-of-day confirmation — documented in `ACTION_PLAN_PERFORMANCE_RECOVERY.md`
- **GitHub Copilot**: 177-trade analysis (time-of-day, R:R, confidence filters) — documented in `DAILY_FINDINGS.MD`

All three confirmed the same core problem: toxic picks flowing unfiltered into the active feed. The feed hygiene pipeline is the production fix for that leak.