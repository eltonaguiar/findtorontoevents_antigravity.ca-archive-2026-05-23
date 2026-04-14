# Asset Class Rehab — Recon Findings (Workstreams A.2 + B.1)

**Date:** 2026-04-14
**Plan:** [docs/ASSET_CLASS_REHAB_PLAN_2026-04-14.md](ASSET_CLASS_REHAB_PLAN_2026-04-14.md) §6, Session 1
**Scope:** Pre-work A.2 (identify real bar provider + existing backtest helpers for reuse) + Workstream B.1 (diagnose ETF/FUTURES/BOND n-starvation)

---

## A.2 — Real bar provider (for reuse in Workstream A.1)

### Primary loader — multi-asset

**[`alpha_engine/scanner.py`](../alpha_engine/scanner.py) uses `yfinance` as the per-symbol OHLCV provider** for all non-crypto asset classes, with a crypto fallback chain.

- [`scanner.py:1280` `fetch_market_data(symbols, period, interval)`](../alpha_engine/scanner.py#L1280) is the production entry point.
- Uses `yfinance.download()` with retries + exponential backoff ([`scanner.py:1246` `_download_with_retries`](../alpha_engine/scanner.py#L1246)).
- For crypto symbols still missing after yfinance, falls back to Binance mirrors → CoinGecko → KuCoin → CryptoCompare ([`scanner.py:1301-1373`](../alpha_engine/scanner.py#L1301-L1373)) — already matches the API-failover rule in [`.claude/memory/feedback_api_failover.md`](../.claude/memory/feedback_api_failover.md).
- Binance funding rates via `BINANCE_FUTURES_BASE` + `BINANCE_FUTURES_FALLBACK_URLS` ([`scanner.py:1424-1439`](../alpha_engine/scanner.py#L1424-L1439)).

### Reusable helpers already in the repo

Per plan §A.2 ("reuse, do not rewrite"), the following are ready to be imported instead of duplicated in Workstream A:

| Helper | Purpose | Reuse in A.1 |
|---|---|---|
| [`alpha_engine/battle_test.py:50` `fetch_historical_data(symbols, period="1y")`](../alpha_engine/battle_test.py#L50) | yfinance multi-symbol 1d OHLCV loader with per-symbol retry, returns `dict[symbol, DataFrame]` | **Yes** — this is the single cleanest real-bar loader. Default period `1y`, interval `1d`, handles both single-symbol and multi-symbol frames. |
| [`alpha_engine/battle_test.py:83` `simulate_pick(entry, tp, sl, signal_type, category, future_data, max_hold)`](../alpha_engine/battle_test.py#L83) | Per-pick forward simulator that walks future bars, detects TP/SL hits, records MFE/MAE | **Yes** — when the MIMO strategies emit `(entry, tp, sl, direction)` signals, this is the replay engine. |
| [`baby_strategies/backtest_framework_runner_v2.py:94` `run_backtest(strategy, strategy_name, data)`](../baby_strategies/backtest_framework_runner_v2.py#L94) | `BacktestEngine` wrapper with commission/slippage/position-sizing config | **Conditional reuse** — it takes `data` as a parameter so it can run on real bars. But the file also contains a synthetic OHLCV generator starting around [`backtest_framework_runner_v2.py:80`](../baby_strategies/backtest_framework_runner_v2.py#L80) (`np.random.normal` + `np.random.lognormal`). If reused, **call only `run_backtest()` directly with a real `data` dict** — never invoke the synthetic helper that's also in the file. Plan §A.3 lint check for `np.random.seed` / synthetic close columns should scan the new harness, not the v2 runner. |

### MIMO strategies (the 7 targets)

All 7 present under [`mimo_strategies/`](../mimo_strategies/):

```
mimo_strategies/bond_seasonal_regime.py
mimo_strategies/commodity_keltner_cci_reversion.py
mimo_strategies/equity_volume_momentum_breakout.py
mimo_strategies/etf_vwap_mean_reversion.py
mimo_strategies/forex_session_carry_momentum.py
mimo_strategies/futures_mean_reversion_rsi_bb.py
mimo_strategies/futures_trend_dual_ema.py
```

Each file carries its own config dataclass with a `symbols` list — e.g. [`forex_session_carry_momentum.py:34-37`](../mimo_strategies/forex_session_carry_momentum.py#L34-L37) ships `["EURUSD=X","GBPUSD=X","USDJPY=X","AUDUSD=X","USDCAD=X","NZDUSD=X","EURGBP=X","EURJPY=X"]`. These symbol lists are the authoritative per-strategy universe for the real-bar harness; no need to wire them through `alpha_engine/config.py`.

### Recommended A.1 composition

```
scripts/backtest_mimo_on_real_bars.py
    ├── imports alpha_engine.battle_test.fetch_historical_data       (real bar loader)
    ├── imports alpha_engine.battle_test.simulate_pick               (per-trade TP/SL replay)
    ├── imports each mimo_strategies/<name>.py                       (signal generators, unmodified)
    ├── bootstraps 1k resamples for PF/WR CI (not 10k per plan §A.1.4)
    ├── fails loudly on n<30 per plan §A.1.7
    └── writes mimo_strategies/backtest_results.json
```

The harness does not need any new network code, synthetic-data code, or bar-caching code — the existing helpers cover all of it.

---

## B.1 — ETF / FUTURES / BOND n-starvation diagnosis

### Raw counts (source: [`audit_dashboard/data/dashboard_data.json`](../audit_dashboard/data/dashboard_data.json) → `picks.recent_closed`, n=3500 overall)

| Asset | n | Plan §1 baseline | Match |
|---|---|---|---|
| CRYPTO | 1,819 | large | ✅ |
| FOREX | 711 | n=466 filtered | ✅ (broader window here) |
| EQUITY | 617 | n=119 filtered | ✅ |
| COMMODITY | 309 | n=273 | ✅ |
| ETF | **19** | n=19 | ✅ exact |
| FUTURES | **17** | n=17 | ✅ exact |
| BOND | **8** | n=8 | ✅ exact |

The plan's baseline numbers are accurate.

### Source / strategy / symbol breakdown

**ETF (n=19):**
- **Sources (4):** `multi_asset_scanner` (8), `multi_asset_institutional` (6), `alpha_engine_fast` (4), `institutional_picks_engine` (1)
- **Strategies:** `vix_reversal` (6), `extreme_oversold_bounce` (5), `proven_vwap_mean_reversion` (4), `ema_stack_momentum` (2), `sector_rotation` (1), `hyperopt_connors_rsi2` (1)
- **Symbols:** XLF, HYG, IWM, TLT, GLD, XLK, SPY, XLV — reasonable diversification across 8 tickers
- **⚠ Critical:** 11 of 19 picks (58%) come from `vix_reversal` + `extreme_oversold_bounce`, **both already blocked by [`audit_trail/quality_gates.py:900-901 BLOCKED_STRATEGIES`](../audit_trail/quality_gates.py#L900-L901)** for ETF. The non-blocked book is effectively **8 picks across 4 strategies** over the recent_closed window. Universe is not the problem.

**FUTURES (n=17):**
- **Sources (2):** `multi_asset_scanner` (16), `multi_asset_institutional` (1) — monoculture
- **Strategies:** `connors_rsi2` (5), `vix_reversal` (4, blocked), `mean_reversion_bollinger` (2), `ema_stack_momentum` (2), `extreme_oversold_bounce` (2, blocked)
- **Symbols:** ZN=F (5), CL=F (4), SI=F (3), GC=F (3), HG=F (2) — 5 tickers
- **⚠ Critical:** [`audit_trail/quality_gates.py:729 BLOCKED_ASSET_CLASSES = {"FUTURES"}`](../audit_trail/quality_gates.py#L729) hard-blocks the entire class with a -60 score penalty. The 17 picks in `recent_closed` are historical residuals from before the block. New FUTURES picks are effectively extinct in the live pipeline. Plan §B.1 answer: **the scanner is emitting some, but the quality gate is the dominant suppressor.**

**BOND (n=8):**
- **Source:** `multi_asset_copytrader` (8) — **single source**
- **Strategy:** `futures_momentum` (8) — **single strategy**
- **Symbol:** ZN=F (8) — **single ticker**
- **Critical:** BOND is a degenerate sample — 1 source × 1 strategy × 1 symbol. This is not a BOND book; it is 8 observations of one thing. No amount of strategy design fixes this; the answer is source diversity (`multi_asset_scanner`, `cta_replicator`, `institutional_picks_engine`) and symbol diversity (TLT, IEF, SHY at minimum per plan §8.2). The expanded universe from commit [`bf00eaa825 feat(config): expand symbol universes + add BOND_SYMBOLS`](../alpha_engine/config.py) is in place — the issue is that nothing is pulling from it.

**COMMODITY (n=309) — for context:**
- **Sources (5):** `multi_asset_copytrader` (271), `cta_replicator` (28), `multi_asset_scanner` (6), `multi_asset_cot` (2), `alpha_engine_fast` (2)
- **Strategies (6+):** `futures_momentum` (269), `cta_cross_asset_tsmom` (23), `cta_golden_cross_200` (4), plus 3 more
- **Symbols:** SI=F (92), GC=F (76), HG=F (60), PL=F (54), + 4 more
- **Verdict:** COMMODITY sample is **healthy**. PF 1.28 per plan §1 is a strategy-edge problem, not an n-starvation problem. Plan §1 labels it "Candidate for new setups" — I agree, this is the right framing. Do not lump COMMODITY into the ETF/FUTURES/BOND rehab; its blocker is different.

### B.1 → B.2 recommendation refinement

Plan §B.2 proposes universe expansion for ETF/FUTURES/BOND. Based on this diagnosis, the corrective actions per class should be:

| Class | Real blocker | Recommended action |
|---|---|---|
| **ETF** | Scanner emits, but 58% of historical picks come from already-blocked strategies. The universe (SPY, QQQ, IWM, sector XLx) is already live. | **Skip universe expansion.** Instead: (a) add more ETF-appropriate strategies to the scanner (e.g. trend-following on sector rotation, VWAP reversion on SPY/QQQ), and (b) audit whether the quality-gate blocks on `vix_reversal`/`extreme_oversold_bounce` should be scoped to crypto only, not ETF. |
| **FUTURES** | `BLOCKED_ASSET_CLASSES = {"FUTURES"}` + -60 score penalty. Only one source (`multi_asset_scanner`) emits. | **Proposal (for user review):** lift the hard block in a gated way — allow FUTURES picks through with `SMART_PICKS_MIN_SCORE_FUTURES = 60` already in place, but also require the compound filter (trust≥3, score≥50) at dispatch time. That re-opens the faucet without unleashing the historical drain. Do not silently remove the block; document as a `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md`-style proposal. |
| **BOND** | Monoculture (1 source × 1 strategy × 1 symbol). Universe (TLT/IEF/SHY/LQD/HYG/ZB/ZN) is already in config. | **Add source diversity, not symbols.** Wire `bond_seasonal_regime` (MIMO) into the scanner as a second BOND source. Verify `multi_asset_scanner` and `institutional_picks_engine` actually scan bond symbols (not just watch the copytrader feed). |
| **COMMODITY** | Sample is fine; edge is marginal (PF 1.28). | Out of scope for B.1/B.2. Candidate for new strategy development under §A.4 promotion gate. |

---

## Workstream C — ALREADY DONE

[`docs/BABY_PIPELINE_STATUS.md`](BABY_PIPELINE_STATUS.md) header reads:

> **Generated from ground truth `.meta.json` files at: 2026-04-14 11:49:55 UTC**

It lists every `baby_strategies/*.py` file, marks them all `Pre-Production` with `Wired Live: No`, and shows `Asset Class: UNKNOWN` wherever the meta file lacks an asset_class field (which is every strategy — honest). The fabricated version was already replaced before this recon started. Workstream C can be ticked off the §6 execution order. The remaining nit: populate `asset_class` fields in the `baby_strategies/*.meta.json` files so future regenerations show something more informative than `UNKNOWN`. That is additive and low-priority.

---

## Ready for next session

**Workstream A.1** can now begin. The harness has:
- ✅ Bar loader chosen and verified (battle_test.fetch_historical_data)
- ✅ Per-pick replay chosen and verified (battle_test.simulate_pick)
- ✅ 7 MIMO strategies located and their per-strategy symbol lists confirmed
- ✅ Quality-gate landscape understood (what blocks, where, why)
- ✅ Promotion gate thresholds defined in plan §A.4

**Workstream B.2** is refined from "expand universes" to "diversify sources/strategies per class, gated block-lift for FUTURES." B.2 execution is conditional on B.1 acceptance of this refined framing.

**Workstream D** reply is drafted in plan §5. Holding until Workstream A has its first real-data result to cite — exactly as §6 specifies.

## Not touched this session
- No code changes to scanner, config, quality_gates, or any MIMO strategy.
- No network fetches (yfinance/Binance/etc.).
- No changes to live HTML / dashboard files.
- No strategy blocks added or removed.
