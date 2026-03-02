# System Allocation Analysis — $1,000 Forward Test
**Date:** March 2, 2026
**Analyst:** Claude Opus 4.6 (Signal Consensus Engine)
**Status:** Forward test LIVE — tracking automatically every 15 min

---

## Executive Summary

After auditing all 27+ trading systems, 10 Battleground survivors, 123 baby strategies, and 14 bundles, the data recommends:

| System | Allocation | Backtest Sharpe | Backtest WR | Trades | Status |
|--------|-----------|-----------------|-------------|--------|--------|
| **Keltner Mean Reversion** | $600 (60%) | **2.06** | 67.6% | 111 | TIER_1_PROVEN |
| **Connors RSI-2** | $400 (40%) | **1.15** | 68.3% | 895 | TIER_1_PROVEN |

**Important disclaimer:** This is analysis for testing purposes only, not financial advice. Crypto is volatile. Past backtest performance does not guarantee future results.

---

## Discord Command Audit

### On-Demand Commands (user must type)
| Command | What It Returns | Current Status |
|---------|----------------|----------------|
| `!fc-pro` | Top consensus picks (tier-classified) | **0 picks** — Mercury2 (42.9% WR) and Alpha Engine (33% WR) fail 50% filter |
| `!fc-bundle` | Top Baby Bundles by forward Sharpe | Working — 14 bundles listed |
| `!fc-baby` | Forward-testing baby strategies | Working — 171 strategies tracked |
| `!fc-fresh` | Active picks with live Binance prices | Working |
| `!edge` | Strategy edge report (Sharpe, Kelly) | Working |
| `!top` | **DOES NOT EXIST** | N/A |
| `!fc-hub` | **DOES NOT EXIST** | N/A |

### Auto-Sent to Discord (no command needed)
| What | Frequency | Source |
|------|-----------|--------|
| Consensus pick alerts | Every 5 min | cross-aggregator webhook |
| FreshPicks channel | Every 5 min | baby bundle active picks |
| TP/SL hit alerts | Real-time | when picks close |
| Reversal warnings | Real-time | when consensus flips |
| **Combo findings (NEW)** | Nightly 4:03 UTC | signal recorder combo engine |
| **Forward test tracker (NEW)** | Nightly 4:03 UTC | $1K allocation tracker |
| Quant Lab promos | Hourly | educational rotation |

---

## System Evaluation (Ranked by Risk-Adjusted Return)

### Tier 1: PROVEN (8/8 Anti-Overfit Checks Passed)
| Rank | System | WR | Sharpe | PF | Trades | p-value | OOS WR |
|------|--------|-----|--------|-----|--------|---------|--------|
| 1 | **Keltner Mean Rev** | 67.6% | **2.06** | **2.87** | 111 | 0.000136 | 65.7% |
| 2 | Connors R3 | 71.4% | 1.53 | 1.73 | 803 | 0.0 | — |
| 3 | **Connors RSI-2** | 68.3% | 1.15 | 1.52 | 895 | 0.0 | 65.8% |
| 4 | Bollinger Mean Rev | 60.7% | 0.72 | ~1.3 | 361 | 0.00003 | — |
| 5 | MACD Divergence | 67.8% | 0.57 | 1.42 | 515 | — | 71.3% |
| 6 | VWAP Mean Rev | 64.3% | 0.53 | 1.37 | 732 | — | 70.4% |

### Tier: FAILING (DO NOT INVEST)
| System | WR | Status | Why |
|--------|-----|--------|-----|
| Mercury2 | 42.9% | Circuit breaker at 35.8% DD | Below 50% WR threshold |
| Alpha Engine | 33.1% | Below quality filter | 91 losses vs 45 wins |

---

## Where Are the Picks? (Honest Assessment)

### What's Real (Verified)
- Both strategies have **production-quality code** in `baby_strategies/`
- Both are **registered** in the forward signal scanner (`TIER1_STRATEGIES` dict)
- The scanner runs **every 30 minutes** via GitHub Actions (`forward-signal-scanner.yml`)
- Both passed **all 8 anti-overfit checks** (Feb 28, 2026 backtest validation)
- Backtested across **24 symbols** with 5 years of daily data

### What's Not There Yet
- **Forward signals: 0** — Both strategies show `total_signals: 0` in `forward_signals.json`
- This is **expected behavior**: RSI(2) < 5 is a rare condition (fires ~2-3 times/month per symbol), and Keltner lower band touch in uptrend is similarly selective
- These are **quality over quantity** strategies — they don't fire daily

### Where to Find the Picks When They Fire
| Location | URL / Path |
|----------|-----------|
| Forward Signals JSON | `incubator/backtest_results/forward_signals.json` — auto-updated every 30 min |
| Forward Test DB | `incubator/forward_test.db` — SQLite with all paper trades |
| Signal Recorder DB | `signal_recorder/data/signal_log.db` — unified signal log |
| Forward Test Results | `signal_recorder/data/forward_test_results.json` — $1K tracker output |
| Discord FreshPicks | Auto-posted when signals fire |
| Investment Hub | [Hub Dashboard](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/hub/) |
| Battleground | [Battleground Dashboard](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/) |

---

## Forward-Test Framework

### Parameters
- **Duration:** 12 weeks (Mar 2 — May 25, 2026)
- **Budget:** $1,000 paper ($600 Keltner, $400 RSI-2)
- **TP:** 5% | **SL:** 3% | **Max Hold:** 10 days
- **Max Concurrent:** 5 trades per system

### Success Criteria
| Metric | Historical Benchmark | Pass Threshold |
|--------|---------------------|----------------|
| Win Rate | 67-68% | >55% |
| Sharpe | 1.15-2.06 | >0.8 |
| Max Drawdown | 15-20% | <25% |
| BT-to-Forward Correlation | 0.34 (prior test) | >0.50 |

### Tracking Infrastructure
1. `forward_test_picks.py` — runs every 15 min, opens/closes paper trades
2. `forward_signal_scanner.py` — runs every 30 min, scans baby strategies
3. Discord nightly embed — "$1,000 Allocation Tracker"
4. `forward_test_results.json` — machine-readable results

---

## Risk Warnings

1. **Backtest ≠ Live:** Prior forward tests showed only 0.34 correlation between backtest and live results — meaning ~66% of backtest edge was overfitting
2. **Drawdowns are higher live:** Expected 15-20%, but prior forward tests hit 31%
3. **These strategies are selective:** RSI(2)<5 only fires during sharp drops in uptrends. There may be long periods with no signals
4. **Crypto volatility:** 50%+ drawdowns are possible in any crypto asset
5. **Not financial advice:** This is a paper trading experiment to validate system recommendations

---

## Pages Where Users See This

| Page | What's There | Link |
|------|-------------|------|
| Updates Page | Full explanation of reverse-engineering process | [Updates](https://findtorontoevents.ca/updates/) |
| Investment Hub | All 27+ systems in one dashboard | [Hub](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/hub/) |
| Consensus Monitor | Live system agreement view | [Monitor](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/monitor/) |
| Battleground | Baby strategy forward testing | [Battleground](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/) |
| Predictions Dashboard | Social predictor leaderboard | [Predictions](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/predictions/dashboard/) |
| Discord | Nightly combo reports + forward test tracker | Auto-posted |
| This Report | Full allocation analysis | `docs/reports/2026-03-02-system-allocation-analysis.md` |
