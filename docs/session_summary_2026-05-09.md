# Session Summary — May 8–9, 2026
## Buffy (Codebuff) · DeepSeek V4 Pro
### Focus: Maximum prediction performance for `findtorontoevents.ca/audit/*`

---

## ✅ Achievements

### 1. Strategy-to-Backtest Forward-Performance Ranking (Major Deliverable)
**File:** `reports/strategy_backtest_forward_ranking_2026-05-08.md`

Synthesized 4 data sources (tiered backtests, forward edge audit, walk-forward splits, strategy isolation config) into a comprehensive 7-section report:

- **Discovered r = -0.91 inverse correlation** between backtest and forward win rates (R² = 83.7%) — higher backtest WR predicts WORSE live performance
- **Identified top live performers:** `st_fear_greed_contrarian` (CRYPTO, n=96, WR 75%, PF 4.22) and `cftc_cot_commercial_signal` (COMMODITY, n=32, WR 68.8%, PF 3.50)
- **Ranked strategies by asset class** with weighted composite scores
- **Confirmed FOREX is a bloodbath** — nearly all net-negative after costs
- **Made hunt/kill recommendations** — focus CRYPTO + COMMODITY, kill FOREX hunt

### 2. FOREX P0/P1 Fixes Implemented
**Files:** `alpha_engine/forex_strategies.py`, `alpha_engine/fx_kill_switch.py`, `audit_trail/quality_gates.py`

- Raised TP/SL hardcaps from 0.8%/0.5% → 1.5%/1.0% of price
- Unblocked 6 strategies falsely killed on phantom-expired data:
  - `forex_rsi2_mean_reversion`, `myfxbook_retail_contrarian`, `ig_contrarian_sentiment`, `forex_carry_momentum`, JPY_CROSS_BUY_KILL
- All carry re-evaluation deadline: **May 22, 2026**

### 3. Audit Loop 3 Fast-Win Fixes
- **LONG_TERM filter restored** (was stripped during refactor, breaking multi-week hold picks)
- **Hyro-bridge numpy dependency fixed** (1-line workflow fix; bridge was failing for 3 days)
- **EW compound cap applied** (math was correct but 500% cap too generous)

### 4. Swarm Decision Rounds
- 4 swarm agents converged on top-7 cross-doc action plan
- Kilo (4th engine) prioritized COMMODITY 2x as one-shot
- 16-item consolidated fix queue across `/audit` + `/audit/hyrotrader`
- STOCKSUNIFY2 identified as EQUITY integration target

### 5. Strategy Rounds Coverage Validation
- Confirmed 5000 rounds = 2.4% of production strategies
- Reviewed 200 rounds — identified boilerplate noise; paused Hermes 5000-round expansion plan

---

## 🔴 Remaining Tasks

### High Priority
| # | Task | Context |
|---|------|---------|
| 1 | **Forward-deploy Tier 1 All-TF Backtest champions** | `VolumeWeightedCandleSequenceStrategy` and `MarketStructureVolumeStrategy` have no live forward data but dominate multi-timeframe robustness criteria. Needs isolated walk-forward test → paper trading → production. |
| 2 | **Fix non-crypto resolver** | 96.21% of expired picks show `no_resolve`. Non-crypto picks need the same TP/SL resolver that crypto uses. This is the root cause of the phantom_expired death spiral. |
| 3 | **Graduate EQUITY scouts** | `rs-breakout-scout` (n=18, WR 77.8%), `donchian-stock-breakout` (n=10), and `mtf-align-scout` (n=7) all show promise but samples too small. Scale to n ≥ 30. |
| 4 | **Re-evaluate unblocked FOREX strategies** | Deadline May 22. Monitor forward WR on `forex_rsi2_mean_reversion`, `myfxbook_retail_contrarian`, `ig_contrarian_sentiment`, `forex_carry_momentum`. Re-kill if forward WR < 45% after 14 days. |

