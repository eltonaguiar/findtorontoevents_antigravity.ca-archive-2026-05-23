# TODO1: Cross-Asset Performance Autopsy & Fix Sprint

**Session:** March 26, 2026 (04:00 AM EST)
**Goal:** Investigate why performance is low across all asset classes despite copying "the best" traders/systems, and fix critical pipeline bugs.

---

## COMPLETED

### 1. Investigation Phase (4 Parallel Subagents)

#### 1a. Copy Trader Pipeline — 31% WR, -91% PnL
- **7 root causes identified:**
  1. 95% of "qualified" traders are HFT/market-makers (hold <6 min) — edge un-copyable at 30-min scan
  2. Entry drift tracking broken (`original_trader_entry = entry_price` always 0%)
  3. All 28 active picks are 2-7 days stale
  4. **SL gap-through bug** — exits at live_price, not SL price (LITUSDT: -27% on 2.5% SL = 11x)
  5. TP/SL widening (8%/4%) makes TP unreachable for HFT traders
  6. Fake ML scores (ml_score = confidence)
  7. Every platform loses — binance_smart_money + hl_funding_fade = -77% PnL on 19 trades

#### 1b. Prediction Market Pipeline — Completely Dead
- 0 picks have EVER reached production
- Whale tracker: Polymarket scraper returns 0 wallets
- Kalshi: finds 9 events but markets API returns empty for all
- Consensus required 2+ sources but only 2/4 work, and they conflict
- entry=0/TP=0/SL=0 by design — downstream enricher never sees PM picks

#### 1c. Forex — 0 TP Hits in 26 Trades
- TP targets (0.8-1.7%) unreachable for forex volatility (0.1-0.5%/day)
- "Wins" capture only 3-40% of TP target
- cta_tsmom_blend: academic monthly strategy forced into daily execution = 22% WR

#### 1d. Equity & Commodity
- yahoo_analyst_consensus used 12-month analyst targets as swing TP (now PERMANENTLY_KILLED)
- Commodity TP 5-19% on assets that move 1-3%/day
- PRICE_RESOLVED exit creates asymmetric wins (+0.2%) vs losses (-3.0%)

#### 1e. Incubator Backtests
- Grid Trading: Broken position accounting (18K+ open positions), abandoned
- Bollinger MeanRev: Total wipeout (-87% to -100%), abandoned
- RSI Momentum: Only viable incubator strategy (SOL 1d: +85%, Sharpe 0.47)

#### 1f. Kill List Prefix Bug Audit
- 7 files fixed with `::` prefix mismatch bug
- 5 files were already correct

#### 1g. ML Symbol Coverage Expansion
- 9 new symbols added to ml_strategy_reviver.py (TRX, OP, LINK, AVAX, SUI, ARB, APT, LTC, ZK)
- Coverage: 4 → 13 symbols, WR range 67-100%

#### 1h. ML Crypto Predictor Cache Fix
- data_fetcher.py: Replaced mtime-based cache with content-based (parquet last candle timestamp)
- live_predictor.py: Broke circular dependency in candle gate
- .gitignore: Added klines/ directory
- Deleted 498 stale parquet files + stale last_scan_state.json

---

### 2. Fixes Applied & Committed

| Fix | File | Commit | Impact |
|-----|------|--------|--------|
| SL/TP gap-through | `force_close_breached.py` | `47789e577d` | Prevents 5-11x loss amplification |
| PM merge confidence 0.80→0.60 | `orchestrator.py` | `8719296609` | Unblocks PM signal flow |
| PM inline price enrichment | `orchestrator.py` | `8719296609` | Fixes entry=0/TP=0/SL=0 |
| Updates page entry | `updates/index.html` | `3642e51423` | Documented all findings |
| Copy trader HFT filter | `copy_trader_intel/main.py` | `38e4430617` | Filters HFT <4h hold, stale >24h, conf cap 0.60 |
| Forex TP calibration (11 files) | `forex_strategies.py` + 10 more | pushed | TP 0.8%→0.3%, SL 0.6%→0.2%, hold 5d→2d |

---

### 3. Peer Coordination
- 9 peers active in repo
- Shared findings with 5zajmzss (deep investigation overlap)
- mssqa07u executing Phase 1 hedge fund sprint (killing binance_smart_money)
- 314emojt had PM forward test concern — answered (PM was never live)

---

## COMPLETED (Background Agents — Both Done)

### 4a. Copy Trader HFT Filter Fix (DONE — commit `38e4430617`)
- HFT lookup from qualified_traders.json — cross-references trader profiles
- 4-hour minimum hold — traders with median hold <4h get `qualified: false`
- Stale pick filter — picks >24h old marked STALE and removed
- Confidence hard cap 0.60

### 4b. Forex TP Calibration (DONE — 11 files fixed, pushed)
- TP cap: 0.8-1.0% → 0.3% (achievable in 1-2 days)
- SL cap: 0.5-0.6% → 0.2% (1.5:1 R:R)
- Forex min hold: 5d → 2d
- Files: forex_strategies, proven_forex_strategies, cta_strategy_replicator, adaptive_tp_sl, non_crypto_policy, config, pick_accelerator, volume_microstructure_strategies, community_strategies, forward_validator, multi_asset_test_portfolios

---

## REMAINING (Priority Order)

### P0 — Stop the Bleeding
- [x] SL gap-through bug — FIXED
- [x] Copy trader HFT filter + stale cleanup + confidence cap — FIXED
- [x] Forex TP calibration 0.8%→0.3% across 11 files — FIXED
- [ ] Validate forex TP fix generates TP hits (needs forward test data)

### P1 — Revive Dead Systems
- [x] PM orchestrator merge confidence lowered — FIXED
- [x] PM inline price enrichment — FIXED
- [ ] Fix Polymarket whale tracker (scraper returns 0 wallets — API changed?)
- [ ] Fix Kalshi markets API (returns empty for all events — format mismatch?)
- [ ] Debug PM consensus to verify signals now flow end-to-end

### P2 — Structural Improvements
- [ ] Fix PRICE_RESOLVED exit asymmetry — implement trailing TP or min win threshold
- [ ] Fix commodity TP targets (5-19% → 2-3%)
- [ ] Validate walk-forward results for inverse strategies
- [ ] Grid Trading: rewrite position management if worth salvaging

### P3 — Forward Validation
- [ ] Track forex picks with new 0.3% TP — do we get TP hits now?
- [ ] Track PM picks — do they actually reach active_picks.json?
- [ ] Monitor copy trader filter — does HFT exclusion improve WR?
- [ ] Validate ML symbol expansion — do Wave 2 symbols perform in forward test?

---

## KEY METRICS TO TRACK

| Metric | Before | Target | Current |
|--------|--------|--------|---------|
| Copy Trader WR | 31% | 55%+ | TBD (after HFT filter) |
| Forex TP Hit Rate | 0/26 (0%) | 30%+ | TBD (after 0.3% TP) |
| PM Picks Produced | 0 ever | 1+ per day | TBD (after orchestrator fix) |
| ML Symbol Coverage | 4 | 13 | 13 (done) |
| Overall Portfolio WR | ~35% | 55%+ | TBD |
| SL Amplification | 5-11x | 1.0x | 1.0x (fixed) |
