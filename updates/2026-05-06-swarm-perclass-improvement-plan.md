# Per-Asset-Class Audit — Improvement Plan
**Generated:** 2026-05-06 | **Source:** Session swarm (thinker-gpt) + prior FWD_WR_ML action items
**Branch:** `docs/asset-class-outlier-audit-2026-05-05`

---

## Live Audit State (from `dashboard_payload.json`, 2026-05-05)

| Asset Class | n (recent_closed) | Win Rate | Profit Factor | Total PnL | Status |
|-------------|------------------:|--------:|-------------:|----------:|:------:|
| CRYPTO | 1,537 | 44.6% | 0.36 | +348.3 | ⚠️ High variance, outsized winners, PF drag |
| EQUITY | 271 | 55.4% | 0.62 | +226.7 | ✅ Best WR, but small avg win / large avg loss |
| COMMODITY | 703 | 43.8% | 0.22 | +34.2 | 🔶 COT signals: 73% WR; non-COT: dragging |
| FOREX | 900 | 46.6% | 0.22 | +14.5 | ❌ Persistent structural underperformance |
| ETF | 87 | 52.9% | 0.20 | +19.1 | 🔹 Thin but trending positive |
| BOND | 20 | 50.0% | 0.72 | +3.4 | 🔸 Insufficient sample |

**Known systemic gaps:**
- Walkforward OOS returns are ALL ZEROS — data pipeline not populated
- `fwd_wr` field missing from `recent_closed` picks
- `quan_engine` (CRYPTO) lost -24.0 across high pick count — dangerous silent drag
- Per-class strategy-level data shows huge heterogeneity within each asset class

---

## Top Strategies by Asset Class

| Rank | CRYPTO | EQUITY | FOREX | COMMODITY |
|------|--------|--------|-------|-----------|
| #1 | luxalgo_confluence (+129.5, n=292) | donchian-stock-breakout (+59.2) | MeanReversionBB (+5.6, n=?) | COT patterns (+73% WR) |
| #2 | mega_mutation_macd_rsi_m048 (+73.1) | rs-breakout-scout (+43.7) | forex_rsi2_mean_reversion (+4.6) | momentum (+50% WR) |
| #3 | crypto_drawdown_convexity_recovery (+22.1) | hoffman_elite_v4 (+26.0) | btc_dominance_reversal (+3.8) | mean_reversion (+40% WR) |
| WORST | quan_engine (-24.0) | futures_momentum (0% WR) | myfxbook_retail_contrarian (-29pp decay) | non-COT commodity strategies |

> ⚠️ FOREX top strategies show thin absolute PnL (+5.6, +4.6) against 900 total picks — sample sizes should be verified before treating as proven.

---

## Prioritized Action Items (Merged)

### P0 — BROKEN (Must Fix Immediately)

**P0-A: `forward_wr` always = 0.5 — Fix annotation order in `forward_validator.py`**
- Move `annotate_picks_with_forward_gate()` BEFORE the first `save_active_picks()` in `run_validation()`
- Enables real per-strategy WR to propagate into picks before persistence
- Unblocks: ML ranker's `#1 feature (40% weight)`, all downstream P1 items
- Ref: `updates/FWD_WR_ML_ACTION_ITEMS_2026-05-05.md` §P0-A for exact line numbers

**P0-B: Non-Crypto Scoring Broken — 1232 picks with `elite_score < 0.5`**
- `elite_scorer.py` `_get_strategy_forward_wr()` receives `strategy_perf=None` for non-crypto
- Inject per-asset-class forward_wr from `strategy_performance.json` in `compute_method_c_score()`
- Replace hardcoded `min_forward_wr: 0.50` in `non_crypto_policy.py` with dynamic lookup
- Ref: `updates/FWD_WR_ML_ACTION_ITEMS_2026-05-05.md` §P0-B for exact code

---

### P1 — HIGH-IMPACT (This Week)

**P1-A: Deploy Regime Gate in Production Scoring** ⭐ Highest leverage
- `regime_flip_detector.py` + `apply_regime_adaptive_tp_sl()` exist but are dead code
- Connect regime detection at pick emission in `scanner.py` and `production_scanner.py`
- Add position sizing gate (respect regime limits), TP/SL adaptation, score bonus
- **Expected:** Prevent all-LONG-in-choppy crashes; 8-12% improvement in realized PnL
- Ref: `updates/FWD_WR_ML_ACTION_ITEMS_2026-05-05.md` §P1-A

