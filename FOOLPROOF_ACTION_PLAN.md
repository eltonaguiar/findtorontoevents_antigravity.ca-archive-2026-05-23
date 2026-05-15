# FOOLPROOF ACTION PLAN — Live Trading Protocol v1

**Date:** 2026-05-14
**Source:** Grok quant audit of findtorontoevents.ca/audit + 55k resolved trades
**Goal:** Break out of the backtesting trap and reach real-money deployment on COMMODITY within 30 days

---

## System Health Snapshot (2026-05-14T01:22Z)

| Class | PF | Active | Closed | Status | Edge Assessment |
|-------|-----|--------|--------|--------|-----------------|
| CRYPTO | 1.34 | 30 | 2,911 | stable | Volume drag, confidence inversion |
| EQUITY | 1.55 | 4 | 269 | stable | ML accuracy 83%+, low volume |
| COMMODITY | 4.03 | 0 | 59 | stable | **BEST EDGE** — DSR 1.0 on cot_positioning |
| FOREX | 0.81 | 2 | 145 | stressed | SHORT bias documented (57%+ WR) |
| ETF | 1.41 | 3 | 104 | stable | VIX gate activated, 84 symbols |
| BOND | 0.66 | 0 | 12 | thin_sample | FRED timeout blocker |
| FUTURES | None | 0 | — | insufficient | No strategies, no scanner |

**Overall:** 55k+ resolved trades, -3.56% avg return, 11.13% WR, PF 0.46 — **system is still negative expectancy.**

---

## The Gate System v1 (Non-Negotiable)

Every strategy must pass ALL gates or be killed. No exceptions.

### Level 1: Paper-Cut Gate (Minimum Viable Validation)
- Out-of-time split: train 60% / validation 20% / test 20% (test touched only once)
- Monkey test: strategy must beat 95th percentile of 1,000 random strategies
- Metrics: Sharpe > 1.0, PF > 1.5, >100 trades, WR > 50%
- Regime test: must work in at least 2 volatility regimes
- **Decision:** Pass → Level 2. Fail → KILL or radical mutate (no parameter tweaks)

### Level 2: Slippage & Reality Gate
- Apply realistic costs: crypto 0.1% RT, stocks 0.001 + borrow, FX spread
- Liquidity filter: position < 1% ADV
- Latency simulation: 100-500 ms delay
- Weekend test: turn off Friday, on Monday — still profitable?
- **Decision:** Net profit after costs > 50% of gross → Level 3

### Level 3: Safety Architecture Gate
- Hard circuit breakers: daily loss 2%, weekly 5%, 3 consecutive losses → 24h cooldown
- Quarter-Kelly sizing + max 2% risk per trade
- Correlation check: no >3 strategies correlated >0.7
- Kill switch: auto-shutdown if rolling 30-day Sharpe < 0.5
- **Decision:** All safety tested in simulation → Level 4

### Level 4: Skin-in-the-Game (Micro-Deployment)
- $500-$2,000 real capital for 30 days (not paper)
- Shadow test: run paper + live in parallel
- Journal every deviation
- **Decision:** Live Sharpe > 0.7× backtest, drawdown respected → scale to 10%. Fail → back to Level 2 or KILL

### Level 5: Expansion Decision Matrix
- Only expand to options/futures/forex after 3 asset classes are profitable live for 90 days
- Rule: **Cannot add a 4th asset class until the first 3 are live-profitable**

---

## Per-Asset-Class Roadmap (Next 7 Days)

### COMMODITY — Priority 1 (Already Strongest Edge)

**Status:** PF 4.03 live, DSR 1.0 on cot_positioning, but 0 active picks (score floors block admission)

**Already Done (recent commits):**
- [x] COT contracts expanded 7→21 (commit 2867d3fc92)
- [x] Elite floor lowered 55→45 (config.py:240)
- [x] VIX gate activated (commit 2867d3fc92)
- [x] 4-tier circuit breaker (commit b9fb94b4d0)

