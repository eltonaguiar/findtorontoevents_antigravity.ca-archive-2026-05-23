# Session Review — 2026-05-17 (Session S/T)

Senior quant review of sessions Q, R, S/T deliverables.

## Deliverables this session

### 1. M-063: multi_asset_copytrader FOREX LONG direction block (commit 99a92d8d38)
- LONG: n=603, WR=10.9%, PF=0.140 — JPY-cross concentration (EURJPY WR=1.9%/n=154, USDJPY WR=3.0%/n=133)
- SHORT: n=93, WR=52.7%, PF=1.351 — kept (positive but below T2 PF=1.5)
- Non-JPY pairs: EURGBP PF=3.437, GBPUSD PF=2.449, AUDUSD PF=1.600 — too small to unlock (n=12–24 each)
- Re-evaluate at n=150; conditional EURGBP/GBPUSD LONG unlock at n=20/PF≥2.0

### 2. M-065: White's Reality Check / Hansen's SPA Test (commits 915782926d, 40fd0a8357)
- 24 strategies tested (min n=20 resolved picks), 9 pass SPA
- RC p=0.000, SPA p=0.000 — family-wide edge SURVIVES correction
- Confirmed genuine: cot_positioning (+3.28%/pick, n=134), cftc_cot_commercial_signal (+2.97%/pick, n=131)
- Confirmed losers: forex_carry_momentum (-0.41%), myfxbook_retail_contrarian (-0.44%), cta_cross_asset_tsmom (-0.50%), futures_momentum (-2.76%)
- Extreme outliers: ml_enhanced_TRXUSDT_1d_B_lightgbm (-67.72%/pick, n=24), ml_enhanced_FETUSDT_1d_B_lightgbm (+33.66%/pick, n=25)
- ±5σ winsorize sensitivity: same 9 strategies pass — outliers not driving the result
- ml_enhanced_* NOT retired (investigation confirmed 36 active picks under short-named convention)

### 3. hc_filter.js Gate 7c — COMMODITY confidence floor at 0.55 (commit e26a0fcad5)
- cot_positioning emits confidence 0.55–0.67; a 0.60 floor would cut 17.2% of picks (WR=80%/PF=4.94)
- Floor set at 0.55 — protects all COT picks, blocks truly sub-COT signals

### 4. M-061: money_ready_verdict() (commit 3498093cc2)
- File: alpha_engine/money_ready_verdict.py
- Wires DSR + PBO/CSCV + SPA into one callable per asset class
- Live results (2026-05-17):
  - COMMODITY: MONEY_READY (n=354, WR=60.2%, PF=2.28, DSR=PASS, PBO=FAIL, SPA=PASS)
  - CRYPTO: WATCH (n=631, WR=66.6%, PF=0.76 — WR good but PF below T2)
  - FOREX: NOT_READY (n=932, WR=25.6%, PF=0.35)
  - FUTURES: NOT_READY (n=203, WR=3.0%, PF=0.06)
  - EQUITY: INSUFFICIENT_DATA (n=44 < 50)
  - BOND: INSUFFICIENT_DATA (n=1)
- 6 unit tests pass

### 5. M-062 confirmed already done
- COT_PUBLICATION_LAG_DAYS=3 + _is_cot_row_public() at alpha_engine/cot_positioning.py:45/283
- PR #1140 already merged dedup fix

### 6. Tests: 4848 passed, 37 skipped, 1 xfailed

## Open questions for swarm

**Q1:** money_ready_verdict() shows COMMODITY MONEY_READY with PBO=FAIL (overfit probability >0.55). The PBO gate requires ≥2 strategies with n≥20, and COMMODITY only has 2 (cot_positioning n=134, cftc_cot_commercial_signal n=131). With only 2 strategies, PBO/CSCV has very little statistical power. Should we:
(A) Lower MIN_N_STRATEGY for PBO to 10 (include more strategies even if small)?
(B) Treat PBO as N/A when n_strategies<5 (not enough for meaningful overfit detection)?
(C) Trust PBO=FAIL as a genuine warning (keep current logic, COMMODITY is "MONEY_READY despite PBO flag")?

**Q2:** CRYPTO shows WR=66.6% but PF=0.76 (below T2 PF=1.5). The WR/PF divergence suggests high variance — many big losers despite frequent wins. The n=631 is solid. Should we:
(A) Split CRYPTO by strategy subclass (quan_engine vs ml_enhanced vs cftc_cot) and run money_ready_verdict() per subclass?
(B) Add a "high WR + low PF" flag in money_ready_verdict() to distinguish this from genuine NOT_READY?
(C) Wait until quan_engine ghost-row purge (2026-05-24) reduces the drag and rerun?

**Q3:** 135/159 strategies have n<20 resolved picks and cannot be SPA-tested. This is a governance gap — we don't know if these strategies are accumulating edge or accumulating losses. Should we add a `pending_spa` flag to strategies with 5≤n<20 to surface them as "untested but accumulating"? What is the minimum viable implementation — just a Python script that scans closed_picks.json and prints a table?

**Q4:** The EQUITY verdict shows INSUFFICIENT_DATA (n=44) — but CLAUDE.md says EQUITY has n=421 picks and WR=52.7%. The discrepancy (44 vs 421) suggests money_ready_verdict() is reading a different data source than dashboard_data.json. Is closed_picks.json incomplete for EQUITY? If so, should money_ready_verdict() fall back to dashboard_data.json asset_class_health when closed_picks.json has <MIN_N picks?
