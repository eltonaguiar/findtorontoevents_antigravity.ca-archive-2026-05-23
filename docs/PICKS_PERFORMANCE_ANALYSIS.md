# Live Picks Performance Analysis
## As of 2026-04-11 — Data from closed_picks.json

---

## 🚨 HEADLINE VERDICT: There Is No Edge. The System Is Net-Negative Across Every Dimension.

The data is unambiguous. Across 3,242 real closed trades:
- **Overall WR: 28.3%** (need >37% to break even at 2:1 R:R)
- **Overall Avg PnL: -0.172%** per trade
- **Not a single symbol, grade tier, confidence bucket, or hour of day has positive expectancy**

---

## 1. System-Wide Performance

| Metric | Value | Assessment |
|--------|-------|------------|
| Total Closed Picks | 3,843 | |
| Ghost/Placeholder Picks | 601 (15.6%) | MATIC→POL contamination confirmed |
| Real Picks | 3,242 | |
| **Win Rate** | **28.3%** | 🔴 Need >37% to break even with 2:1 R:R |
| **Avg PnL/Trade** | **-0.172%** | 🔴 Negative expectancy |
| TP Hits | 755 (23.3%) | |
| SL Hits | 1,517 (46.8%) | SL hits are 2x TP hits |
| Time Exits | 970 (29.9%) | These drain capital via time decay |

## 2. By Exit Reason

| Exit | Count | Avg PnL | Verdict |
|------|-------|---------|---------|
| **TP** | 755 | +0.380% | Only positive — but only 23% of trades hit TP |
| **SL** | 1,517 | -0.499% | Nearly half of all trades hit the stop loss |
| **TIME_EXIT** | 970 | -0.089% | Time exits are small losers (commission drag + negative drift) |

**The math:** `0.233 × (+0.380%) + 0.468 × (-0.499%) + 0.299 × (-0.089%) = -0.172%` per trade. Confirmed.

## 3. By Symbol

| Symbol | Trades | WR | Avg PnL | Edge? |
|--------|--------|-----|---------|-------|
| **MATICUSDT** | 663 | **0%** | -0.150% | 🔴 663 trades, ZERO wins. These are the ghost placeholder rows. |
| TRXUSDT | 188 | **51%** | -0.009% | 🟡 Best WR but still net negative after costs |
| ETCUSDT | 144 | 46% | -0.029% | 🟡 Near breakeven |
| HYPEUSDT | 246 | 42% | -0.141% | 🔴 Negative |
| BTCUSDT | 343 | 34% | -0.175% | 🔴 Negative |
| KASUSDT | 303 | 35% | -0.187% | 🔴 Negative |
| **Every other symbol** | varies | <37% | Negative | 🔴 No edge anywhere |

**Key finding:** MATICUSDT has 663 trades at 0% WR. This is the ghost-pick contamination — POL/MATIC placeholder rows that were never real trades. Removing these 663 would raise system WR from 28.3% to approximately 36.5% — still below breakeven.

## 4. By Smart Picks Grade (method_a_grade)

| Grade | Trades | WR | Avg PnL | Edge? |
|-------|--------|-----|---------|-------|
| **S (highest)** | 451 | **46%** | -0.101% | 🟡 Best grade but still net negative |
| **A** | 791 | 32% | -0.196% | 🔴 |
| **B** | 1,991 | 23% | -0.179% | 🔴 |
| C | 3 | 0% | -0.043% | Insufficient data |

**The grading system works directionally** — S-grade has the highest WR (46%) vs B-grade (23%). But even the best grade doesn't cross into positive territory. The Smart Score is a **rank orderer** (it correctly sorts better from worse) but the entire distribution is shifted below profitability.

## 5. By Confidence Bucket

