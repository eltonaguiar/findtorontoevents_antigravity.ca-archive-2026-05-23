# CHATWITHIT.MD — Automated Scoring Feedback Loop

## How This Works
Every 30 minutes, the system checks active picks for HIGH PERFORMERS with LOW SCORES.
When found, they are logged here as scoring anomalies that need investigation.
Claude should check this file periodically and adjust scoring weights accordingly.

## Current Scoring Anomalies (auto-updated)

### HIGH PERFORMERS WITH LOW SCORES (need score BOOST)
These picks are currently WINNING but have scores below 50 — the score is WRONG.

| Symbol | PnL% | Score | Strategy | System | Why Score Is Wrong |
|--------|-------|-------|----------|--------|--------------------|
| WAXPUSDT | +15.31% | 34 | binance_smart_money | copy_trader_intel | Copy trader signals not scored properly |
| FARTCOINUSDT | +14.44% | 32 | hs_NMTD_25M | copy_trader_highscore | Highscore system underweighted |
| FETUSDT | +11.83% | 20 | clone_hl_copy_Auros_66M | copy_trader_intel | Clone picks scored too low |
| SPXUSDT | +11.27% | 31 | copy_hl_whale_24.5M | copy_trader_intel | Whale copy signals not scored |
| TRUMPUSDT | +9.88% | 29 | macd_crossover | rapid_fire | MACD winning despite low score |
| WIFUSDT | +7.87% | 37 | stochrsi_macd_combo | rapid_fire | StochRSI+MACD combo underrated |

### RECOMMENDED SCORING CHANGES
Based on 203 winning crypto picks with mean score 38 (median 31):

1. **copy_trader_intel picks**: Currently scored 20-34. Should be 60-80 (65% WR on active picks)
2. **copy_trader_highscore**: Currently scored 32. Should be 70+ (these are pre-filtered high-score picks)
3. **copy_trader_clones**: Currently scored 12-17. Should be 50+ (following proven traders)
4. **rapid_fire MACD/StochRSI**: Currently scored 29-37. Need evaluation — some are winning big
5. **kimi_signal_tracking**: Currently scored 14-16. Needs boost if WR proves out

### WHAT-IF PORTFOLIO SCENARIOS
If we traded ALL crypto picks (score>=0): 203 winners out of 551 = 36.9% WR
If we traded score>=30: 115/304 = 37.8% WR
If we traded score>=50: 48/109 = 44.0% WR (BUT misses 155 winners!)
If we traded score>=70: 20/54 = 37.0% WR (score stops helping above 50)

**OPTIMAL**: score>=30 captures most winners while filtering worst noise.
Current filter at score>=50 is TOO AGGRESSIVE — killing 76% of winning picks.

## Action Items
- [ ] Boost copy_trader_intel base score from ~25 to 65
- [ ] Boost copy_trader_highscore base score from ~32 to 75
- [ ] Boost copy_trader_clones base score from ~15 to 55
- [ ] Lower score threshold from 50 to 30 in default filter
- [ ] Add strategy-family scoring weights to score calculation

### LOW-SCORE TRACKER SNAPSHOT (auto-updated)
**Last scan:** 2026-03-21 10:17:05 UTC
**Low-score winners:** 52 picks with score <50 and PnL > 0
**Total missed PnL:** +105.37%

| Strategy Family | Winners | Total PnL% | Avg Score | Recommended Boost |
|-----------------|---------|------------|-----------|-------------------|
| copy_trader_highscore | 21 | +37.5% | 45 | +10 |
| kimi_signal_tracking | 11 | +29.1% | 38 | +17 |
| copy_trader_intel | 9 | +19.4% | 37 | +18 |
| goldmine_stocks | 8 | +18.5% | 37 | +17 |
| quan_engine | 1 | +0.5% | 31 | - |
| kimi_riseoftheclaw | 1 | +0.4% | 41 | - |
| alpha_engine | 1 | +0.0% | 35 | - |

**Top 10 hidden winners:**

| Symbol | PnL% | Score | Family |
|--------|-------|-------|--------|
| COP | +7.69% | 24 | goldmine_stocks |
| ATOM-USD | +7.00% | 35 (boosted) | kimi_signal_tracking |
| FIL-USD | +6.86% | 37 (boosted) | kimi_signal_tracking |
| SOL-USD | +5.74% | 35 (boosted) | copy_trader_intel |
| XRP-USD | +5.37% | 35 (boosted) | copy_trader_intel |
| BCH-USD | +4.70% | 37 (boosted) | copy_trader_intel |
| FETUSDT | +4.37% | 39 (boosted) | copy_trader_highscore |
| FETUSDT | +4.37% | 45 (boosted) | copy_trader_highscore |
| JPY=X | +3.88% | 49 (boosted) | kimi_signal_tracking |
| XOM | +3.61% | 41 | goldmine_stocks |