**Remaining Actions:**
- [ ] Wire COT commercial z-score gate into `quality_gates.py` — COT z-score > +1.0 + WoW buying > +5k contracts → +2.8pp WR lift, PF > 4.5
- [ ] Run cot_positioning on CT=F with lag-corrected backtest
- [ ] Add COT feature enrichment to `extract_features()`
- [ ] Add commodity-specific score booster: DXY inverse (+6), COT alignment (+6)
- [ ] Target: PF > 4.0, DSR 1.0 → Level 4 micro-deployment by 2026-05-23

### EQUITY — Priority 2

**Status:** PF 1.55, ML gatekeeper accuracy 83%+, only 4 active

**Already Done:**
- [x] Elite floor lowered 60→40 (config.py:237)
- [x] VIX regime gate activated
- [x] YC regime gate activated

**Remaining Actions:**
- [ ] Per-class `ml_score` gate ≥ 55 — high gatekeeper_score is the edge
- [ ] Add FRED GDP/ISM macro overlay
- [ ] Wire 20 new equity/commodity strategies from `new_equity_commodity_strategies_20.py`
- [ ] Backtest `equity_vix_regime_momentum` and `equity_sector_rotation_momentum` from baby_strategies

### CRYPTO — Priority 3 (Rescue Mode)

**Status:** PF 1.34, 30 active, dominates volume but drags PnL (confidence inversion, volume drag)

**Already Done:**
- [x] Elite floor at 70 (original)
- [x] Source staleness audit (commit c20fd948bb)
- [x] Concept-drift auto-pause gate (commit 92f0e55182)

**Remaining Actions:**
- [ ] Tuesday-only hard filter: Tuesday has +18% WR lift due to institutional flow patterns
- [ ] Cap `quan_engine` to 12% of active picks (documented volume drag source)
- [ ] Fix confidence inversion: confidence 0.85+ had 33.9% WR vs 0.70-0.84 at 54.4% WR
- [ ] Block `ml_crypto_predictor` below confidence 0.70 (already in STRATEGY_MIN_CONFIDENCE)

### FOREX — Priority 4

**Status:** PF 0.81, stressed, 2 active, SHORT bias documented (57%+ WR SHORT vs 10-35% LONG)

**Already Done:**
- [x] Elite floor lowered 70→60 (config.py:239)
- [x] JPY-cross BUY kill active
- [x] `forex_rsi2_mean_reversion` permanently killed (was the biggest drag)

**Remaining Actions:**
- [ ] SHORT-only preference gate: +10 score for SHORT, -20 for LONG (unless proven WR ≥ 50%)
- [ ] Re-evaluate `myfxbook_retail_contrarian` block after phantom data resolution
- [ ] Unblock `ig_contrarian_sentiment` LONG direction (Sharpe 5.87 backtest) after phantom fix
- [ ] Add session liquidity gate: only emit during London/NY overlap

### BOND — Priority 5

**Status:** PF 0.66, 0 active, 5 strategies coded but scanner broken

**Already Done:**
- [x] `BOND_ENABLE_YIELD_CURVE` env var added (commit c49fa17250)
- [x] `SKIP_FRED=1` in workflow

**Remaining Actions:**
- [ ] Fix FRED secret to unblock credit spread and macro data
- [ ] Verify TLT/IEF/SHY/LQD/HYG yfinance data pipeline works without FRED
- [ ] Run `bond_scanner.py --merge` manually to generate first picks
- [ ] Backtest `bond_connors_rsi2` (Connors on TLT/IEF/LQD) — only needs OHLC, no FRED

---

## Kill Criteria

Any strategy failing these is killed immediately:
1. Level 1 Monkey test (beats random 95th percentile)
2. Level 2 after-cost net profit < 50% of gross
3. Rolling 30-day Sharpe < 0.5
4. 3 consecutive losses → 24h cooldown
5. PF < 1.0 over 50 trades

---

## Daily Workflow (GitHub Actions)

| Time (ET) | Action | Status |
|-----------|--------|--------|
| 05:30 | zero_pnl_detector + ab_analysis | ✅ Wired |
| 06:00 | Alpha engine scan (all asset classes) | ✅ Wired |
| 06:10 | Bond scanner | ✅ Wired (FRED blocked) |
| 06:30 | ETF scanner | ✅ Wired |
| 07:00 | Dashboard payload generation | ✅ Wired |
| Nightly | COT feature_store update | [ ] Wire |
| Nightly | Auto-commit A/B panel + zero-PnL report | [ ] Wire |

