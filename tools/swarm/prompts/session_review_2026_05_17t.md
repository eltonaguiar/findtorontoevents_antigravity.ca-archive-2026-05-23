# Session Review — 2026-05-17 (Session T/U)

Senior quant review of session T/U deliverables.

## Deliverables this session

### 1. money_ready_verdict() P0 fixes (commits d134d0bf0f, f5a44bb822)
- **PBO N/A for <5 strategies**: With only 2 COMMODITY strategies (cot_positioning, cftc_cot_commercial_signal), PBO/CSCV has near-zero statistical power. Now returns N/A instead of false FAIL.
- **Dashboard fallback**: When closed_picks.json has <50 picks for a class, pulls n/wr/pf from dashboard_data.json::asset_class_health.
  - EQUITY: now correctly shows n=240, WR=53.3%, PF=1.97 (was n=44 due to reading wrong data source)
  - ETF: n=74, WR=67.6%, PF=2.41 from dashboard

### 2. Complete asset class report (all 7 classes)
Data from dashboard_data.json::performance.asset_class_health + readiness.by_class + walkforward.by_class:

| Class | n | WR% | PF | OOS WR% | OOS Sharpe | Gate | Sizing |
|---|---|---|---|---|---|---|---|
| EQUITY | 240 | 53.3 | 1.97 | 66.1% | 8.7 | ACTIVE | **YES** |
| COMMODITY | 228 | 85.5 | 7.30 | — | — | MONITORING | no |
| ETF | 74 | 67.6 | 2.41 | 75.0% | 9.2 | Monitoring | no |
| CRYPTO | 7322 | 46.3 | 1.29 | 45.3% | 1.7 | Monitoring | no |
| BOND | 12 | 50.0 | 0.54 | 56.2% | 16.2 | Monitoring | no |
| FOREX | 98 | 35.7 | 2.07 | — | — | DISABLED | no |
| FUTURES | 2 | 100% | ? | — | — | Monitoring | no |

No separate class for penny stocks / meme coins — they fall under EQUITY and CRYPTO.

### 3. CRYPTO deep dive — data quality investigation
Finding: Losses >-100% on APEUSDT SHORT and TRXUSDT LONG are mathematically valid, NOT data bugs.
- APEUSDT SHORT at $0.10, price rallied to $0.21 = -110% short squeeze (correct formula: (entry-exit)/entry)
- TRXUSDT LONG at $0.32, price crashed to $0.067 = -79% (correct formula: (exit-entry)/entry)
- Root cause of CRYPTO low PF: **stop-losses not being enforced**. APEUSDT SL was $0.121 but exit at $0.21 — 73% past SL. The system isn't honoring stops.
- Elite CRYPTO strategies without these two: DYDXUSDT WR=96.8%/PF=60.5, RENDERUSDT WR=85.3%/PF=7.1, STRKUSDT WR=89.7%/PF=3.8.

### 4. pending_spa_scan.py (tools/pending_spa_scan.py) — NEW
Scans strategies with 5≤n<20 resolved picks. Results:
- 14 PENDING_SPA strategies (5≤n<20)
- 121 INSUFFICIENT (<5 picks)
- 4 alerts (early warning — poor edge accumulating):
  - `combined_confidence`: n=19, WR=31.6% — 1 pick from SPA threshold, almost certainly dead edge
  - `cta_commodity_momentum_term`: n=11, WR=0% — zero wins, needs immediate review
  - `ml_enhanced_BTCUSDT_15m_D_ensemble_stack`: n=12, WR=16.7%
  - `ml_enhanced_ADAUSDT_15m_D_ensemble_stack`: n=12, WR=16.7%

### 5. Tests: 6 pass (money_ready_verdict), 4848 pass (full suite)

## Key insight from CRYPTO investigation
COMMODITY MONEY_READY = specifically Cotton Futures SHORT via COT signal (CT=F, n=230, WR=85.7%, PF=7.80).
Other commodities (Wheat, Coffee, Soybeans) are losing.

## Swarm Questions

**Q1:** `combined_confidence` has n=19, WR=31.6% — just 1 pick from SPA threshold. If it adds one more pick, it will enter SPA testing with clearly poor edge. Should we:
(A) Pre-emptively block it now (n=19 with WR=31.6% over enough trades to be meaningful)?
(B) Let it reach n=20 and fail SPA naturally, then block based on SPA verdict?
(C) Add a `pending_kill` flag for strategies with n≥10 AND WR<35% — pre-block before SPA?

**Q2:** APEUSDT and TRXUSDT stops are not being enforced (exit 73% past stop-loss). This is a P0 risk issue. The strategies are CRYPTO ml_enhanced SHORT/LONG on volatile coins with stop-losses that gap through. Should we:
(A) Add a hard per-pick max-loss cap in the outcome_resolver (e.g., SL price × 1.2 = emergency exit)?
(B) Add `ml_enhanced_APEUSDT*` and `ml_enhanced_TRXUSDT*` to BLOCKED_SOURCE_SYSTEMS?
(C) Probe the live pick system to understand why stops aren't triggering?

**Q3:** EQUITY has gate=ACTIVE and sizing=True (the only class currently approved for real capital). WR=53.3%, PF=1.97 — approaching T2 but not quite there. OOS WR=66.1% (better than IS). The money_ready_verdict says WATCH (DSR=FAIL, SPA=FAIL for closed_picks sample, but dashboard shows much better). Is EQUITY truly ACTIVE-gate-ready, or does the dashboard's ACTIVE status need re-validation against the SPA/DSR tests?

**Q4:** FUTURES shows n=2, WR=100% — essentially no data. Are there FUTURES strategies accumulating picks that should be monitored? The only Futures reference is `futures_momentum` (in SPA results: confirmed loser) and `futures_bb_mean_reversion` (n=1, WON). Should we add FUTURES to the pending_spa watchlist even though n<5?