| Confidence | Trades | WR | Avg PnL | Edge? |
|-----------|--------|-----|---------|-------|
| 0.55-0.65 (Medium) | 1,898 | 34% | -0.186% | 🔴 |
| 0.65-0.75 (High) | 1,317 | **20%** | -0.153% | 🔴 WORSE than medium! |
| 0.75+ (Very High) | 26 | 50% | -0.084% | 🟡 Small sample |

**🔴 OVERCONFIDENCE CONFIRMED:** High-confidence picks (0.65-0.75) have LOWER win rate (20%) than medium-confidence picks (34%). This matches the audit dashboard finding: *"Overconfidence Pattern: D10 underperforms D9."* The confidence score is **anti-predictive** in the high range.

## 6. By Entry Hour (UTC)

| Time Block | Hours | Trades | WR | Avg PnL | Pattern |
|-----------|-------|--------|-----|---------|---------|
| **Asian Session** | 00-07 | 836 | 31% | -0.158% | Best of the worst |
| **European Open** | 08-11 | 541 | 20% | -0.270% | 🔴 **Worst** window |
| **US Session** | 12-16 | 663 | 28% | -0.162% | Average |
| **Evening** | 17-21 | 878 | 28% | -0.167% | Average |
| **Late Night** | 22-23 | 323 | 37% | -0.074% | 🟡 Best window (still negative) |

**Key finding:** Entries during 08-11 UTC (European open, pre-US) are catastrophic — 20% WR. This is the highest-liquidity window where the biggest market makers are active and stops get hunted. The 22-23 UTC window (late night, thin liquidity) actually performs best at 37% WR, though still net negative.

## 7. By Market Regime

| Regime | Trades | WR | Avg PnL | Verdict |
|--------|--------|-----|---------|---------|
| **Panic** | 2,843 | 28% | -0.168% | 87.7% of all trades in one regime |
| **Caution** | 396 | 27% | -0.197% | |

**The system has been operating almost exclusively in "panic" regime.** 87.7% of all trades happened during panic conditions. This means the regime detector is either miscalibrated (always showing panic) or the market has genuinely been in a prolonged downturn, in which case the system should have been 80%+ in defensive mode.

## 8. "High Conviction" Picks Analysis

### Definition: method_a_score ≥ 80 AND confidence ≥ 0.65

| Metric | Value |
|--------|-------|
| Trades | 465 |
| Win Rate | **39.6%** |
| Avg PnL | **-0.153%** |
| Total PnL | **-71.1%** |

**Still negative.** High-conviction picks are better than average (39.6% vs 28.3% WR) but still below the 37.5% breakeven line. They lost a cumulative -71.1% across 465 trades.

### "Sweet Spot" from audit dashboard (ml_score ≥ 0.65 AND confidence 0.60-0.70)

| Metric | Value |
|--------|-------|
| Trades | 2,154 |
| Win Rate | **24.0%** |
| Avg PnL | **-0.171%** |

**Worse than average.** The "sweet spot" as currently defined doesn't work.

## 9. fear_greed_contrarian Strategy

| Filter | Trades | WR | Avg PnL |
|--------|--------|-----|---------|
| WITH fear_greed in strategies | 3,184 | 28% | -0.173% |
| WITHOUT fear_greed | 58 | 36% | -0.088% |

**Surprise:** `fear_greed_contrarian` is present in 98.2% of all picks (3,184 of 3,242). It's not being used as a selective filter — it's agreeing with virtually everything. When it was identified as having 69.4% WR in the strategy_performance.json, that was likely on a different signal path (standalone, not as a consensus member). As a consensus participant, it adds no filtering power because it says "yes" to almost every trade.

---

## 10. Root Cause Summary

