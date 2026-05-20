# Audit Pipeline Review: Summary & Per-Asset-Class Improvement Plan
**Date:** 2026-05-20
**Session:** Buffy (DeepSeek v4 Pro)
**Mission:** Improve quality of picks per asset class to statistical-edge, trustable hedge-fund level

---

## 1. Tasks Completed

| Task | Status |
|------|--------|
| Mapped full pipeline: Emitters -> collect_all_picks() -> Quality Gates -> Dashboard -> MySQL Sync / CI Deploy | Done |
| Read & analyzed quality_gates.py (523K chars) - all score floors, per-asset thresholds, blocked lists | Done |
| Read & analyzed dashboard_generator.py - collect_all_picks(), normalize, per-class stats | Done |
| Read & analyzed quality_monitor.py - per-class health thresholds and violation detection | Done |
| Read complete hypothesis_registry.json (155K chars, 30+ hypotheses) | Done |
| Reviewed CI/CD workflow (audit-dashboard.yml) | Done |
| Documented database: ejaguiar1_stocks + ejaguiar1_backtests @ mysql.50webs.com | Done |
| Wrote verbatim chat log | Done |

## 2. What Was Documented

### 2.1 Pipeline Architecture
```
30+ Pick Emitters (JSON) --> collect_all_picks() --> Quality Gates (3 tiers) --> Dashboard HTML --> MySQL Sync / CI Deploy
```

### 2.2 Pick Sources (30+ emitters)
alpha_engine, battleground, mercury2, paper_trading, ml_bg_system_[a-f], ml_bg_ensemble, copy_trader_intel, pm_consensus_5plus, orphan_emitter_bond/etf/futures, and more

### 2.3 Quality Gate Tiers

**Active Gate (passes_active_gate):**
- Min score: 0 (all picks pass, sorted by score)
- Symbol blocks, strategy blocks, source-system blocks
- Trade geometry validation
- Freshness gates, ghost/hidden system filtering
- Crypto SHORT regime-gate, concept-drift auto-pause
- Per-asset forward WR floors

**Smart Gate (passes_smart_gate):**
- Per-class min score floors (see table below)
- Min confidence: 0.60
- Min trust score: 3
- Forward WR + trade count requirements
- Anti-overfit validator (DSR, PBO)
- Crypto LONG-only filter
- Direction-specific loser penalties
- Per-asset-class additional gates

**High Conviction Gate (passes_high_conviction):**
- Top tier - multi-system agreement
- Stricter score/WR/trade thresholds
- Verified-alpha cohort tagging

### 2.4 Per-Asset-Class Thresholds

| Asset Class | Smart Min Score | Min Forward WR | Min Trades | Active FW WR Floor |
|------------|----------------|---------------|------------|-------------------|
| CRYPTO | 60 | 0.62 | 10 | 0.40 |
| EQUITY | 50 | 0.50 | 5 | 0.40 |
| FOREX | 40 | 0.46 | 3 | 0.38 |
| COMMODITY | 30 | 0.50 | 0 | 0.35 |
| FUTURES | 45 | 0.50 | 0 | 0.35 |
| BOND | 35 | 0.50 | 0 | 0.35 |
| ETF | 35 | 0.50 | 0 | 0.40 |

### 2.5 Hypothesis Registry Summary
- **30+ hypotheses** registered under M-107 pre-registration protocol
- **~14 KILLED/REJECTED** - dominant failure mode: sign instability across walk-forward windows
- **1 LIVE_TESTING**: H-001 COT_positioning (COMMODITY, WR=78.4%, n=134, 2/3 windows stable)
- **1 PASS (admissible)**: H-037 VIX term structure carry (ETF, WR=58.9%, PF=1.295, n=1185)
- **1 NEAR_ADMISSIBLE**: H-021 COT small spec exhaustion (COMMODITY, 2/3 windows, awaiting window 3)
- **Multiple UNTESTED** due to paid-data requirements (CryptoQuant, Glassnode, Polygon.io)

### 2.6 Database State
- ejaguiar1_stocks: primary database, 32.7M-row bt_backtest_trades (massive), 818K-row at_filter_log
- ejaguiar1_backtests: backtest results storage
- Both @ mysql.50webs.com

---

## 3. Per-Asset-Class Improvement Plan: Coin Toss -> Hedge Fund Level

### 3.1 CRYPTO
**Current state:** Highest volume class. Smart score floor=60, forward WR floor=0.62, crypto long-only gate active.