**P1-B: Transaction Cost Modeling — Net Edge Filter**
- Normal trades don't have transaction costs deducted; crypto fees + slippage + funding erode edge
- Add `compute_net_edge()` as filter gate in `scanner.py`: block if net edge < 5 bps
- Deduct cost from score; include net edge in strategy stats
- **Expected:** 5-15% improvement in realized WR on cost-heavy asset classes
- Ref: `updates/FWD_WR_ML_ACTION_ITEMS_2026-05-05.md` §P1-B

**P1-C: Inverse Trade Backtests — Identify Anti-Predictive Strategies**
- For every closed pick: compute what PnL would have been on the opposite direction
- Strategies with `edge_reversal_rate > 30%` are systematically going against the market
- Use as quality gate to suppress anti-predictive strategies
- **Expected:** Identify quan_engine and myfxbook_retail_contrarian as anti-predictive
- Ref: `updates/FWD_WR_ML_ACTION_ITEMS_2026-05-05.md` §P1-C for full implementation

---

### P2 — HIGH-IMPACT PER ASSET CLASS

#### FOREX (900 picks, 46.6% WR, PF 0.22 — worst structural performer)

**P2-FX-1: Kill/probation rule for structurally weak strategies**
- Disable if `last 50 trades PF < 0.9` OR `decay > 15pp WR` OR `avg adverse excursion > avg favorable excursion`
- Re-enable only after a fresh walkforward pass
- Target: `myfxbook_retail_contrarian` (-29pp decay), `btc_dominance_reversal` (thin edge)

**P2-FX-2: Regime-split strategy routing**
- Classify regime: trend (ADX, DXY), range (low vol), macro-volatility (central bank events)
- Route: trend → breakout/momentum only; range → mean reversion only; macro-event → widen stops / halve size
- Prevents FX strategies from firing in wrong market states

**P2-FX-3: Crowding and concentration penalty**
- If multiple USD-correlated FX pairs trigger simultaneously, keep only top 1-2 by score
- Apply pair-family caps: max 1 EUR cross + 1 JPY cross per rebalance cycle
- Reduces signal redundancy and correlated losses

**P2-FX-4: Upgrade mean-reversion entries — require confirmation**
- `MeanReversionBB` (+5.6) and `forex_rsi2_mean_reversion` (+4.6) are marginally positive
- Require candle reversal or short-term momentum turn before entry (not just BB touch)
- Add time stop: if no reversal within X bars, exit

**P2-FX-5: Rebuild FX scoring around forward edge, not signal count**
- Replace `min_forward_wr: 0.50` with per-strategy dynamic threshold using strategy_performance.json
- Weight by OOS PF, not just pick frequency

---

#### CRYPTO (1,537 picks, +348.3 PnL, but PF 0.36)

**P2-CR-1: Cap left-tail losses — fix PF (not WR)**
- CRYPTO wins are outsized but losers are too large in bad regimes
- Apply volatility-normalized stop distance and max-loss caps per trade
- Size positions so 1R is constant across symbols
- Reduce size by 30-50% when realized vol or funding dispersion spikes

**P2-CR-2: ⚠️ KILL/THROTTLE `quan_engine` — high pick count, negative PnL**
- -24.0 PnL despite high pick count = dangerous silent portfolio drag
- Must NOT wait for inverse backtest (P1-C) — act now as priority action
- Immediate: cut score weight and position size by 75%
- Gate for re-enrollment: require `last 100 trades PF > 1.05`, `drawdown < threshold`, positive OOS expectancy
- Also check: does `quan_engine` appear in the FOREX, COMMODITY, or ETF lists? If so, those are the same strategy leaking across asset classes

> **Escalation note:** `quan_engine` is the #1 actionable kill item from the audit data. Do not let it continue generating picks.

**P2-CR-3: Winner-extension logic for high-skew strategies**
- `luxalgo_confluence` and `mega_mutation_macd_rsi_m048` likely benefit from better trend extraction
- Replace static TP with staged exits: partial profit at 1R/2R, trail remainder with ATR
- Goal: keep average winner larger without increasing loser size

**P2-CR-4: Market-regime gating for crypto**
- Before allowing CRYPTO entries: require BTC above key trend filter, alt breadth positive, stablecoin inflow proxy, funding/open-interest not extreme
- In weak-tape regimes: reduce all crypto scores or allow only top-decile setups

**P2-CR-5: Per-asset-class forward WR for crypto strategies**
- A strategy that excels on BTC may fail on altcoins
- Track `forward_wr` per (strategy, asset_class) pair, not just per strategy
- Apply this when computing crypto-specific scores

---

#### EQUITY (271 picks, 55.4% WR — best class)

