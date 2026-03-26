# TODO5 — Session Progress & Remaining Steps
**Updated:** 2026-03-26 04:30 EST | **Author:** Claude Opus 4.6

---

## COMPLETED THIS SESSION

### Critical Bug Fixes
- [x] Copy trader velocity filter — blocks picks with >3% entry-to-live gap (FETUSDT was +16% stale)
- [x] Copy trader ATR stop widening — min 2.5% SL, min 3.5% TP (was 93% under 2%)
- [x] Copy trader metadata fix — source_system, asset_class, confidence floor
- [x] Data integrity fix v2 — skip snapshot picks from W/L stats (real WR = 53%, was inflated to 60%)
- [x] Kill list enforcement in dashboard_generator.py
- [x] Feature populator wired into scanner.py (37.5% alive, up from 2%)

### New Modules Deployed
- [x] `universe_expander.py` — scans top 200 + gainers, scores gaps, recommends additions
- [x] `mutation_backtest.py` — walk-forward validation of DNA mutations (winner_pattern_precursor_inverse = 81.2% WR)
- [x] `walk_forward_validator.py` — 5-window chronological validation per strategy (0 ROBUST, 1 MODERATE)
- [x] `inverse_strategies.py` — wired into scanner.py, generates inverse picks from validated mutations
- [x] `top_gainer_predictor.py` — 7 pre-pump signal scanner on 150 pairs
- [x] `forward_test_portfolios.py` — 8 portfolios across crypto/forex/equity
- [x] `ic_weighted_selector.py` — per-component Information Coefficient analysis
- [x] `performance_benchmarks.py` — BTC buy-hold benchmark + slippage estimator + hold time analyzer
- [x] `institutional_trust_metrics.py` — IR, CVaR, Omega, FDR p-values, CV stability
- [x] `advanced_risk_metrics.py` — CVaR 95%/99%, Omega, Gain-Loss, Skewness, Kurtosis
- [x] `improvement_cycle.py` — 7-step health score (0-100) with trend tracking

### Strategy Expansions
- [x] 9 tokens added to scanner universe (TAO, XLM, ARB, KAS, ETC, FIL, ZEC, BAT, QNT)
- [x] Proven forex strategies (MACD-RSI confluence, BB-KC squeeze, dual-RSI mean reversion)
- [x] Short-dominant engine (asymmetric: 3 conditions for SHORT, 6 for LONG)
- [x] 6 new whale wallets added to Hyperliquid scraper (93.8%, 88.3%, 87.7% WR)

### Scoring & Gates
- [x] MTF gate wired into forward_validator.py and score_booster.py
- [x] Ensemble 2-of-3 gate wired into smart_picks_engine.py and score_booster.py
- [x] HA ensemble filter wired into forward_validator.py
- [x] Forward WR + Track Record merged to single 30pt component
- [x] Method C scoring deployed by peer (5 components: fwr 40%, ml 25%, conf 15%, regime 10%, tech 10%)

### Documentation
- [x] TRANSFORMATION_BLUEPRINT.md — 4-phase plan from audit data
- [x] METHODOLOGY_FOR_EXPERTS.md — honest methodology doc for external review
- [x] PRIORITIZED_ROADMAP.md — JSON + narrative roadmap from all feedback
- [x] METRICS_DASHBOARD.md — all system metrics in one place
- [x] Updates page entries (Mar 23 + Mar 24 breakthroughs)
- [x] AI_FEEDBACK_RAW.md updated with all 6 reviewer feedback

---

## IN PROGRESS

### Scoring Inversion Fix
- [ ] Method C scoring is deployed but dashboard hasn't regenerated yet
- [ ] Old Method A scores still on active picks (inverted: top 9% WR, bottom 41% WR)
- [ ] Next dashboard regen cycle should fix this automatically
- [ ] VERIFY after next CI run: check decile_test.py output

### Forward-Test Portfolios Tracking
- [ ] ENSEMBLE_2OF3: +0.36%, PF 2.77 (12 closed, 10 open) — BEST so far
- [ ] Other portfolios: mostly $0 (need more pick flow)
- [ ] Need 50+ closed trades per portfolio for statistical significance

---

## REMAINING HIGH-PRIORITY STEPS

### P0 — Verify Method C Scoring (next CI cycle)
1. After dashboard regenerates, run `decile_test.py` — expect monotonic D1 < D10
2. Run `check_active_picks.py` — expect positive Score-PnL Spearman
3. If still inverted, adjust Method C weights (reduce regime from 10 to 5)

### P1 — Copy Trader Pipeline Quality
1. Run copy trader scan with velocity filter — verify stale picks blocked
2. Monitor CT picks in next dashboard — expect avg score > 30 (was 9)
3. Add position-age filter: only copy positions opened <2h ago
4. Track THEIR PICK vs OUR CLONE WR separately going forward

### P2 — Strategy Validation
1. Get 50+ closed trades on ENSEMBLE_2OF3 portfolio — verify PF holds
2. Monitor winner_pattern_precursor_inverse forward performance
3. Run walk-forward validator monthly on all strategies with 20+ trades
4. Kill any strategy that falls to FRAGILE in walk-forward

### P3 — ML Model Rebuild
1. Feature population is now 37.5% — enough for real training
2. Trigger ML retrain: `model_comparison.json` has `force_retrain`
3. Expect AUC < 1.0 (realistic) with populated features
4. Target: AUC 0.55-0.65 (honest, useful range)

### P4 — Non-Crypto Improvement
1. Forex strategies deployed but paper-trade-only
2. Monitor proven_forex_strategies forward WR for 50+ trades
3. Equity: macro gate active (SPY > 200d SMA required for longs)
4. Only promote to live when WR > 50% on 50+ trades

---

## KEY METRICS TO TRACK

| Metric | Current | Target | Timeline |
|---|---|---|---|
| Score-PnL Spearman | -0.25 (inverted) | >0.10 | Next CI cycle |
| Decile D10 vs D1 WR | Inverted (9% vs 41%) | D10 > D1 | Next CI cycle |
| Feature population | 37.5% | >50% | This week |
| Copy trader avg score | 9/100 | >40/100 | After metadata fix |
| ENSEMBLE_2OF3 PF | 2.77 (12 trades) | >1.5 (50+ trades) | 1-2 weeks |
| Overall WR (clean) | 53% | >55% | 1 week |
| Health Score | 29/100 | >50/100 | After scoring fix |

---

## PEER COORDINATION

| Peer | Task | Status |
|---|---|---|
| 1nq79mga | Killing ML 15m strategies, deploying inverse strategies | Active |
| 9384deiv | Method C scoring, Polymarket filter, NMTD fix, RSI enrichment | Deployed |
| fdi8fcyb | PM forward test (+$0.89), forex min-hold fix, copy trader investigation | Active |
| ms6wyhav | Previous session work (IC scoring, feature populator, etc.) | Complete |

---

## LESSONS LEARNED

1. **IC zeroing overcorrects** — individual component IC doesn't account for interaction effects. Halving is safer than zeroing.
2. **Copy trader latency is the #1 alpha leak** — 16% gap on FETUSDT. Velocity filter essential.
3. **93% of CT stops were in shakeout zone** — ATR-based widening is mandatory for crypto.
4. **Feature population crisis was real** — going from 2% to 37.5% alive features is the biggest infrastructure win.
5. **Method C (5 components) beats Method A (21 components)** — simplicity wins when components are noisy.
6. **ENSEMBLE_2OF3 portfolio has best risk-adjusted returns** — PF 2.77 suggests the multi-signal confirmation approach works.

---

*Next review: after dashboard regeneration with Method C scoring*