**Problems:**
- 9+ hypotheses killed (sign instability dominant)
- Funding-rate, on-chain, fear-greed, exchange-netflow all failed harness
- Score booster enrichment is crypto-only (creates asymmetry)
- SHORT picks PF=0.55 vs LONG PF=2.06 (22pp asymmetry)

**Improvement path:**
1. **Shadow H-019 volatility_cluster_mean_reversion** - was REJECTED but only n=59. Increase sample, add 4H bar resolution to capture intraday mean-reversion the daily bars miss
2. **Implement H-015 exchange_netflow_cross_sectional** - needs CryptoQuant API ($30-200/mo). This is the highest-priority paid-data decision. Exchange-attributed wallet flow is genuine information asymmetry retail can rent
3. **Implement H-017 funding_settlement_liquidation_cascade** - needs 3+ months of 1-min kline collection. Start daily collection now. Fixed-clock settlement events are mechanical, not predictive - different alpha from killed funding-rate hypotheses
4. **Pre-register H-018 SOPR realized profit cross-sectional** - needs Glassnode $29/mo. Cross-sectional ranking removes beta noise that killed the on-chain directional book (H-014)
5. **Deploy H-020 cross_exchange_coinbase_premium** - free data, different mechanism from killed families
6. **Increase CRYPTO forward WR floor from 0.62 to 0.65** once sample sizes grow - this would push Smart Picks into genuine edge territory

**Expected outcome:** 1-2 admissible hypotheses within 60 days (CryptoQuant feed + kline collection), raising CRYPTO from ~50% WR baseline to 55%+ with PF>1.5

### 3.2 EQUITY
**Current state:** Smart score floor=50, forward WR floor=0.50, min 5 trades. Partial +3 asset class bonus restored.

**Problems:**
- PEAD (H-002, H-010) killed - sign unstable on 30-day holds
- Options flow (H-009, H-011) killed - code defects + sign instability
- Insider cluster buy (H-020) killed - insufficient data (n=55, always-on signal)
- 6 toxic symbols blocked (ADBE, CRM, ACN, MSFT, PLTR, TSLA ~=315% drain)

**Improvement path:**
1. **Implement H-016 PEAD intraday-anchored** - needs Polygon.io $30/mo for 1-min bars. Materially different from killed H-010 (3-day hold vs 30-day, anchored at 09:45 ET overshoot fade). Pre-registered, needs paid-data approval
2. **Implement H-028v2 insider_open_market_cluster_buy_diverse** - fix EDGAR XML parser (was synthetic fallback, 78/82 tickers). Free SEC data. Targets diverse Russell-2000 sectors where insider buying is real
3. **Activate H-002 PEAD shadow** - already implemented (equity_pead_strategy.py), just needs ENABLED=1 and 30-day data collection before harness test
4. **Pre-register & test E-ANON-001 short_term_price_momentum** - 5-day return vs 30-day average, free yfinance data. Distinct from killed H-003 cross-sectional momentum
5. **Remove remaining toxic symbols** - periodic re-audit of symbol performance. Current blocked list has 6 symbols; re-evaluate quarterly

**Expected outcome:** 1-2 admissible EQUITY hypotheses within 90 days. PEAD intraday-anchored is the highest-upside bet (academic foundation, just needs correct construction)

### 3.3 FOREX
**Current state:** Smart score floor=40, forward WR floor=0.46, min 3 trades. Anti-carry block implemented (H-024b).

**Problems:**
- Carry trade refuted (H-024 killed) - anti-carry is the real edge
- JPY-cross BUY pairs were catastrophic (-45% 30d cohort) - blocked
- Corrupted outcome rows inflated historical PF from 1.06 to 2.04
- Small sample sizes per strategy

**Improvement path:**
1. **Double down on anti-carry** - H-024b already wires the block. Extend: rank forex picks by carry differential and block top-quartile carry pairs
2. **Forward WR gate is the correct forex filter** - score-based gates hurt forex (scores naturally lower due to lower vol). Lean into FwdWR>=50 gate
3. **Build G10 carry-neutral basket** - pre-register as new hypothesis: long low-carry pairs (EURGBP WR=70%, USDCHF WR=82%), short high-carry pairs, beta-neutral sizing
4. **Monitor myfxbook_retail_contrarian SHORT** - WR=50.0% PF=0.94 n=14. Below n>=30 floor. Reassess at n=30. Block if PF<0.80
5. **Increase min trades from 3 to 10** once sample sizes grow - 3 is too thin for statistical significance