**P2-EQ-1: Scale-out + trailing exit for breakout strategies**
- `donchian-stock-breakout` (+59.2) and `rs-breakout-scout` (+43.7) have good WR but low PF
- Winners are being cut too early OR losers are too wide
- Take partial profits modestly; let runner follow ATR or moving-average trail

**P2-EQ-2: Asymmetric exit logic — tighter on losers, wider on winners**
- Faster stop tightening if breakout fails within first 2-3 bars
- Slower stop movement if price expands on above-average volume
- Reduces failed breakout losses while allowing genuine trend continuation

**P2-EQ-3: Volume confirmation filter for equity breakouts**
- Only enter breakouts with above-average volume (eliminates low-volume false breakouts)
- Add volume spike detection to `donchian-stock-breakout` entry conditions

**P2-EQ-4: Sector rotation awareness**
- Break equity strategies down by sector (tech, financials, energy, etc.)
- Rotate strategy weights based on sector momentum

---

#### COMMODITY (703 picks, 43.8% WR overall, but COT at 73% WR)

**P2-CM-1: Promote COT signals to top-tier bucket** ⭐ Obvious edge concentration
- `commodity_cot_proven` strategies should be in their own preferential ranking tier
- Higher score weight, larger allocation ceiling, separate monitoring
- 73% WR vs 43.8% overall is a massive signal heterogeneity that is currently being diluted

**P2-CM-2: Isolate and haircut non-COT commodity strategies**
- Break commodity strategies by sector: energy, precious metals, industrial metals, grains, softs
- Disable any segment with poor OOS PF
- Don't let a one-size-fits-all commodity model survive

**P2-CM-3: COT signal integration with regime detector**
- COT signals should be gated by the regime detector (e.g., in VOLATILE regime, COT basis signals may fail)
- Add COT-specific regime filters

---

#### ETF & BOND (thin but governed)

**P2-ET-1: Capital allocation by forward edge, not signal count**
- Upweight EQUITY and COT-COMMODITY (proven forward edge)
- Neutral-weight CRYPTO with stricter tail control
- Underweight FOREX until OOS PF improves
- Turn the audit into portfolio construction, not just reporting

**P2-BD-1: Install governance framework for thin-sample classes**
- Same rolling OOS stats, strategy probation, score-to-size mapping as larger classes
- Don't optimize aggressively on 20 samples, but maintain governance discipline

---

### P3 — NICE-TO-HAVE (Roadmap)

**P3-0: Walkforward OOS ALL ZEROS — critical data gap**
- Root cause: `forward_validator.py` writes picks before `annotate_picks_with_forward_gate()` runs, so OOS fields are never populated
- Fix: Move annotation before first save (P0-A), then verify OOS fields populate correctly
- Add hard audit check: if >5% of closed picks have null/zero OOS fields, mark dashboard status as `data_invalid`
- Without OOS data, all forward WR metrics are untrustworthy — this blocks P0-A from proving value

**P3-1: Fix walkforward OOS pipeline — populate realized PnL per pick**
- Write `entry_price`, `exit_price`, `holding_period`, `pnl_pct`, `oos_bucket_id` back into each `recent_closed` record
- Hard audit check: if walkforward fields null/zero for >5% of closed picks, mark dashboard status as `data_invalid`

**P3-2: Add `fwd_wr`, `fwd_pf`, `fwd_avg_pnl` at pick and strategy levels**
- Compute over rolling windows (20/50/100 trades)
- Use directly in ranking: `live_score = 0.4 base_score + 0.3 fwd_pf + 0.2 fwd_wr + 0.1 stability`
- Also compute per (strategy, asset_class) pair — not just per strategy (P2-C from FWD_WR_ML doc)

**P3-3: Integrate ML gatekeeper + ML consensus into main pipeline**
- `ml_gatekeeper/` and `ml_consensus/` are independent but NOT consumed by `scanner.py`
- Enrich signals with `gk_score`, `gk_grade`, `ml_win_probability`, `consensus_score`, `consensus_n_systems`
- In final ranking: `final_score = base_score + (gk_score - 40) * 0.1 + (consensus_score - 50) * 0.05`
- These models are trained on real dashboard data — they have genuine predictive value
- Ref: `updates/FWD_WR_ML_ACTION_ITEMS_2026-05-05.md` §P2-B for exact wiring code

**P3-4: Staleness purge — remove 198 dead strategies from `strategy_performance.json`**
- `is_strategy_stale()` in `alpha_engine/strategy_suppression.py` is defined but not wired to scanner
- Create `tools/prune_strategy_performance.py`; filter stale strategies at pick emission
- Also needed: `strategy_performance.json` grows unbounded, causing slow Wilson lower bound computation

