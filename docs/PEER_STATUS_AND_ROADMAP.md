# Peer Status & Roadmap — Session Mar 24, 2026

## COMPLETED WORK (This Session)

### 1. GitHub Actions Triage & Fixes
- **14 stale failures identified** — all caused by `fatal: could not read Username` (expired GIT_PAT_CLASSIC token)
- **All 14 rerun** — most succeeded; root cause: `GIT_PAT_CLASSIC` secret expired, workflows fall through to `github.token`
- **Mutation Lab PR #10** from Copilot reviewed — removes expired `GIT_PAT_CLASSIC` from promote job checkout
- **notify-failure.sh** missing in Claude Gainer ML workflow — secondary issue (checkout fails before script runs)
- **Current state:** 1 stale failure (Refresh Creator Updates), 17 jobs running successfully

### 2. New Strategy Modules Deployed
| Module | Strategies | Status |
|--------|-----------|--------|
| `alligator_strategies.py` | 4 (scalp/swing/daily/standard) | Compiled, wired into scanner |
| `quant_research_strategies.py` | 8 (Fisher, GK breakout, TTM squeeze, Hurst, KAMA, Vortex, Amihud, Vol term) | Compiled, wired |
| `options_signals.py` | 3 (25-delta risk reversal, max pain, put/call ratio) | Compiled, wired |
| `token_unlock_signals.py` | 2 (unlock pressure SHORT, bounce LONG) | Compiled, wired |
| `onchain_macro_strategies.py` | 6 (MVRV Z-Score, SOPR, NVT, SSR, DXY, Yield Curve) | Compiled, wired |
| `polymarket_signals.py` | 1 (prediction market signals) | Fixed — was returning 2020 markets, now filters current only |

**Total new strategies: ~24, bringing system total to ~135+**

### 3. Non-Crypto Fixes
- **Price enricher wired into workflow** — `universal_price_enricher.py` now runs post-scanner
- **Smart picks engine updated** — non-crypto no longer hardcoded skip; forex→SCALP, equity→SWING, macro→POSITION
- **TP/SL sanity caps deployed globally:**
  - Forex: TP max 1%, SL max 0.5%
  - Equity: TP max 5%, SL max 3%
  - Commodity/Futures: TP max 5%, SL max 3%
  - Crypto: TP max 15%, SL max 8%
- **yahoo_analyst_consensus** — flagged for using 12-month analyst targets as swing TPs (32-172%), needs cap to 5%
- **futures_ema_stack_momentum** — flagged for 66% TP on crude oil, needs commodity cap enforcement

### 4. Infrastructure
- **Kill switch** wired into scanner.py — `check_kill_conditions()` runs before pick generation
- **Equity curve tracking** — equity_tracker.py exists with hourly snapshots
- **Dual Smart Picks scoring formula:**
  - Crypto: regime 40%, quality 20%, freshness 15%, upside 15%, winning 10%
  - Non-crypto: regime 20%, quality 30%, freshness 15%, upside 15%, winning 10%

### 5. Research Completed
- **16 new crypto strategies researched** — MVRV, SOPR, NVT, SSR, Exchange Reserves, GEX, Risk Reversal, Max Pain, DXY, VIX-BVIV, Yield Curve, VPIN, MEV, Token Unlocks, DAO Governance, Dev Activity
- **Institutional validation checklist** — hedge fund due diligence framework with 7 categories, 30+ metrics
- **Whale wallet research** — NMTD_25M (95.9% WR), PensionFund_24M (100% WR), BTC-Victory (91.6% WR)
- **Polymarket research** — $68.6M BTC volume, 61% probability BTC dips to $65K

### 6. Documentation
- `docs/AI_FEEDBACK_RAW.md` — point-by-point status update
- `docs/SMARTPICKS.MD` — v2.0 with dual formula, non-crypto tiers
- `copy_trader_intel/data/top_btc_whale_report.json` — verified whale wallets

---

## ACTIVE PEERS (as of session)

| Peer | Task | Key Files |
|------|------|-----------|
| `owxe9ty8` | Clone A/B testing framework — 12 variation portfolios | `alpha_engine/clone_ab_tester.py` |
| `9rt4epgl` | Smart Picks scoring formula in template.html | `audit_dashboard/template.html` |
| `nsga3itw` | (no summary set) | Unknown |
| `fbrhpad4` | WR performance analysis by strategy category | Analysis only |

---

## NON-CRYPTO PERFORMANCE SNAPSHOT

### Problem: 100% of active non-crypto picks had null PnL / null live prices
### Root cause: `universal_price_enricher.py` not wired into workflow
### Fix: Now wired — will take 1-2 cycles to populate

