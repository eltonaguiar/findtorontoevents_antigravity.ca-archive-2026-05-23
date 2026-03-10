# Portfolio Challenge — Key Learnings & Mistakes

A comprehensive record of mistakes, learnings, and lessons from Claude's 19-Portfolio Challenge so that future AI operators or humans can avoid repeating the learning curve.

---

## Critical Mistakes (Cost Real P&L)

### 1. Keltner Variant Bypass (Hour 1 — CATASTROPHIC)
- **What happened:** Strategy names like `keltner_compression_expansion_eth_v1` didn't match symbol-lock key `crypto_keltner_compression_expansion`
- **Result:** 0/11 WR (all SL hits) across 8 portfolios, wiped gains from other strategies
- **Root cause:** Using exact string match for symbol-locking when strategies have variant suffixes
- **Fix:** Substring matching (`if lock_key in strategy_name`) + KELTNER_BLOCK_PATTERNS blocklist
- **Lesson: ALWAYS use substring matching for strategy name lookups. Never exact match.**

### 2. 40% WR Systems Passing Through (Hour 1)
- **What happened:** MIN_SYS_WR was 35%, allowing 40% WR systems that lose after 0.40% round-trip costs
- **Result:** 13 positions from barely-passing systems flooding portfolios
- **Fix:** Raised MIN_SYS_WR to 45%
- **Lesson: Account for commission in WR thresholds. 0.40% RT cost means WR<45% is mathematical loss.**

### 3. ml_bg_system_f Sneaking Through (Hour 1)
- **What happened:** System had PF 0.95, 56 trades — mathematically guaranteed loss — but passed generic filters
- **Fix:** Added BLOCKED_SYSTEMS set with explicit system blocks
- **Lesson: Check profit factor (PF) not just win rate. PF < 1.0 = losing system regardless of WR.**

### 4. Same Strategy in 10+ Portfolios
- **What happened:** Limited signal pool meant same BTC LONG from drawdown_recovery_rsi appeared in most portfolios
- **Root cause:** Only 2-3 proven strategies passing firewall, all portfolios drawing from same pool
- **Mitigation:** Added deep-value engine as independent signal source
- **Lesson: Portfolio diversification requires signal diversification. Multiple selectors on same signal pool = correlation risk.**

---

## Design Mistakes (Caught Before Damage)

### 5. Selector Thresholds Too Aggressive
- R:R >= 2.5 requirement: Real picks max at ~1.6
- Confidence >= 0.80: Real picks range 0.55-0.73
- **Fix:** Calibrated ALL selector thresholds to actual pick distribution
- **Lesson: Test selectors against real data distribution BEFORE deploying. Paper theory ≠ live conditions.**

### 6. has_conflict Hard-Block on Prop Conservative
- All battleground picks have has_conflict=True (normal for multi-system environment)
- Hard-blocking conflicts = 0 picks for Prop Conservative
- **Fix:** Changed to score penalty (0.5x multiplier) instead of hard block
- **Lesson: Never hard-block on a field that's always true in your data source.**

### 7. Proven Bonus Exact Match
- `drawdown_recovery_rsi_eth` didn't get proven bonus because exact key was `drawdown_recovery_rsi`
- **Fix:** Switched to `any(k in strat for k in tier1_keys)` substring matching
- **Lesson: Same as #1. Substring matching should be the default for strategy lookups.**

---

## Statistical Cautions

### 8. Annualized Projections from Hours of Data
- +0.4% in 3 hours does NOT equal 48% annual
- Crypto moves 1-5% per day routinely
- Need 200+ closed trades and 30+ days for statistical significance
- Current status: 0 closed trades from this run
- **Lesson: Never project annualized returns from < 30 days of data. Report raw numbers only.**

### 9. Backtest vs Forward vs Live Gap
- Backtest WR: often 60-80%
- Forward test WR: usually 5-15% lower
- Live WR with commissions: another 3-5% lower
- **Lesson: Expect 10-20% WR degradation from backtest to live. Budget for it in position sizing.**

---

## Architecture Learnings

### 10. Two-Stage Firewall is Essential
- Stage 1 (pass/fail) catches garbage before scoring
- Stage 2 (scoring) ranks quality picks
- Without Stage 1, bad picks can score well on one metric and slip through
- **Lesson: Always have a hard filter before a scoring function.**

### 11. Kill Criteria Needs Minimum Trade Count
- Originally killing at 30 trades — too slow to react
- Changed to 20 trades — catches bad systems faster
- But <20 trades is too noisy for kill decisions
- **Lesson: 20 trades is the minimum for statistical confidence in kill decisions.**

### 12. Commission Tracking Must Be Explicit
- Canadian IBKR: 0.15% per side crypto, $1 min + $0.0035/share equities
- 0.40% round-trip eats into edge significantly
- A 55% WR system with 1:1 R:R loses money after commission
- **Lesson: Track commissions per trade. Report P&L post-commission always.**

### 13. Deep-Value Needs Patience
- Buy-the-blood strategies (DCA into drawdowns) take days/weeks to play out
- SUI at -53% from 90d high won't bounce in hours
- TP at 50% recovery = may take 2-4 weeks
- **Lesson: Don't judge deep-value strategies on hourly performance. Use weekly/monthly timeframes.**

---

## Configuration Cheat Sheet (Quick Reference)

```
MIN_SYS_WR = 45%          # Below this, system loses after commission
MIN_SYS_CLOSED = 5        # Need at least 5 trades to evaluate
MIN_RR = 1.2              # Minimum reward:risk
KILL_WR_THRESHOLD = 45%   # Auto-block after 20+ trades
KILL_PF_THRESHOLD = 1.0   # PF < 1.0 = guaranteed loss
COMMISSION_CRYPTO = 0.15% # Per side (IBKR)
SLIPPAGE = 0.05%          # Per side estimate
TRAIL_ACTIVATE = 5%       # Start trailing stop
MAX_HOLD = 14 days        # Force close
STALE_LOSS = 7 days       # Close if still losing after 7d
```

---

## What Worked Well

1. **4-AI Consensus Firewall**: Mercury + Grok + Codex + Gemini reviewing strategies — each caught things others missed
2. **Symbol-locking**: Keltner BTC=72% WR vs ETH=33% WR proves asset matters as much as strategy
3. **Kelly-fraction sizing**: Half-kelly capped at 8% prevents overleveraging on any single trade
4. **Strategy family concentration**: Max 2 per family prevents single-strategy blowup
5. **Regime filtering**: Blocking breakouts in choppy markets prevents the most common failure mode
6. **Deep-value engine**: Independent signal source not reliant on battleground system
7. **Reset tracking with lifetime stats**: Can analyze failures across resets

---

## Recommendations for Next Operator

1. Run for minimum 30 days before trusting results
2. Don't add new strategies mid-run — creates comparison problems
3. Always check `sys_pf` not just `sys_wr` — PF is more reliable
4. Watch for strategy crowding — if all portfolios hold same pick, you have correlation risk
5. The Contrarian portfolio will often be empty — that's BY DESIGN (only trades against crowd)
6. Deep-value portfolios need WEEKLY evaluation, not hourly
7. Prop firm portfolios WILL reset — that's expected. Track lifetime stats across resets.
8. When in doubt, check the BLUEPRINT.md for architecture details
