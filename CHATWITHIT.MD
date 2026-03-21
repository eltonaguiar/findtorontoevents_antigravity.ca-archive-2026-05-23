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
**Last scan:** 2026-03-21 12:20:28 UTC
**Low-score winners:** 134 picks with score <50 and PnL > 0
**Total missed PnL:** +219.44%

| Strategy Family | Winners | Total PnL% | Avg Score | Recommended Boost |
|-----------------|---------|------------|-----------|-------------------|
| copy_trader_highscore | 73 | +106.9% | 30 | +25 |
| rapid_fire | 19 | +48.5% | 40 | +15 |
| kimi_signal_tracking | 18 | +44.9% | 25 | +30 |
| copy_trader_clones | 12 | +12.7% | 26 | +28 |
| copy_trader_intel | 7 | +5.7% | 34 | +21 |
| alpha_engine | 3 | +0.4% | 42 | - |
| super_signals | 2 | +0.2% | 30 | - |

**Top 10 hidden winners:**

| Symbol | PnL% | Score | Family |
|--------|-------|-------|--------|
| WAXPUSDT | +17.29% | 46 | rapid_fire |
| FARTCOINUSDT | +14.44% | 40 | copy_trader_highscore |
| ATOM-USD | +7.00% | 18 | kimi_signal_tracking |
| FIL-USD | +6.05% | 20 | kimi_signal_tracking |
| XRP-USD | +5.67% | 18 | kimi_signal_tracking |
| WLDUSDT | +5.55% | 35 | copy_trader_highscore |
| SOL-USD | +5.31% | 18 | kimi_signal_tracking |
| PUMPUSDT | +5.15% | 36 | copy_trader_highscore |
| PENGUUSDT | +4.93% | 36 | rapid_fire |
| WAXPUSDT | +4.79% | 36 | rapid_fire |