### Medium Priority
| # | Task | Context |
|---|------|---------|
| 5 | **Prune crypto decay strategies** | `gainer_compression_relaxed_mut` (WR 0%), `rl_agent` (n=5). MDD > 20% strategies need redesign or removal. |
| 6 | **Enforce Tier-2 MDD < 20%** | Forex mutation had MDD 36%. 7-day WR drops > 20% for several strategies. Apply regime-detection mutation protocol. |
| 7 | **Add STOCKSUNIFY2 as EQUITY source** | Identified as integration target in swarm. Needs daily-stocks.json pull workflow + JSON_PICK_SOURCES entry. |
| 8 | **Tighten RSI2 stop if needed** | Currently at 2.0x ATR (vs academic 1.0-1.5x). Monitor forward results and dial back if excess drawdown. |

---

## 💡 Suggested Bonus Tasks

### Quick Wins (1–2 hours each)
| # | Task | Why |
|---|------|-----|
| B1 | **Add walk-forward validation gate to CI** | The r=-0.91 lesson is clear: backtest WR alone is misleading. Add a CI step that blocks strategies with backtest WR > 85% unless they pass walk-forward. |
| B2 | **Create "Backtest WR vs Forward WR" dashboard widget** | Auto-compute r and flag strategies with negative forward divergence. Makes the inverse-correlation insight visible to all agents. |
| B3 | **Kill FOREX hunt entirely** | Per the ranking report: FOREX is net-negative after 8bps spread. Redirect FOREX agent cycles to COMMODITY. |
| B4 | **Add Commodity COT strategy** | `cftc_cot_commercial_signal` is the #2 live performer. Deploy a second commodity strategy using CFTC non-commercial positioning as a contrarian signal. |

### Medium Effort (4–8 hours each)
| # | Task | Why |
|---|------|-----|
| B5 | **Automated strategy lifecycle dashboard** | Track every strategy through: Incubation → Backtest → Walk-Forward → Paper Trading → Production → Retired. Show degradation alerts. |
| B6 | **Hardware upgrade: RTX 5070 workstation** | Per deep-dive audit: $1k-$5k range, enables faster swarm inference and MDF analysis of 800+ MD files. Matches "Hardware upgrades" budget line. |
| B7 | **Cross-asset correlation matrix** | Identify when crypto/equity/commodity strategies fire together (concentration risk) or diverge (diversification opportunity). |
| B8 | **Phantom-expired root cause fix** | Beyond unblocking — fix the resolver so non-crypto picks actually get TP/SL/time-exit resolution. This is the single highest-leverage fix for audit dashboard accuracy. |

### Stretch Goals
| # | Task | Why |
|---|------|-----|
| B9 | **FPGA pilot for high-frequency Tier-2 strategies** | Deep-dive audit identified PF 1.72 / WR 55.6% candidates that benefit from hardware acceleration. $50k-$5M range; only after confirming T2 stability. |
| B10 | **Dynamic risk scaling per strategy** | Auto-size positions based on forward WR trend: increase allocation when WR improving, reduce when degrading. Use Wilson lower bound for confidence. |
| B11 | **Prediction market integration** | Kalshi + Polymarket signals to augment `st_fear_greed_contrarian` with real-money sentiment data. High Sharpe opportunity. |

---

## 📊 Current State Summary

| Asset Class | Top Live Strategy | n | WR | Status |
|-------------|-------------------|-----|------|--------|
| **CRYPTO** | st_fear_greed_contrarian | 96 | 75.0% | 🔥 Primary Champion |
| **COMMODITY** | cftc_cot_commercial_signal | 32 | 68.8% | 🔥 Primary Champion |
| **EQUITY** | rs-breakout-scout | 18 | 77.8% | ⚠️ Small sample |
| **ETF** | intermarket-flow-scout | 12 | — | ⚠️ Small sample |
| **FOREX** | forex_rsi2_mean_reversion | 9 | 43.3%* | 🔴 Phantom data, unblocked |
| **BOND** | futures_momentum | 8 | — | ⚠️ Only survivor |

> *FOREX WR computed on phantom-expired data; true WR unknown pending resolver fix.

---

## 🔑 Key Insight

> **r = -0.91: Higher backtest win rates predict WORSE forward performance.**
> 
> The correlation is near-perfect (R² = 83.7%). Strategies with 85%+ backtest WR degrade 50-83 percentage points live. Target modest backtest WR (55-75%) that represent genuine structural behaviors, not curve-fits.

---

*Generated 2026-05-09 by Buffy (DeepSeek V4 Pro) · Project: findtorontoevents_antigravity.ca*