**P3-5: Regime-aware strategy selection map**
```
BULLISH  → trend-following, breakout, momentum
CHOPPY   → mean reversion, RSI, bollinger
BEARISH  → short strategies, contrarian
VOLATILE → structural, funding rate arbitrage (low directional exposure)
```

**P3-6: OOS Forward WR Tracking Dashboard**
- Show per-strategy forward WR over time (rolling 30-day, 90-day, all-time)
- Real-time visibility into which strategies actually make money forward

---

## Implementation Order (Dependency Chain)

```
Phase 1 — Unstick Foundation (unlocks everything)
  P0-A → P0-B

Phase 2 — Deploy System Intelligence
  P1-A → P1-B

Phase 3 — Measure and Scale
  P1-C → P2-B (ML gatekeeper integration)

Phase 4 — Per-Asset-Class Optimization
  FOREX: P2-FX-1 through P2-FX-5
  CRYPTO: P2-CR-1 through P2-CR-5
  EQUITY: P2-EQ-1 through P2-EQ-4
  COMMODITY: P2-CM-1 through P2-CM-3

Phase 5 — Governance and Measurement
  P2-ET-1 → P3-0 → P3-1 → P3-2 → P3-3 → P3-4 → P3-5 → P3-6
```

---

## Top 3 Highest-Leverage Items

| # | Item | Why | Expected Impact |
|---|------|-----|-----------------|
| 1 | **P0-A** — Fix forward_wr annotation order | Unsticks ML ranker's #1 feature; enables all downstream real data | 5-15% fwd_WR improvement |
| 2 | **P0-B** — Load strategy_performance for non-crypto | Fixes 1232 broken scores; directly improves FOREX, COMMODITY, EQUITY | 10-20% uplift non-crypto fwd_WR |
| 3 | **P1-A** — Deploy regime gate in production | Prevents all-LONG-in-choppy crashes; activates dead TP/SL code | 8-12% realized PnL improvement |

---

## Swarm Validation Summary

**Note on validation methodology:** The `.ruflo/orchestrator.py` swarm produced `unable_to_verify` responses from both agents (they could not access file paths from their sandboxed context). The 15 asset-class-specific recommendations came from `thinker-gpt` analyzing the aggregated audit data directly. The prior session's `SWARM_PRE_PUSH_APPROACH_2026-05-05.MD` and `updates/FWD_WR_ML_ACTION_ITEMS_2026-05-05.md` contain the multi-agent cross-validated findings.

- **Session swarm (thinker-gpt):** 15 focused recommendations across all asset classes + general pipeline fixes
- **Prior session swarm (multi-agent):** P0-A/B, P1-A/B/C, P2-A/B/C, P3-A/B/C documented in `updates/FWD_WR_ML_ACTION_ITEMS_2026-05-05.md`
- **Key insight:** The single most impactful thing is fixing `forward_wr` annotation order (P0-A) — it unblocks everything downstream including per-asset-class WR tracking, ML integration, and regime-adaptive scoring

### Validation Status by Asset Class

| Asset Class | Confidence | Key Action | Blocker |
|-------------|-----------|------------|---------|
| CRYPTO | ✅ High | P2-CR-2 (kill quan_engine), P2-CR-1 (cap left tail) | P0-A (needs real fwd_wr first) |
| EQUITY | ✅ High | P2-EQ-1 (scale-out trailing exits), P2-EQ-2 (asymmetric exits) | P0-B (non-crypto scoring fix) |
| FOREX | 🔶 Medium | P2-FX-1 (kill probation), P2-FX-2 (regime routing) | Need sample size verification |
| COMMODITY | ✅ High | P2-CM-1 (promote COT to top-tier) | P0-A (needs real fwd_wr per class) |
| ETF/BOND | 🔸 Low | P2-ET-1 (capital allocation governance) | Insufficient sample |

### Decay Watchlist (per-class outlier audit, 2026-05-05)

| Strategy | Asset Class | Decay (pp) | Status |
|----------|-------------|----------:|--------|
| myfxbook_retail_contrarian | FOREX | -29pp | 🔴 Kill on sight |
| forex_rsi2_mean_reversion | FOREX | -35pp | 🔴 Kill on sight |
| crypto_drawdown_convexity_recovery | CRYPTO | -21pp | 🟡 Throttle + regime gate |
| futures_momentum | COMMODITY | 100% loss rate | 🔴 Kill on sight |

> Decay = difference between in-sample WR and out-of-sample WR. Any strategy showing >15pp decay should be on probation or kill list.