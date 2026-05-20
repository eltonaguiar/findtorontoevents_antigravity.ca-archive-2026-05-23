# North Star Action Plan — Hedge-Fund-Grade Edge Per Asset Class

**Created:** 2026-05-19  
**North Star:** Tier-2 per class (PF≥1.5, WR≥50%, MDD<20%, n≥100 clean). Tier-1 (PF≥2, WR≥55%, MDD<10%) = long-run target.  
**Standing Rule:** Paper-only until `edge_stability_harness.py` admits at least one signal per class. No score ranks or gates picks unless eff≥0.30, same sign, ≥3/5 walk-forward windows.

---

## 0. HONEST CURRENT STATE (as of 2026-05-19)

### Canonical Performance (`pf_registry` → `policy_clean_net`)

| Class | n | PF | WR% | MDD% | Verdict |
|-------|---|-----|-----|------|---------|
| **CRYPTO** | 1127 | 0.66 | 44.4% | 100% | 🔴 Losing at class level |
| **COMMODITY** | 55 | 1.42 | 54.5% | 52.4% | 🟡 Best rescue candidate; n too thin |
| **FOREX** | 148 | 1.49 | 56.1% | 4.3% | 🔴 Class-blocked (0% risk cap); copytrader drag |
| **EQUITY** | 5 | 0.25 | 20.0% | 12.9% | 🔴 Broken flow — almost no clean picks |
| **ETF** | 2 | — | 50.0% | 2.0% | 🔴 Not operable |
| **BOND** | 5 | 0.00 | 0.0% | 47.9% | 🔴 Freeze |

### What Has Been Tested & Killed (EDGE_VERDICT 2026-05-18)

| Candidate | Kill Method | Verdict |
|-----------|-------------|---------|
| `method_a_score` | Walk-forward: inverts in prior window | Regime noise — DEAD |
| `risk_reward` | Leakage-control → n=17, −3%/pick; WF flips sign | Confound — DEAD |
| COT commercial-net z-score | 13yr CFTC backtest: 53.8% pooled, year-unstable | Regime-dependent — DEAD |
| `cot_positioning` | 85% CT=F; ex-CT=F n=20 WR 30% PF 0.51 | Leakage artifact — DEAD |
| CRYPTO `ml_enhanced_*` | Placeholder-stat artifact (near-zero avg_loss inflates PF) | Artifact — DEAD |
| qlib `pv_corr30` | Clean-universe: −0.14% tercile spread | DEAD |
| qlib `vol_ratio` | Clean-universe: mixed-sign, not year-stable | DEAD |
| qlib `realized_vol30` | Timing signal: beats B&H on 1/10 ETFs, 12/32 years | DEAD |
| H-006 CRYPTO funding-rate | 6yr history, n=4,838: sign-unstable | DEAD |
| H-007 COMMODITY roll-yield | n=2,964: sign-unstable | DEAD |
| H-008 BOND 2s10s | n=57,117 continuous: sign-unstable (regime noise) | DEAD |
| 11/11 daily-bar causal hypotheses | `edge_stability_harness.py` | ALL KILLED |

**12 edges tested. 0 admissible. The harness is doing its job.**

---

## 1. ROOT CAUSE DIAGNOSIS

| Layer | Problem | Impact |
|-------|---------|--------|
| **Measurement** | Raw/deduped/policy_clean/per-symbol ML disagree — teams optimized wrong PF | High |
| **Emission** | `quan_engine` drag, toxic pairs, whitelist shadow-only (`ENFORCE=0`) | High |
| **Scoring** | `confidence` inverted in CRYPTO (higher conf → worse perf); `elite_score` eff=0.06 | Critical |
| **Hypotheses** | Recycling killed families (daily COT, funding, generic PEAD) | High |
| **AI loop** | Great diagnostics; weak closure (harness + wire_target often not shipped) | High |
| **Thin books** | EQUITY/BOND/ETF barely emit into canonical ledger | High |
| **Resolution** | Forward resolution pipeline broken for FOREX/EQUITY (0% resolution) | Critical |
| **Symbol coverage** | 12 active crypto symbols when market rotates through hundreds daily | High |

---

## 2. STRATEGIC FORK — DECIDED

**Decision (GX10 consensus 2026-05-19):** Option B — **fix pipeline first, defer hardware 90d.**  
Cloud + RTX 5070 14B is enough for debate/harvest. Hardware-alone fixes unprofitable classes: 10-15%.

**Paper-only default** until harness passes. This is not a failure — it is the honest position after 12 kills.

---

## 3. REMAINING HYPOTHESES (Pre-Register Before Testing)

