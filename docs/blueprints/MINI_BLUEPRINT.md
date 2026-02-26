# MINI BLUEPRINT — Trading Systems Status
## Feb 26, 2026 21:00 UTC | F&G=11 (Extreme Fear) | BTC ~$67,400

**Hub:** https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/hub/

## SCORECARD

| System | Active | Closed | WR | P&L | Status |
|--------|--------|--------|-----|-----|--------|
| Mercury 2 | 10 | 25 | 40% | +23% | LONG-only, regressed from 94% |
| Claws of Doom | 3 | 2 | 100% | +12.8% | Expanded to 10 symbols |
| Alpha Engine | 30 | 141 | 34.8% | -$5,751 | Overhauled: 11 dead killed |
| Crypto ML Edge | 2 | 6 | 0% | -8.5% | Retraining (LightGBM) |
| KIMI v11.0 | — | — | — | — | 81 algos, every 15min |
| Battleground A | 0 | 3 | 0% | Neg | Dormant (all SL losses) |
| Battleground B-E | 0 | 0 | n/a | — | Fixed, awaiting picks |
| Breakout Arena | 0 | 0 | n/a | — | Dormant |

**13 systems total** | 22 GitHub Actions workflows | Scans every 5-30 min

## WHAT WORKS

1. **F&G contrarian entry** — Mercury 2 + Claws buy during retail panic (F&G<20)
2. **ATR trailing stops** — Lock BE at +1x ATR, trail after; prevents giveback
3. **XGBoost ensemble** — 3 models (conservative/aggressive/balanced) averaged
4. **Time exits** — Force-close after 24h prevents slow bleeds
5. **Multi-timeframe trend filter** — Daily 50-MA + MACD alignment (+142% Sharpe)
6. **Tiered TP exits** — 1.5R/3R partials + runner captures extended moves
7. **Cross-system consensus** — Sharpe-weighted aggregation across systems

## WHAT FAILS

1. **PANIC_SELL shorts** — Battleground A shorted during bounces → 0% WR
2. **ICT/SMC in fear** — FVG, BOS fail when F&G<20 (Alpha Engine drag)
3. **Models near coin-flip** — Mercury prob 0.487, edge is regime filters not ML
4. **On-chain lag** — MVRV, NVT too slow for volatile crypto
5. **Mercury regression** — WR dropped 100%→40% after 25 trades (LONG-only)

## TOP STRATEGIES (Alpha Engine, min 2 trades)

| Strategy | WR | Record | Direction |
|----------|-----|--------|-----------|
| community_london_breakout_v2_forex | 100% | 2/2 | SELL-only |
| multi_sigma_reversal | 100% | 3/3 | SELL-only (3x boost) |
| spike_macd_divergence | 100% | 3/3 | BUY-only (2x boost) |
| autocorrelation_exploiter | 83% | 5/6 | SELL-only (4x boost) |
| hurst_regime_adaptive | 83% | 5/6 | BUY-only (4x boost) |

## FIXES APPLIED (Feb 26)

### Round 1 — Performance Overhaul
- Alpha: killed 11 dead strategies (0% WR), direction restrictions, SL widened 1.5x→2.25x ATR
- Proven strategy boost: top 7 get 2-4x confidence multiplier
- ML patience: 12+ picks before evaluation (was 8)

### Round 2 — System Fixes
- Health gate: `min()` → `max()` for confidence (was killing signals when ml_score=0.5)
- Claws of Doom: 3→10 symbols + smart_round() for sub-$1 coins
- KIMI table: removed 7 phantom header columns
- System C: "MODEL TRAINED" → "HEURISTIC MODE" (honest labeling)
- Mercury 2: added SHORT explanation note (risk engine blocks shorts in oversold)

### Round 3 — Data Quality (17 files)
- Added `direction` + `timestamp` fields to Alpha picks
- Fixed PEPE/SUI CoinGecko ID leaks, added runtime sanitizer
- KIMI dedup + entryPrice aliases for aggregator
- Mercury TP/SL sanity guard (SL clamped min 1% from entry)
- All Discord: EST timezone, W/L counts, no scientific notation

### Round 4 — KIMI Research (10 implementations)
- 4 new microstructure strategies (OBI, options skew, Coinbase premium, perp basis)
- Meta-labeler gate on all 6 ML scanners (Lopez de Prado)
- Regime-strategy router (blocks shorts in panic, longs in euphoria)
- DSR hard gate (blocks systems with no statistical edge)
- StandardScaler leakage fix in 4 training files
- Fractional differentiation (d=0.4) for stationarity
- Universe swap: LTC/BCH/DOT → NEAR/RENDER/TAO

## KEY ARCHITECTURE

```
Scrapers → JSON data → GitHub Actions (5-30 min) → Dashboards + Discord
                                    ↓
                          Cross-Aggregator (5 min)
                          Sharpe-weighted consensus
                          Regime router + DSR gate
```

**Health Gate** (shared by Battleground A-E):
- SAFE → trade freely | CAUTION → 50% size | WARNING → 25% size
- PANIC + F&G≤15 → BUY conf≥0.50 at 50%, SELL conf≥0.58 at 35%

**Quality Gates** (system-wide):
- Meta-labeler: filters 70-90% bad trades (heuristic→RF at 50+ trades)
- DSR gate: blocks systems with p-value > 0.05
- Regime router: no shorts in panic, no longs in euphoria

## DASHBOARDS

| System | URL |
|--------|-----|
| Hub | [hub/](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/hub/) |
| Alpha | [alpha/](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/alpha/) |
| Mercury 2 | [mercury2/](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/mercury2/) |
| KIMI | [riseoftheclaw.html](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/riseoftheclaw.html) |
| Battleground | [battleground/](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/battleground/) |
| Claws of Doom | [CLAWSOFDOOM](https://eltonaguiar.github.io/CLAWSOFDOOM/) |
| Monitor | [monitor/](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/monitor/) |
| Edge | [edge/](https://eltonaguiar.github.io/findtorontoevents_antigravity.ca/edge/) |

## HONEST ASSESSMENT

**The edge is NOT from ML predictions** (models are coin-flip quality). The edge comes from:
1. Regime filters (only trade in extreme fear/greed)
2. Risk management (ATR stops, time exits, position sizing)
3. Strategy selection (proven strategies get boosted)

**Next priorities:** Mercury 2 retrain, correlation management (max 4 crypto LONGs), walk-forward validation, expand features beyond price/volume.

*Full details: [BLUEPRINT_ANALYSIS_v3.md](../BLUEPRINT_ANALYSIS_v3.md) | [SIMPLE_BLUEPRINT](2026-02-25_0818EST_SIMPLE_BLUEPRINT.md)*