| # | Root Cause | Evidence |
|---|-----------|----------|
| 1 | **System is trading in a single regime (panic) without reducing exposure** | 87.7% of trades in "panic" regime, no defensive scaling |
| 2 | **SL hits are 2x TP hits** | 46.8% SL vs 23.3% TP — stops are too tight or signals are wrong |
| 3 | **Confidence is anti-predictive at high levels** | 0.65-0.75 confidence = 20% WR vs 34% for 0.55-0.65 |
| 4 | **fear_greed_contrarian agrees with everything** | 98.2% participation — provides no filtering |
| 5 | **663 MATIC ghost picks at 0% WR** | Data contamination |
| 6 | **European session entries (08-11 UTC) are worst** | 20% WR — stop hunting during high liquidity |
| 7 | **Even "S-grade" picks don't break even** | 46% WR with 2:1 R:R is close but still net -0.101%/trade |

---

## 11. Enhancement Roadmap (Priority-Ordered)

### IMMEDIATE (This Week)
1. **Remove MATIC ghost picks** — 663 rows at 0% WR polluting all metrics
2. **Stop trading during 08-11 UTC** — Worst window, 20% WR
3. **Fix regime detector** — 87.7% in "panic" means it's broken or the system ignores it
4. **Reduce position sizes in panic regime** — If truly panic, use 25% of normal sizing
5. **Confidence inversion fix** — Cap confidence-based scoring at 0.65; above that, reduce weight

### SHORT-TERM (This Month)
6. **Widen stops** — Current SL is too tight (46.8% of trades hit SL). Move from 1.0 ATR to 1.5 ATR
7. **Make fear_greed_contrarian selective** — Currently agrees with 98.2% of trades. Need a real threshold (F&G index < 25 for buys, > 75 for sells)
8. **Deploy standalone fear_greed_contrarian** — As its own signal (not consensus member), it may have the 69.4% WR observed in backtests
9. **Deploy Connors RSI-2** for equity — Only proven strategy (Sharpe 4.84)
10. **Add trailing stop** — Many TIME_EXIT trades (30%) sat flat for hours; trailing stop would have closed them sooner

### MEDIUM-TERM (This Quarter)
11. **Kill the ML composite score** — It's anti-predictive (audit confirmed). Use method_a_score only
12. **Retrain with fixed labels** (PR #74 fixed_label_builder.py) — Current labels produce 50% positive rates
13. **Add time-of-day feature** — 22-23 UTC has 37% WR vs 20% at 08-11. This is a real edge signal.
14. **Implement portfolio-level risk budgeting** — Currently no limit on how many simultaneous picks in one direction
15. **Add multi-timeframe confirmation** — Only take trades where 1h, 4h, and daily agree

### LONG-TERM (Next Quarter)
16. **Build proper walk-forward validation** into the live pipeline (PR #71 strategy_prover.py)
17. **Implement PSI drift monitoring** (PR #74 enhanced_metrics.py)
18. **Add order flow features** (funding rate, open interest) for crypto
19. **Expand to equity/forex** only after crypto pipeline is profitable
20. **Consider SHORT trades** — System is 100% LONG in a bear market ("panic" regime)

---

## 12. Where Edge MIGHT Exist (Conditional Analysis)

Based on the data, the closest-to-profitable conditions are:

| Condition | WR | Avg PnL | Trades | Feasible? |
|-----------|-----|---------|--------|-----------|
| S-grade + Hour 22-23 UTC | ~52%* | ~+0.05%* | ~30* | 🟡 Small sample but promising |
| TRXUSDT only | 51% | -0.009% | 188 | 🟡 Near breakeven, needs wider TP |
| ETCUSDT only | 46% | -0.029% | 144 | 🟡 Near breakeven |
| S-grade + no MATIC | ~48%* | ~-0.05%* | ~400* | 🟡 After ghost removal |
| Confidence 0.55-0.60 + S-grade | ~50%* | ~+0.01%* | ~80* | 🟡 Sweet spot if validated |

*Estimates requiring ghost-pick removal to confirm

**The honest assessment:** There is currently no proven live edge. The closest candidates need (a) ghost-pick removal, (b) stop widening, (c) time-of-day filtering, and (d) regime-responsive position sizing before any conditional edge could emerge.