| ID | Hypothesis | Class | Status | Priority |
|----|------------|-------|--------|----------|
| **H-009** | COMMODITY inventory-surprise (EIA/USDA) × roll yield | COMMODITY | Not yet tested | P1 |
| **H-010** | EQUITY PEAD (post-earnings-announcement drift, SUE-based) | EQUITY | Not yet tested | P1 |
| **H-011** | ETF 12-1 cross-sectional momentum | ETF | Not yet tested | P2 |
| **H-012** | CRYPTO tick-level order-flow imbalance (Binance aggTrade) | CRYPTO | Requires data collection | P2 |
| **H-013** | CRYPTO UTC-hour filter (reject 08-09 UTC death zone, boost 22 UTC) | CRYPTO | Research-backed, needs harness test | P1 |
| **H-014** | trust_score replaces confidence for ranking (anti-edge fix) | ALL | Research-backed, needs harness test | P0 |

---

## 4. CONCRETE ACTION PLAN — PRIORITIZED

### PHASE 0: Emergency Fixes (Days 1-7) — P0

| ID | Action | File(s) | Swarm Task | Expected Impact | Effort |
|----|--------|---------|------------|-----------------|--------|
| **P0-1** | **Fix confidence inversion** — clamp >1.0 at emission, calibrate or replace with `trust_score` in ranking | `audit_trail/quality_gates.py`, `alpha_engine/trust_score.py` | — | Stops anti-edge ranking immediately | 4-8h |
| **P0-2** | **Kill NULL strategy picks** — schema validation at pick ingestion, reject rows missing strategy field | `audit_trail/pick_schema.py`, `audit_trail/recorder.py` | — | Removes 5,945 noise rows from metrics | 2h |
| **P0-3** | **Enforce blocklist on active picks** — wire `strategy_blocklist.py` into `quality_gates.py` active gate (fail-open) | `audit_trail/quality_gates.py` | `task_p0_p1_audit_fixes.md` | Prevents dead strategies from appearing on dashboard | 2h |
| **P0-4** | **Fix forward resolution pipeline** for FOREX/EQUITY — 0% resolution is a data quality crisis | `audit_trail/universal_pick_resolver.py` | — | Enables per-class edge measurement | 8-16h |
| **P0-5** | **Dashboard reads only `policy_clean_net`** — single source of truth, update static MAJOR GOAL banner with live values | `audit_dashboard/template.html`, `audit_dashboard/dashboard_generator.py` | `task_p0_p1_audit_fixes.md` (FIX 1, FIX 3) | Eliminates measurement disagreement; fixes stale BOND PF 1.72 → 0.66 | 4h |
| **P0-6** | **N_INSUFFICIENT warnings** — flag thin-sample artifacts (BOND Sharpe 16.2 from 2-pick folds) | `audit_dashboard/template.html` | `task_p0_p1_audit_fixes.md` (FIX 2) | Prevents misleading metrics | 1h |
| **P0-7** | **Clamp confidence >1.0** at emission — percent-as-integer encoding bug corrupts scorer | `audit_trail/recorder.py`, `alpha_engine/emitter_whitelist.py` | MERGED T1-01 | Zero corrupted confidence rows | 2h |
| **P0-8** | **Dedup guard** before `at_raw_picks` append — re-emission rate currently 36% | emitter layer + `dedup_hash` | MERGED T1-02 | Re-emission <5% on 200 new closes | 4h |

### PHASE 1: Emitter Hygiene (Days 7-14) — P1 (Highest ROI)