| Asset Class | Active | Closed | WR | Avg PnL | Issues |
|-------------|--------|--------|-----|---------|--------|
| **Forex** | 18 | 8 | 37.5% | +0.0003% | Prices were stale, now feeding |
| **Equities** | 41 | 13 | 0% | -0.008% | yahoo_analyst_consensus TPs unreachable (32-172%) |
| **Futures/Commodities** | 31 | 11 | 9.1% | -0.003% | futures_ema_stack using crypto-scale TPs (66%) |

---

## ROADMAP — Next Enhancements (Priority Order)

### TIER 1 — Critical (Do Now)
- [x] Wire price enricher into workflow
- [x] Fix Smart Picks non-crypto exclusion
- [x] Global TP/SL sanity caps
- [x] Kill switch integration
- [ ] **Cap yahoo_analyst_consensus TP to 5%** — currently generating 32-172% TPs for equities
- [ ] **Cap futures_ema_stack_momentum TP to 5%** — currently generating 66% TPs for commodities
- [ ] **Merge Copilot PR #10** — fixes Mutation Lab expired token
- [ ] **Fix Refresh Creator Updates workflow** — only remaining stale failure

### TIER 2 — High Value (This Week)
- [ ] **Options chain integration** — Deribit DVOL, 25-delta skew, GEX as regime overlay
- [ ] **Stablecoin mint alerts** — USDT/USDC large mints ($500M+) as leading buy signal
- [ ] **Exchange reserve tracking** — CryptoQuant/Glassnode outflow = bullish signal
- [ ] **Token unlock calendar** — Tokenomist.ai API for cliff unlock front-running
- [ ] **Clone A/B test results** — evaluate 12 variation portfolios (peer owxe9ty8 working on this)
- [ ] **Slippage/commission modeling** — 0.1% round-trip for crypto, 2 pips for forex, $0.01/share equity

### TIER 3 — Medium Value (Next 2 Weeks)
- [ ] **Developer activity divergence** — GitHub commit tracking for crypto projects
- [ ] **VIX-BVIV spread** — cross-asset volatility regime detection
- [ ] **VPIN flow toxicity** — tick-level informed trading detection
- [ ] **MEV activity spike detector** — Flashbots relay data for DeFi sentiment
- [ ] **DAO governance sentiment** — Snapshot.org proposal monitoring
- [ ] **Kalshi 15-min prediction markets** — intraday sentiment from prediction markets
- [ ] **Equity curve time-series** — hourly portfolio value tracking for proper Sharpe/drawdown calculation
- [ ] **Deflated Sharpe Ratio** — multiple testing correction (Harvey et al. 2016)

### TIER 4 — Future (Month+)
- [ ] **Prop firm challenge mode** — track against FTMO rules (10% profit, <10% DD, <5% daily loss)
- [ ] **Strategy correlation matrix** — ensure diversification is real, not correlated
- [ ] **Walk-forward optimization** — automated OOS validation
- [ ] **Dynamic Kelly criterion** — position sizing based on rolling edge estimate
- [ ] **Multi-agent consensus** — require 2+ independent strategies to agree before Smart Pick promotion

---

## INSTITUTIONAL READINESS SCORECARD

| Category | Score | Status |
|----------|-------|--------|
| Risk-Adjusted Returns | 2/4 measured | YELLOW |
| Drawdown/Risk | 1/5 measured | RED |
| Trade-Level Quality | 4/6 acceptable | GREEN-YELLOW |
| Statistical Validity | Track record too short (6 days) | RED |
| Portfolio Diversity | 3/4 acceptable | GREEN |
| Prop Firm Readiness | Equity tracking missing | RED |
| Operational Readiness | Slippage/fees not modeled | RED |

**Earliest responsible real money: July 2026** (after 3 months paper + infrastructure fixes)

---

## KEY FILES CHANGED THIS SESSION

```
alpha_engine/alligator_strategies.py          (NEW — 4 strategies)
alpha_engine/quant_research_strategies.py     (NEW — 8 strategies)
alpha_engine/options_signals.py               (NEW — 3 strategies)
alpha_engine/token_unlock_signals.py          (NEW — 2 strategies)
alpha_engine/onchain_macro_strategies.py      (NEW — 6 strategies)
alpha_engine/polymarket_signals.py            (FIXED — current markets only)
alpha_engine/scanner.py                       (MODIFIED — all new strategies wired in)
alpha_engine/smart_picks_engine.py            (MODIFIED — non-crypto included)
alpha_engine/config.py                        (MODIFIED — TP/SL caps, new symbols)
alpha_engine/forex_strategies.py              (MODIFIED — deadlock gate removed)
.github/workflows/alpha-engine-live.yml       (MODIFIED — price enricher step)
docs/AI_FEEDBACK_RAW.md                       (UPDATED)
docs/SMARTPICKS.MD                            (UPDATED — v2.0)
docs/PEER_STATUS_AND_ROADMAP.md               (NEW — this file)
copy_trader_intel/data/top_btc_whale_report.json (NEW)
```

---

*Generated: 2026-03-24 ~03:15 UTC by orchestrator peer*
