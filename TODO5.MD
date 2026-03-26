# TODO5 — Master Consolidated Roadmap: Hedge-Fund-Grade Picks (2026-03-26)

**Goal:** Trustworthy, auditable picks with 55-62%+ WR and positive risk-adjusted returns.
**Status:** 6 critical fixes shipped, 15 root causes identified, pipeline hardened.

---

## PEER WORK TRACKER

### Peer: 1nq79mga — ML 15m Kill + Inverse Strategy Deployment
**Commit:** `6f7d185436` — fix: kill ML 15m models + deploy 6 proven inverse strategies

#### Completed
- [x] Killed ML 15m models (47% WR, -1.72% PnL — anti-predictive at this timeframe)
- [x] Deployed 6 proven inverse strategies (flip structural losers to ~78% WR)
- [x] Inverse strategies wired into production scanner

#### Remaining
- [ ] Verify inverse strategies are generating ACTIVE picks in `active_picks.json` (not stuck in mutation engine)
- [ ] Add `binance_smart_money` and `hl_funding_fade` to PERMANENTLY_KILLED (-77% combined PnL on 19 trades)
- [ ] Monitor inverse strategy forward WR (target: 70%+ sustained over 50+ trades)
- [ ] Walk-forward validate each inverse strategy individually

---

### Peer: 9384deiv — Method C Scoring + RSI Enrichment + Regime Labels
**Commits:** `b4006b6733` (Method C), `367e13b7a6` (RSI/VOL enrichment), regime labels

#### Completed
- [x] Switched elite_score to Method C (ML-first) — 48% top-bottom separation vs 26% (Method A)
- [x] RSI/VOL/regime enrichment for all 40 crypto active picks (was 96% blank)
- [x] Regime labels deployed (BULL/BEAR/CHOP classification)
- [x] Polymarket crypto-only filter (4/500 markets kept)
- [x] NMTD timeout fix: 14→30 min (`54cc93f20c`)

#### Remaining
- [ ] Re-evaluate Method C calibration after SL gap-through fix (historical PnL included 5-11x inflated losses)
- [ ] Implement regime-aware TP/SL (tighter in CHOP, wider in TREND)
- [ ] Verify RSI IC as predictor (only 4 of 21 components predict winners — is RSI one of them?)
- [ ] Consider relaxing Polymarket crypto filter (some macro markets correlate with crypto direction)
- [ ] Verify NMTD picks reaching active_picks.json after timeout fix

---

### Peer: fdi8fcyb — PM Forward Test + Forex + Copy Trader Investigation
**Summary:** PM forward test (+$0.89, 3 positions near resolution), forex min-hold fix, copy trader analysis

#### Completed
- [x] PM forward test running (6 positions, net +$0.89 — first PM data ever!)
- [x] Forex minimum hold time investigation
- [x] Copy trader investigation: confirmed market makers not directional traders
- [x] GitHub Actions health checks

#### Remaining
- [ ] Track PM forward test resolution (3 positions near exit — this is our first PM performance data EVER)
- [ ] Validate HFT filter is rejecting correct traders in `qualified_traders.json`
- [ ] Coordinate forex hold time with i8mbe7tv's 2d setting in forward_validator
- [ ] Monitor GitHub Actions for failed runs after our batch of fixes

---

### Peer: 4svczvs4 — Data Flow Investigation + Orphan Sources
**Commit:** `37807242e5` — feat: wire 9 orphaned data sources into dashboard generator

#### Completed
- [x] Investigated data flow from all crypto/forex/equity sources into audit dashboard
- [x] Wired 9 orphaned data sources into dashboard generator
- [x] Identified copy_trader_intel invisibility to dashboard

#### Remaining
- [ ] Verify PM → consensus → orchestrator → active_picks.json flow is connected (PM orchestrator fixed by i8mbe7tv)
- [ ] Fix copy_trader_intel dashboard visibility (source_system key mismatch?)
- [ ] Check MySQL sync gap (only 87 of 636+ picks reaching ejaguiar1_stocks — 36 sources missing)
- [ ] Verify KIMI double-counting fix (same 15 picks in 2 JSON_PICK_SOURCES entries)
- [ ] Confirm 312 LuxAlgo closed picks are now visible in dashboard

---

### Peer: i8mbe7tv (me) — Cross-Asset Autopsy + Pipeline Fixes
**See TODO2.MD for full details.**