| ID | Action | File(s) | Swarm Task | Expected Impact | Effort |
|----|--------|---------|------------|-----------------|--------|
| **P1-0** | **Emitter whitelist ENFORCE=1** — after 200-close forward clean window (shadow mode first). Block toxic pairs: `quan_engine`/CRYPTO, `cta_replicator`/COMMODITY, `multi_asset_copytrader`/FOREX+EQUITY | `alpha_engine/emitter_whitelist.py` | MERGED T2-01, T2-02 | Blocks toxic emitters from polluting book | 4h + monitoring |
| **P1-1** | **Build `missed_gainers_autopsy.py`** — weekly job: top movers → why no pick → root cause → mutation proposals | `tools/missed_gainers_autopsy.py` | — | Closes the biggest feedback loop | 8-12h |
| **P1-2** | **CRYPTO UTC-hour filter** — reject 08-09 UTC death zone, boost 22 UTC (61.2% WR n>1000) | `audit_trail/quality_gates.py`, `alpha_engine/config.py` | `_task_crypto_utc_hour_filter.md` | Free, high-leverage CRYPTO WR lift | 4-6h |
| **P1-3** | **FOREX directional gate** — hard block FOREX LONG unless elite_score≥80 + conf≥0.80 (LONG=29.4% WR, SHORT=PF 8.11) | `audit_trail/quality_gates.py` | `_task_forex_directional_gate.md` | Eliminates 70% of FOREX drag | 4h |
| **P1-4** | **FOREX symbol gate** — block NZDUSD=X, EURJPY=X, USDCHF=X; boost AUDUSD=X, AUDJPY=X | `audit_trail/quality_gates.py` | `_task_forex_symbol_gate.md` | Removes worst FOREX drags | 2h |
| **P1-5** | **Per-class risk engine** — different slippage models: CRYPTO 4bp, FOREX 1bp, COMMODITY 6bp | `audit_trail/slippage_validator.py` | — | Realistic post-cost metrics | 4h |
| **P1-6** | **Build disagreement gate** — require ≥3 independent source systems agree before emission | `audit_trail/quality_gates.py` | — | Reduces noise picks by 40-60% | 8-12h |
| **P1-7** | **Auto-expire stale picks** — anything >48h with no exit force-resolved | `audit_trail/universal_pick_resolver.py` | — | Cleans data, improves resolution rate | 4h |
| **P1-8** | **Closed-pick attribution enrichment** — every resolved pick carries `conviction_tier`, `smart_score`, `which_gates_passed`, `source_emitter` | `audit_trail/recorder.py` | — | Enables per-tier edge analysis | 4h |
| **P1-9** | **Halt FUTURES emitter** — n=12, all strategies blocked, zero edge | config + workflow gate | MERGED T2-04 | Stops wasting compute on dead class | 1h |
| **P1-10** | **`local_fast_filter.py`** — 80-line hot path before ML scoring, PF≥1.55 WR≥52% target | new module | MERGED T2-03 | Fast pre-filter for 300+ closes | 4h |

### PHASE 2: Edge Mining (Days 14-45) — P1

| ID | Action | File(s) | Swarm Task | Expected Impact | Effort |
|----|--------|---------|------------|-----------------|--------|
| **P2-1** | **Pre-register + test H-009** (COMMODITY inventory-surprise × roll yield) | `tools/new_signal_research.py`, `tools/edge_stability_harness.py` | — | First genuine COMMODITY edge candidate | 16-24h |
| **P2-2** | **Pre-register + test H-010** (EQUITY PEAD, SUE-based) | `tools/new_signal_research.py`, `tools/edge_stability_harness.py` | — | First genuine EQUITY edge candidate | 16-24h |
| **P2-3** | **Pre-register + test H-011** (ETF 12-1 momentum) | `tools/new_signal_research.py`, `tools/edge_stability_harness.py` | — | First genuine ETF edge candidate | 12-16h |
| **P2-4** | **Pre-register + test H-013** (CRYPTO UTC-hour filter) | `audit_trail/quality_gates.py`, `tools/edge_stability_harness.py` | `_task_crypto_utc_hour_filter.md` | Free, high-leverage CRYPTO lift | 8h |
| **P2-5** | **Pre-register + test H-014** (trust_score replaces confidence) | `alpha_engine/trust_score.py`, `tools/edge_stability_harness.py` | — | Fixes anti-edge ranking across all classes | 8h |
| **P2-6** | **COMMODITY `multi_asset_cot` verify** — CT=F cap ≤40%, diversify to GC/HG/ZC, COT lag correction (3-day stale mark) | `audit_trail/edge_filters.py`, `alpha_engine/config.py` | Kimi PR_PLAN M-001, M-002 | Push COMMODITY toward n≥100, fix concentration | 8h |
| **P2-7** | **CRYPTO daily hot-list ingestion** — top 50 gainers by 24h volume + 4h momentum (expand 12→40+ symbols) | `alpha_engine/universe_expander.py` | — | Massive universe lift | 8h |
| **P2-8** | **FOREX isolated `cta_replicator` paper** — class stays blocked, but isolate best family (PF 2.514, n=109) for study | `paper_trading/` | — | Study-only, no emission | 4h |
| **P2-9** | **H-035 intraday probe** — signed volume imbalance / liquidation reversion at tick resolution (Binance 1m + aggTrade) | `tools/` new fetcher | MERGED T3-01, T3-02 | **Only bet worth funding** for new edge (5-20% P(admissible)) | 16-24h |
| **P2-10** | **EQUITY VIX regime gate** — merge VIX<22 branch from equity_vix_regime_breakthrough | `audit_trail/vix_regime_gate.py` | `_task_equity_vix_regime_gate.md` (create) | Regime-aware EQUITY filtering | 4h |
| **P2-11** | **Pick traceability system** — pick_gate_decisions table, pick_lifecycle_events, what-if replay engine | `audit_trail/pick_feature_store.py`, new `core/pick_lifecycle_logger.py` | Kimi `PICK_TRACEABILITY_SPEC` | Enables filter forensics, false-negative detection | 16-24h |

