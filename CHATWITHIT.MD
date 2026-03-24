# Non-Crypto Performance Fix Plan & Findings - 2026-03-24

## Executive Summary
Non-crypto (Forex, Equity, Commodities/Futures) underperforms severely:
- **Forex**: 131 trades, 33.9% WR, PF 0.53, -18.17% PnL
- **Equity**: 762 trades, 31.8% WR, PF 0.63, -617% PnL
- Commodities grouped as equity (no separate category).

**Root Causes** (from audits):
- Low win rates, poor RR (<1.5), conflicting signals on same symbol.
- Asset taxonomy was dirty: crypto names from `claude_gainer` / copy-trader style sources were falling into `EQUITY`, and commodity futures were being flattened into equity in the dashboard rollup.
- Forex had a deadlock gate: `production_scanner.py` blocked new forex ideas when history was too small, which prevented them from ever accumulating the sample needed to graduate.
- The new forex module still needed wiring fixes: missing stochastic helper, no `FOREX_STRATEGIES` export, and strategy-name mismatches against the existing registry/whitelist names.
- Missing filters: volume confirmation, HMA trend alignment, multi-TF RSI, ATR-based TP/SL.
- Over-reliance on unproven ML/heursitics (e.g., claude_gainer_ml 11% WR).
- `non_crypto_agent/main.py` originally treated `compute_elite_score()` like a scalar, used a blanket `RR >= 1.5` filter that is too blunt for forex, and did not remove symbol-level direction conflicts.

**Plan**: Selective (Option 3) + enhancements. Target 50%+ WR on 50+ forward trades before live.

## 0b. No-Kill Policy Implementation (2026-03-24)

**Policy declared:** "do NOT kill any systems/strategy — always try an inverse or mutation first."

**Changes made to enforce this:**

### `alpha_engine/non_crypto_quality_gate.py`
- Renamed `KILLED_STRATEGIES` → `INVERSE_PENDING_STRATEGIES`
- Old docstring: "Hard block for provably negative-edge strategies" → replaced
- `claude_gainer_ml` and `claude_gainer_ml_perf` are no longer hard-blocked; they now receive 0.5x confidence until an inverse variant is validated
- `KILLED_STRATEGIES` kept as a backward-compat alias pointing to `INVERSE_PENDING_STRATEGIES`

### `alpha_engine/auto_tuner.py`
- Renamed `HARD_DISABLED_STRATEGIES` → `LOW_CONFIDENCE_STRATEGIES` (~50 strategies)
- `HARD_DISABLED_STRATEGIES` kept as alias for backward compat
- `is_strategy_disabled()` updated: **no longer returns True for the low-confidence set**
  - Only hard-blocks `_15m_D_ensemble_stack` pattern (frozen ml_score bug — untradeable, not just poor)
  - Category and dynamic auto-kill still apply
- Added `get_strategy_confidence_multiplier()` — returns 0.4x for low-confidence strategies, 1.0x for everything else
- Removed the `# TODO: Mutate Before Kill` comment — policy is now structural, not advisory

### `alpha_engine/data/core_whitelist.json`
- Restored `claude_gainer_ml_perf::claude_gainer_ml` (was removed in commit `ac996a0985` — violates no-kill policy)

**Commit:** policy: no-kill — LOW_CONFIDENCE replaces HARD_DISABLED; restore claude_gainer_ml

---

## 0. Implementation Update (2026-03-23 Toronto / 2026-03-24 UTC)
- Fixed dashboard asset classification so crypto-like symbols no longer leak into equity and commodity futures no longer disappear into the equity bucket.
- Kept strict non-crypto probation in `smart_picks_engine.py`: current active non-crypto flow is mostly being blocked by allowlist and score gates, which is correct given the loss profile.
- Removed the forex catch-22 in `production_scanner.py`: forex is no longer blocked just because it has too little history; it only gets blocked once there is enough evidence that it is actually bad.
- Repaired `alpha_engine/forex_strategies.py` so it imports cleanly, exports `FOREX_STRATEGIES`, uses canonical strategy names (`carry_trade_momentum`, `forex_rsi2_mean_reversion`, `forex_tsmom_12m`, `cot_positioning`, `forex_mean_reversion_200d`), and applies tighter ATR-aware forex TP/SL logic.
- Fixed `alpha_engine/commodities_strategies.py` so the oil momentum strategy reads Bollinger bands with the correct `middle` key instead of crashing on `bb["mid"]`.
- Tightened `non_crypto_agent/main.py` so it:
  - scores picks correctly with `compute_elite_score()`
  - paper-flags curated non-crypto picks
  - uses category-aware RR floors instead of one blunt global threshold
  - drops symbol-level direction conflicts
  - deduplicates to the strongest surviving pick per symbol