---

## First Real-Money Target

**Asset:** COMMODITY
**Strategy:** cot_positioning on CT=F
**Capital:** $500-$2,000
**Date:** 2026-05-23 (after lag-corrected verification)
**Pre-conditions:**
- COT z-score gate implemented and tested
- Lag-corrected backtest confirms DSR 1.0
- Level 1-3 gates passed in simulation
- Paper pilot shows consistent PF > 3.0

---

## Files to Create / Modify This Session

1. **`FOOLPROOF_ACTION_PLAN.md`** — this file
2. **`/audit-check` command** — quick per-asset health snapshot tool
3. **`audit_trail/quality_gates.py`** — COT z-score gate for COMMODITY
4. **`audit_trail/quality_gates.py`** — FOREX SHORT penalize-LONG enforcement
5. **`alpha_engine/score_booster.py`** — Tuesday filter for CRYPTO
6. **`updates/2026-05-14-enhancement-plan-v2.md`** — updated plan with Grok integration

---

## Section X — 2026-05-15 hedge-fund gap analysis

**Gap to world-class hedge fund — per asset class:**

| Class | Live PF | Gap to PF>2 | Action |
|---|---|---|---|
| COMMODITY | 2.08 (resolved-v2 n=816) | already there | **REAL MONEY CANDIDATE** — cotton (CT=F) sub-class PF 10.94 on n=39 confirmed; awaiting Stage F real-money pilot per 6-Level Gate-to-Money |
| EQUITY | 1.42 (T2 candidate, n=428) | needs +0.58 PF or n→1000 | factor sleeves + extended OOS |
| ETF | 1.20 (borderline, n=88) | needs n→200 + PF→1.5 | wait for accrual |
| CRYPTO | 1.26 (sub-T2, n=8162) | needs −20% volume share on `quan_engine` drag (PF 0.66, 21% vol) | quan_engine quarantine pending |
| BOND | 1.72 (meets T2 thresholds, n=18) | needs n→100 floor | thin data — keep accruing |
| FOREX | 0.27 (genuine sub-floor, n=1249) | requires mutation-before-kill cycle | deep-dive gate open |
| FUTURES | n=2 | needs accumulation 90d | Donchian breakout system |

**5 prioritized enhancements to bridge to world-class:**

1. **Resolver gap close** (P0 long-pending) — multiple agents have flagged 0/3,500 unresolved as the #1 blocker. Live `picks.recent_closed` now shows 3,500 resolved per `dashboard_data.json` so this MAY already be resolved post-`outcome_resolver.py:115-126 PNL_WIN_THRESHOLD_BY_CLASS` fix (2026-04-28). Verify before any new architecture work.
2. **Cotton-style proof per asset class** — for any class claiming Tier-2 candidacy, require evidence pack: (a) walkforward decay≥0 across 3+ folds, (b) PSR>0.95, (c) DSR>0.95, (d) live 30 picks at projected PF on live tape (not historical). COMMODITY/CT=F has DSR=1.0000 + PF 10.94 already; needs (d).
3. **Swarm pick provenance** — current `swarm_picks_data.picks` (38 entries) is single-model (claude-opus-4-7) with persona prompts, NOT multi-model. Route personas to genuinely different underlying models (Sonnet, Haiku, Grok, DeepSeek) for real ensemble diversity.
4. **Statistical-edge finder** — implement Lopez de Prado PBO/CPCV harness (not just per-strategy backtest) so we surface edges that survive structural overfitting. Memory `project_cpcv_gap_2026_04_28` already says it's missing.
5. **Cross-AI stat validation** — 4 different AIs run our performance numbers from `audit_dashboard/data/dashboard_data.json` and report WR/PF. If 4 AIs converge to the same numbers (e.g. all four say COMMODITY PF 2.08 / WR 48.7%), trust climbs. If not, surface the divergence.