### PHASE 3: Scale & Harden (Days 45-90) — P2

| ID | Action | Expected Impact | Effort |
|----|--------|-----------------|--------|
| **P3-1** | **Paper trade filtered system 30+ days** — TradingView paper, $200-$1000 sandbox | Non-negative CLV, post-cost expectancy > 0 | Ongoing |
| **P3-2** | **Expand to 200+ symbols** across all classes with automatic onboarding | Massive universe lift | 2 weeks |
| **P3-3** | **Kill-switch automation** — rolling WR/PF monitors auto-disable strategies | Prevents alpha decay drag | 3 days |
| **P3-4** | **Polymarket/Kalshi prediction market signals** — genuinely new input class | New edge source | 1 week |
| **P3-5** | **On-chain data integration** (Glassnode, DefiLlama) — test parked sidecar modules | New edge source | 2+ weeks |
| **P3-6** | **CRYPTO tick data archive** — Tardis vs free Binance aggTrade for H-012/H-035 | Enables tick-level hypotheses | 1 week setup |

---

## 5. WEEKLY RESEARCH LOOP (Ongoing)

```
build_top10 → strategy_harvest_round.py --phase all → harness pre-reg per class → verdict
```

1. **Monday:** Run `tools/build_top10_strategies_per_class.py` → `TOP10_STRATEGIES_PER_ASSET_CLASS_*.md`
2. **Tuesday:** Run `tools/strategy_harvest_round.py --phase all` → meta-debate prompts → cloud AI consensus (Grok API + Ollama local: `qwen2.5-coder:14b` for balanced, `qwen3:14b` for reasoning)
3. **Wednesday:** Pre-register top consensus candidate as new H-XXX in `reports/hypothesis_registry.json` (M-107: commit registry BEFORE any backtest)
4. **Thursday-Friday:** Implement + test through `edge_stability_harness.py` → verdict ADMISSIBLE/REJECTED
5. **Friday:** Update `reports/NORTH_STAR_SCORECARD.md`

### Local AI Stack for Swarm Runs

| Use case | Model | tok/s (RTX 5070) |
|----------|--------|------------------|
| Bulk screen | `smollm2:1.7b`, `llama3.2:1b` | 165–266 |
| Balanced harvest | `qwen2.5-coder:7b` | ~118 |
| Deep tables | `qwen2.5-coder:14b-instruct-q4_K_M` | ~62 |
| Reasoning 14B | `qwen3:14b` + `num_gpu=99`, `num_predict≥1200` | ~185s |
| 70B+ | `gpt-oss:120b-cloud` or Grok API | not local VRAM |

Commands: `python tools/idea_harvest_mega.py --tier all` · `python tools/ollama_gpu_push_benchmark.py --phase all`

---

## 6. SCORECARD — TRACK PROGRESS

Create `reports/NORTH_STAR_SCORECARD.md` updated weekly:

| Metric | Current | Target (Tier-2) | Target (Tier-1) | Status |
|--------|---------|-----------------|-----------------|--------|
| **Admissible signals** | 0/12 tested | ≥1 per class | ≥3 per class | 🔴 |
| **CRYPTO PF (policy_clean_net)** | 0.66 | ≥1.5 | ≥2.0 | 🔴 |
| **CRYPTO WR** | 44.4% | ≥50% | ≥55% | 🔴 |
| **CRYPTO n** | 1127 | ≥100 | ≥200 | ✅ |
| **COMMODITY PF** | 1.42 | ≥1.5 | ≥2.0 | 🟡 |
| **COMMODITY WR** | 54.5% | ≥50% | ≥55% | ✅ |
| **COMMODITY n** | 55 | ≥100 | ≥200 | 🔴 |
| **EQUITY PF** | 0.25 | ≥1.5 | ≥2.0 | 🔴 |
| **EQUITY WR** | 20.0% | ≥50% | ≥55% | 🔴 |
| **EQUITY n** | 5 | ≥100 | ≥200 | 🔴 |
| **FOREX PF** | 1.49* | ≥1.5 | ≥2.0 | 🟡* |
| **FOREX WR** | 56.1%* | ≥50% | ≥55% | ✅* |
| **FOREX n** | 148 | ≥100 | ≥200 | ✅ |
| **ETF n** | 2 | ≥100 | ≥200 | 🔴 |
| **BOND n** | 5 | ≥100 | ≥200 | 🔴 |
| **Forward resolution rate (non-crypto)** | 0% | ≥80% | ≥95% | 🔴 |
| **Active crypto symbols** | 12 | ≥50 | ≥200 | 🔴 |
| **Hypotheses tested** | 12 | 20 | 30 | 🟡 |
| **Hypotheses admitted** | 0 | ≥3 | ≥10 | 🔴 |

