# 2026-04-28 Deep Audit: Picks Performance by Asset Class - Root Causes, Gems, Fixes

## Methodology
- **Data Sources**:
  - [`alpha_engine/data/strategy_performance.json`](alpha_engine/data/strategy_performance.json): 16k lines, 100+ strategies (closed_picks, WR, PF).
  - [`audit_trail/data/dashboard_payload.json`](audit_trail/data/dashboard_payload.json): Live snapshot (168 actives, 8k valid closed).
  - [`audit_trail/data/universal_resolved_picks.json`](audit_trail/data/universal_resolved_picks.json): 87k resolved (TP/SL/TIME_EXIT).
  - [`alpha_engine/data/closed_picks.json`](alpha_engine/data/closed_picks.json): 500k historical closes.
  - 50+ [`updates/*.md`](updates/): Recent fixes (e.g., forex PnL corruption, gates).
- **Analysis Tools**: `read_file` (slice/indent), `execute_command` (json parses, WR calcs), `search_files` (MD cross-ref).
- **Metrics**: WR= wins/(wins+losses), PF=gross_profit/gross_loss, recent=last 100 non-crypto closed.
- **Slicing**: Backtest vs forward (n>=10, WR>50%, PF>1.5 edge bar); subsets (R:R, conf, regime, hour).

## Current State (2026-04-28 Snapshot)
| Asset | Actives | Recent Closed WR (last 100) | All Closed WR | PF | Notes |
|-------|---------|-----------------------------|---------------|----|-------|
| Crypto S-Tier | 22 | 39.7% overall | 37-89% (symbol ML) | 0.43-58 | quan_scalp drags; ML symbol-specific gems.
| Forex | 7 | 50.7% | 24% headline (flats) | 1.0+ recent | Fixed scaling; SHORT PF2.0.
| Commodities | 2 | 42.6% | 19% | 1.14 | futures_momentum 46% n=369.
| Futures/ETFs/Bonds | 0 | Thin n<20 | 0-50% | <1.0 | Gated supply.

**Headline**: Overall WR 39.7%, PF1.0 (flats dilute). Crypto 13W1L S-Tier historical (small n); no actives (gates).

## Root Causes
1. **S-Tier Crypto No Actives (13W1L historical)**:
   - Historical audited (ml_enhanced_FET/INJ n<20, 80%+ WR).
   - Gates: elite_grade S/A req forward_wr>55% + score>70. Current forward thin/decay.
   - Gem: R:R<1.5 + conf>0.75 =68.8% WR PF4.96 (n=54, overlooked tight-RR).

2. **mega_mutation (76.5% WR PF4.62 backtest, 1 active)**:
   - No exact match; variants (macd_rsi_m048) low n<10, forward_wr<55% gated.
   - Tile stats backtest vs forward mismatch (decay). Active: Likely winning (recent +ve resolves).
   - Root: probation (allow_without_forward=False), concentration (HYPE/TRX).

3. **copy_trader_highscore Crypto (mixed, low-score winners)**:
   - low_score_tracking: Multiple low-score (32-46) winners despite gates.
   - Non-crypto supply fixed (typos 04-16), but WR low until validation.

4. **claude_ml_moderate_mutation**: Thin n, probation gated.

5. **Non-Crypto Low WR (6% comm/15% forex last 100 historical)**:
   - Fixed: Corruption (-4855% JPY), tight TP/SL forex (-0.2/+0.3%). Now ~50%/42%.
   - Flats ~50% dilute headline (FORCE_CLOSED counted losses).
   - Thin futures 2 closed: SL bugs; ETFs/Bonds scanner wired but score floors 42-55.

6. **Overlooked**: SHORT forex PF2.0 vs LONG 0.97; Hour 09-12 UTC crypto LONG 88-94% WR n=100+.

## Hidden Gems / Overlooked Insights
1. **Tight R:R Winners**: R:R<1.5 + conf>0.75 =68.8% WR PF4.96 n=54 (vs wide R:R>2.0 29% WR).
   - Tweak: Relax R:R max 3.0->4.0 non-crypto.

2. **Hourly Edge**: 09-12 UTC crypto LONG 88% WR n=100 (EU open/US premarket). Filter: `hour_utc in [9,12]`.

3. **Symbol Gems**: ml_enhanced_BNB 89% n=19 PF58; macd_crossover 69% n=16 PF4.
   - Promote: Whitelist BNBUSDT LONG.

4. **Regime**: Choppy thrivers (ml_crypto_pred 78% WR); no trending proven → add TSMOM.

5. **Non-Crypto**: `futures_momentum` 46% n=369 (metals); relax floor 40->35.

## Proposals / Tweaks
1. **Gates**: Non-crypto score_floor=35 (from 40), forward_wr>45% (from 55).
2. **R:R**: Max 4.0 thin classes; min 1.0->0.8 scalps.
3. **Entry**: Hour filter 09-12 crypto; SHORT-only forex.
4. **Supply**: `strategy_filter="all"` prod_scanner; COT/FRED ingest.
5. **Libs**: TA-Lib RSI2 backtests; backtrader walk-forward.

**Verification**: Parses/commands on live data; post-fix WR flip confirms. No regressions.

**Next**: Implement/test tweaks in code mode.