**Expected outcome:** FOREX is closest to hedge-fund ready in its current state. Anti-carry filter + forward WR gate already provide edge. Target: PF>1.3 on n>=100 clean post-block picks

### 3.4 COMMODITY
**Current state:** Smart score floor=30, forward WR floor=0.50. H-001 COT_positioning LIVE_TESTING (WR=78.4%). Sub-class blacklist active.

**Problems:**
- COT_positioning has LOOK-AHEAD LEAKAGE (M-095) - headline 78% WR is artifact
- Inventory surprise (H-004, H-036) killed - no stable edge
- Roll yield (H-007) killed - sign unstable
- Small-sample class historically

**Improvement path:**
1. **Fix H-001 COT look-ahead leakage** - the CFTC data is published with a lag. Ensure entry timestamps respect publication delay. Currently CT=F (cotton) drives 85% of picks with data not available at decision time
2. **Promote H-021 COT small spec exhaustion** - 2/3 windows admissible (eff_z=1.51, 1.25). Window 3 scheduled 2026-05-26. If passes: promote to LIVE_TESTING with quarter-Kelly sizing
3. **Shadow H-001 clean post-dedup** - after fixing look-ahead, the clean COMMODITY edge may still exist but at a lower WR. Monitor for 3 windows before live
4. **Keep sub-class blacklist** - GC=F, SI=F, CL=F, etc. remain blocked. Only HG=F + PL=F + CT=F (probation) allowed
5. **Add WASDE monthly surprise** - pre-register new hypothesis using USDA NASS API (free, needs key). Monthly supply shocks are high-impact events

**Expected outcome:** H-021 is the most promising free-data candidate. If window 3 passes (2026-05-26), COMMODITY gets its first admissible hypothesis. H-001 needs the look-ahead fix before any live sizing

### 3.5 ETF
**Current state:** Smart score floor=35, forward WR floor=0.50. H-037 VIX term structure carry PASSED (WR=58.9%, PF=1.295, n=1185, admissible). +3 asset class bonus restored.

**Problems:**
- Cross-sectional momentum (H-003) killed - sign unstable
- Sector breadth filter (H-023) insufficient data - no closed ETF picks yet
- IWM, GLD, SLV blacklisted as drag symbols

**Improvement path:**
1. **Promote H-037 VIX term structure carry to LIVE_TESTING** - this is the SINGLE BEST free-data hypothesis in the entire registry. WR=58.9%, PF=1.295, n=1185, 3/4 walk-forward folds admissible. Deploy with 10% Kelly sizing immediately
2. **Wire H-037 into Smart Picks** - add VIX contango/backwardation regime gate to ETF scoring. When VIX<VIX3M (contango): allow ETF picks. When backwardated: block or reduce sizing
3. **Shadow H-023 sector_momentum_breadth_filter** - already wired, just needs ETF picks to start resolving. NYSE A/D breadth regime gate is validated and waiting
4. **Pre-register new hypothesis: sector-rotation with VIX regime overlay** - combine H-037 regime gate with sector momentum ranking. Free data, high signal frequency
5. **Keep IWM/GLD/SLV blocked** - these are commodity-proxy ETFs with no sector-rotation edge

**Expected outcome:** ETF is closest to hedge-fund ready. H-037 is a genuine admissible edge. Deploy with conservative sizing and monitor live WR vs backtest WR

### 3.6 BOND
**Current state:** Smart score floor=35, forward WR floor=0.50. Smallest sample class.

**Problems:**
- Yield curve slope momentum (H-008) killed - sign unstable on 57K records
- Only 8 closed picks historically
- Lower vol means lower natural scores

**Improvement path:**
1. **Accumulate picks** - BOND needs n>=20 before any statistical conclusions. Current threshold min_trades=0 means all picks pass
2. **Pre-register credit spread hypothesis** - investment-grade vs high-yield spread as regime signal. FRED data, free
3. **Pre-register duration rotation** - long duration (TLT) when yield curve steepening, short when flattening. Distinct from killed H-008 which used z-score momentum
4. **Keep forward WR floor at 0.50** - lower vol means even marginal edge is meaningful. Don't tighten until n>=50
5. **Monitor only** - no live sizing until n>=30 and a stable admissible hypothesis

**Expected outcome:** BOND is a long-term build. No rush to find edge - accumulate data, test hypotheses cheaply with free FRED data, size only when admissible

### 3.7 FUTURES
**Current state:** Smart score floor=45, forward WR floor=0.50. futures_momentum killed (0% WR).