*\*FOREX class-blocked at 0% risk cap; metrics shown for study only.*

---

## 7. DECISIONS NEEDING OPERATOR APPROVAL

| Decision | Swarm Recommendation | Status |
|----------|---------------------|--------|
| Buy GX10 in 90d | **No** — revisit after 60d pipeline green + tick fine-tune workload | ☐ |
| `EMITTER_WHITELIST_ENFORCE=1` | **After** 200-close forward clean window (shadow first) | ☐ |
| Tick data budget | Tardis vs free Binance aggTrade (peer Opus rec: start free) | ☐ |
| Commit strategy harvest tools to main | 8 files + reports from 05-19 session | ☐ |
| Freeze EQUITY/ETF/BOND new emissions (90d) except PEAD/trust_score | Yes — concentrate effort on CRYPTO/COMMODITY/FOREX | ☐ |
| FOREX stays at 0% risk cap | Yes — unanimous across all rounds | ☐ |

---

## 8. GUARDRAILS

1. **No score ranks or gates picks** unless it clears `edge_stability_harness.py` (eff≥0.30, same sign, ≥3/5 windows)
2. **No real-money sizing** until ≥4 weeks paper-traded with non-negative CLV and post-cost expectancy > 0
3. **Pre-register every hypothesis** before touching data — no p-hacking
4. **`[skip ci]` on all workflow commits** — prevent infinite trigger loops
5. **Document every fix** in `updates/` with `.MD` file per AGENTS.md
6. **Only push own changes** — never push commits from other agents/tools without approval
7. **No auto-run forbidden scripts** (`check_active_picks.py`, `smart_picks_engine.py`) — run only when explicitly requested

---

## 9. KEY FILE REFERENCE

| Purpose | Path |
|---------|------|
| Edge stability harness (THE GATE) | `tools/edge_stability_harness.py` |
| Edge filter engine v3 | `tools/edge_filter_engine_v3.py` |
| New signal research | `tools/new_signal_research.py` |
| Pick traceback | `tools/pick_traceback.py` |
| Quality gates | `audit_trail/quality_gates.py` |
| Edge filters | `audit_trail/edge_filters.py` |
| PF registry (canonical) | `audit_dashboard/data/pf_registry.json` |
| Emitter whitelist | `alpha_engine/emitter_whitelist.py` |
| Strategy blocklist | `alpha_engine/strategy_blocklist.py` |
| Trust score | `alpha_engine/trust_score.py` |
| Universal pick resolver | `audit_trail/universal_pick_resolver.py` |
| Hypothesis registry | `reports/hypothesis_registry.json` (create if missing) |
| Edge verdict (authoritative) | `reports/EDGE_VERDICT_2026-05-18.md` |
| Path to proven edge | `reports/PATH_TO_PROVEN_EDGE_2026-05-18.md` |
| TOP10 strategies | `reports/TOP10_STRATEGIES_PER_ASSET_CLASS_2026-05-19.md` |
| Executive summary | `reports/EXECUTIVE_SUMMARY_2026-05-19_CURSOR.md` |

---

## 10. FIRST 48 HOURS — IMMEDIATE ACTIONS

1. **Create `reports/NORTH_STAR_SCORECARD.md`** (this document's §6 as standalone file)
2. **Create `reports/hypothesis_registry.json`** with H-009 through H-014 pre-registered
3. **P0-1: Fix confidence inversion** — add `trust_score` as primary ranking signal behind env gate
4. **P0-2: Kill NULL strategy picks** — add schema validation at pick ingestion
5. **P0-3: Enforce blocklist** — wire `strategy_blocklist.py` into `quality_gates.py` active gate
6. **P0-5: Dashboard single source** — ensure `dashboard_generator.py` reads only `policy_clean_net`

---

*This document is the single source of truth for the north star objective. All commits should advance one or more items in this plan. If a PR does not map to a P0/P1/P2 item here, it is a goal mismatch unless P0 prod-protect.*