#### Completed (6 fixes shipped)
- [x] SL/TP gap-through fix (commit `47789e577d`)
- [x] PM merge confidence 0.80→0.60 + inline price enrichment (commit `8719296609`)
- [x] Copy trader HFT filter: 4h min hold, stale cleanup, conf 0.60 cap (commit `38e4430617`)
- [x] Forex TP calibration: 0.8%→0.3% across 11 files
- [x] ML symbol expansion: 4→13 symbols
- [x] Kill list prefix bug: 7 files fixed

#### Remaining
- [ ] Fix Polymarket whale tracker API (returns 0 wallets)
- [ ] Fix Kalshi markets API (returns empty)
- [ ] Cap crypto ML TP at 15% (FETUSDT has 47% TP — too aggressive for hedge fund risk)
- [ ] Recalibrate commodity TP to 2-3% (currently 5-19%)

---

## CONSOLIDATED PRIORITY ROADMAP

### P0 — Critical (blocks hedge-fund credibility)
| # | Task | Owner | Status |
|---|------|-------|--------|
| 1 | ~~SL gap-through fix~~ | i8mbe7tv | DONE |
| 2 | ~~Copy trader HFT filter~~ | i8mbe7tv | DONE |
| 3 | ~~Forex TP calibration~~ | i8mbe7tv | DONE |
| 4 | ~~Kill ML 15m models~~ | 1nq79mga | DONE |
| 5 | ~~Method C scoring~~ | 9384deiv | DONE |
| 6 | Kill binance_smart_money + hl_funding_fade | 1nq79mga | TODO |
| 7 | Verify inverse strategies produce live picks | 1nq79mga | TODO |
| 8 | Verify NMTD picks flowing after timeout fix | 9384deiv | TODO |

### P1 — High (improves WR from ~35% toward 55%+)
| # | Task | Owner | Status |
|---|------|-------|--------|
| 9 | Re-evaluate Method C after SL fix | 9384deiv | TODO |
| 10 | Fix PM whale tracker + Kalshi API | i8mbe7tv | TODO |
| 11 | Wire orphan sources to dashboard | 4svczvs4 | DONE |
| 12 | Fix copy trader dashboard visibility | 4svczvs4 | TODO |
| 13 | Track PM forward test outcomes | fdi8fcyb | IN PROGRESS |
| 14 | Cap crypto ML TP at 15% | i8mbe7tv | TODO |
| 15 | Regime-aware TP/SL adjustment | 9384deiv | TODO |

### P2 — Medium (structural improvements)
| # | Task | Owner | Status |
|---|------|-------|--------|
| 16 | Commodity TP recalibration (5-19% → 2-3%) | i8mbe7tv | TODO |
| 17 | MySQL sync gap (87/636 picks) | 4svczvs4 | TODO |
| 18 | Walk-forward validation for Wave 2 ML symbols | ms6wyhav | TODO (peer offline) |
| 19 | Equity curve tracking (no real drawdown calc) | unassigned | TODO |
| 20 | Slippage/commission modeling (0.1% eats 33% of edge) | unassigned | TODO |

### P3 — Future (nice to have)
| # | Task | Owner | Status |
|---|------|-------|--------|
| 21 | Regime-specialist ML models (per BULL/BEAR/CHOP) | unassigned | TODO |
| 22 | WebSocket real-time validation (sub-minute) | unassigned | TODO |
| 23 | Prediction market arbitrage (Kalshi vs Polymarket) | unassigned | TODO |
| 24 | GRU model deployment (A/B showed GRU > RF > XGB) | unassigned | TODO |

---

## SUCCESS CRITERIA

To claim "hedge-fund-grade":
1. **WR >= 55%** on 100+ closed trades (currently ~35%)
2. **Positive Sharpe >= 1.0** after slippage
3. **Max drawdown < 15%** (portfolio level)
4. **No single trade > 5% of PnL** (currently FETUSDT = 153.6%)
5. **Walk-forward validated** (at least 3 strategies pass OOS test)
6. **Auditable exits** — every close has TP_HIT/SL_HIT/TIME_EXPIRY with exact price (no more PRICE_RESOLVED guesses)
7. **Real-time enrichment** — RSI, volume, regime populated on 90%+ of picks (was 4%, now improving)