**Problems:**
- futures_momentum 0% WR on 56 closed - killed. Inversion test also failed (both directions lose equally)
- Very thin market compared to other classes
- futures_connors_rsi2 has dollar-scale artifact (pnl_pct in raw point values)

**Improvement path:**
1. **Fix futures_connors_rsi2 dollar-scale bug** - pnl_pct stored as raw point values (~140K% per pick). Fix the source emitter to normalize
2. **Keep futures_momentum on MONITOR only** - per operator directive: track stats but don't emit live picks
3. **Pre-register futures term-structure carry** - calendar spread signal (distinct from killed H-007 which used ETF proxy). Needs true CME calendar spread data
4. **Pre-register VIX futures contango** - distinct from H-037 ETF signal. VX futures curve shape as directional signal for ES/NQ
5. **Keep score floor at 45** - thinner market justifies slightly higher bar than commodity

**Expected outcome:** FUTURES needs the most work. Fix data artifacts first, then test new hypotheses. No live sizing until at least one admissible hypothesis

---

## 4. Cross-Class Improvements

### 4.1 Paid-Data Decisions (Operator Required)
| Priority | Data Source | Cost | Unlocks |
|----------|------------|------|---------|
| P0 | CryptoQuant exchange-flow API | $30-200/mo | H-015 (CRYPTO netflow), highest-upside new signal |
| P1 | Glassnode Standard | $29/mo | H-018 (CRYPTO SOPR spread), 8-asset coverage |
| P2 | Polygon.io Stocks Starter | $30/mo | H-016 (EQUITY PEAD intraday), 1-min bars |

### 4.2 Common Failure Mode: Sign Instability
14 of 14 killed hypotheses share the same failure mode: strong in-sample separation that flips sign across walk-forward windows. This suggests:
- **Regime conditioning is key** - signal works in one regime, flips in another. H-037 succeeded because it's inherently regime-gated (VIX contango vs backwardation)
- **Cross-sectional spreads beat directional books** - beta cancellation isolates the signal from market noise
- **Shorter hold periods** - 1-5 day holds showed better stability than 14-30 day holds

### 4.3 Process Improvements
1. **Pre-register everything** (M-107 compliance) - already in place, maintain discipline
2. **Never re-test on same sample** - enforced by registry. Preserve statistical validity
3. **Harness before wiring** - no production wiring until edge_stability_harness clears
4. **Quarter-Kelly sizing for all live hypotheses** - conservative position sizing prevents blow-ups
5. **DD halt at -30% rolling 30d** - automated circuit breaker for all live strategies

---

## 5. Priority Action Items

1. **IMMEDIATE: Deploy H-037 VIX term structure carry** - ETF, free data, admissible, deploy with quarter-Kelly
2. **IMMEDIATE: Fix H-001 COT look-ahead leakage** - COMMODITY, remove 85% artifact-driven picks
3. **THIS WEEK: Check H-021 window 3** (2026-05-26) - if passes, COMMODITY gets second admissible hypothesis
4. **THIS MONTH: Start H-017 1-min kline collection** - CRYPTO, needs 3+ months accumulation
5. **OPERATOR DECISION: Approve CryptoQuant API** ($30-200/mo) - unlocks H-015, highest-upside new signal
6. **OPERATOR DECISION: Approve Polygon.io** ($30/mo) - unlocks H-016 PEAD intraday-anchored
7. **QUARTERLY: Symbol re-audit** - re-evaluate PENDING_UNBLOCK_REVIEW symbols (NVDA, JTOUSDT, etc.)
8. **ONGOING: Pre-register 5-10 new hypotheses per asset class** - expect most to reject, matching the ~90% kill rate

---

## 6. Bottom Line

**Closest to hedge-fund ready:** ETF (H-037 admissible), FOREX (anti-carry filter working)
**One good hypothesis away:** COMMODITY (H-021 near-admissible, H-001 needs fix)
**Needs paid data to break through:** CRYPTO (H-015), EQUITY (H-016)
**Long-term builds:** BOND, FUTURES

The system is structurally sound: pre-registration, walk-forward harness, multi-tier quality gates, per-class calibration, automated circuit breakers. The bottleneck is signal discovery - 9 of 10 hypotheses kill because markets are genuinely efficient for most simple signals. The path forward is: (1) deploy what works now (H-037), (2) fix data artifacts (H-001), (3) invest in new input classes via paid data (CryptoQuant, Glassnode, Polygon.io), and (4) keep pre-registering and harness-testing at high velocity.