- Smoke run result on `2026-03-23`:
  - 42 symbols fetched
  - 12 raw non-crypto candidates generated
  - 0 curated quality picks survived
  - rejections: 2 low-confidence, 10 low-elite, 0 RR failures, 0 conflicts
- That zero-pick result is acceptable for now. Given the current non-crypto damage, "no trade" is better than forcing weak forex/equity/futures picks live.

## 1. Keep Top Performers
| Strategy | Category | Performance | Action |
|----------|----------|-------------|--------|
| quality-momentum-scout | Equity | 50% WR, PF 1.64 | **KEEP** + enhance filters |
| post-earnings-rev-scout | Equity | 100% WR (2 trades) | **KEEP** + expand sample |
| cot_positioning | Futures | Score 96 | **KEEP** |

## 2. Kill Losers
- claude_gainer_ml (-27% PnL, 11% WR)
- All sub-35% WR equity strats (audit shows most are).

## 3. New & Enhanced Strategies
### Forex (CREATE `alpha_engine/forex_strategies.py`)
1. **Carry Trade** (adapt [`basis_carry.py`](alpha_engine/basis_carry.py)): Long high-yield (AUDJPY), short low.
2. **Asian Range Scalper** (integrate [`asian_range_scalper.py`](asian_range_scalper.py))
3. **ORB Breakout** (from fleet: 9:30AM range)
4. **Connors RSI2** (proven 68% WR from battleground)
5. **Cross-Sectional Momentum** (Jegadeesh-Titman academic)

### Equity/Stocks (ENHANCE `equity_strategies.py`)
- **All existing**: Add filters:
  - HMA slope >0 (long), <0 (short)
  - volume_ratio >1.2
  - RSI 1h & 4h aligned (>45 long)
- **New**:
  - PEAD (post-earnings drift, Ball-Brown 1968)
  - 52-Week High Momentum (George-Hwang 2004)

### Commodities/Futures (ENHANCE `commodities_strategies.py`)
- Keep seasonal_momentum, gold_safe_haven, metals_mean_reversion.
- Add: Volatility regime filter (ADX>20 trending only).

**Global Enhancements** (all strats):
- TP = entry ± 3*ATR(14), SL = ±1.5*ATR → min RR 1.5
- Non-crypto confidence CAP 0.72
- Proven academic bonus in elite_scorer.py

## 4. Deploy Agent Team
Create `non_crypto_agent/` (modeled on [`ab_testing_agent`](ab_testing_agent/)):
- `main.py`: Fetch data (yfinance), run forex/equity/commodities strats, elite_score picks, output picks.json
- `config.py`, `database.py`, `dashboard.py`
- Schedule: daily cron `cd non_crypto_agent && python main.py`

Separate `forex_agent/`, `equity_agent/` if needed.

## 5. Integration & Testing
- Update [`config.py`](alpha_engine/config.py): Add FOREX_STRATEGIES import
- Update [`elite_scorer.py`](alpha_engine/elite_scorer.py): +10 pts proven strats, non-crypto cap
- Backtest: `backtest_new_strategies.py`
- Verify: >50% WR on 50+ simulated trades
- Live: Paper trade 30 days

## 6. Expected Outcomes
- Forex/Equity WR → 50-60%
- PF >1.0
- Positive expectancy
- Non-crypto contributes positively or neutral.

**Status**: Plan implemented iteratively. Findings updated here. Git commit at completion.

---
*Generated by Kilo Code (code mode)*
