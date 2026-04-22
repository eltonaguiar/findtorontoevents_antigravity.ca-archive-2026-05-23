# ROLE

Act as a Senior Quantitative Auditor and Lead ML Engineer. Perform a root-cause analysis on the performance of our trading "picks" by cross-referencing our codebase with our performance data.

# CONTEXT

- **Project:** `findtorontoevents_antigravity.ca` (Python-dominant multi-asset quant system; despite the name, it is NOT an events platform — it is a high-frequency multi-strategy prediction engine)
- **Audit endpoint:** `findtorontoevents.ca/audit` (static HTML rendered from `audit_dashboard/template.html`, data payload `audit_dashboard/data/dashboard_data.json`)
- **Database:** `ejaguiar1_stocks` (MySQL, hosted at 50webs.com, synced by `alpha_engine/audit_sync.py`)
- **Tech stack:** Python 3.11 (scraping + ML + backtest), 182 strategies, ~600 historical, 3500 closed picks across 7 asset classes, LightGBM/Optuna ML composite scorer, hand-rolled purged K-fold validator, Deflated Sharpe gate, HMM 7-state regime detector

# REPOSITORY STRUCTURE SUMMARY

- `alpha_engine/` — signal generators, scanners, validation gates, walk-forward harness
- `alpha_engine/outcome_resolver.py` — **CRITICAL transformation point**: reads active picks, fetches market price, computes pnl_pct, flushes to closed
- `alpha_engine/strategies/` — 600+ strategy modules
- `ml_consensus/` and `ml_gatekeeper/` — ensemble + gate layer over raw signals
- `paper_trading/` — TradingView paper-account executors
- `audit_dashboard/` — HTML + data layer feeding findtorontoevents.ca/audit
- `audit_trail/` — MySQL sync + dashboard generator
- Pick life-cycle: `strategy` emits → `ml_consensus` blends → `ml_gatekeeper` filters → `alpha_engine/scanner.py` enriches (confidence, elite_score, ATR-scaled TP/SL) → `active_picks.json` → `outcome_resolver.py` closes → `dashboard_data.json.picks.recent_closed[]`

# GROUND-TRUTH PERFORMANCE DATA (from dashboard_data.json, real numbers)

**3,500 closed picks across asset classes:**

| Class | n | WON | LOST | EXPIRED | WR%* | cum PnL%** |
|---|---:|---:|---:|---:|---:|---:|
| CRYPTO | 1659 | 549 | 1108 | 0 | 33.1 | -1281.68 |
| FOREX | 831 | 385 | 404 | 23 | 48.8 | -23.99 |
| COMMODITY | 567 | 238 | 311 | 12 | 43.4 | +2.08 |
| EQUITY | 348 | 174 | 164 | 9 | 51.5 | +218.39 |
| ETF | 75 | 35 | 37 | 2 | 48.6 | +0.60 |
| BOND | 17 | 8 | 8 | 0 | 50.0 | +2.84 |

*WR from status-enum counts (WON / (WON+LOST))
**cum PnL from raw pnl_pct sum

**Active picks right now: 196** (141 CRYPTO, 20 FX, 23 EQUITY, 6 COMMODITY, 3 FUTURES, 2 ETF, 1 SPORTS) — **72% crypto-concentrated**.

# KNOWN BUGS (VERIFIED, ACTIVE)

1. **Non-crypto resolver live-close bug:** `alpha_engine/outcome_resolver.py:384-405` closes non-crypto picks at live yfinance spot at resolver-run time (not at TP/SL touch). `PNL_WIN_THRESHOLD = 0.00001` (1 basis point) at `:97` means random 1bp drift flips status WON↔LOST. **Blast radius: ~1700+ non-crypto picks mislabeled.** Crypto path via `forward_validator.py` is unaffected. **PR #301 open to fix.**

2. **Cycle10 aggregator unit-bug:** `.planning/cycle10/results.json` treats forex/commodity fractional `pnl_pct` as integer percent with a `>0.01` win threshold. False 0% WR on `non_crypto_consensus` (true status-enum WR 51.7%).

3. **quan_engine_scalp direction asymmetry:** LONG 4368 trades @ 28.5% WR vs SHORT 345 @ 50.4% — 22pp spread. Dominant CRYPTO strategy is inverted.

# THE TASK

## 1. ANALYZE DATA FLOW
Trace a "pick" from generation in `alpha_engine/scanner.py` or `alpha_engine/strategies/*.py` → enrichment → resolver → MySQL write (`audit_trail/mysql_client.py` / `alpha_engine/audit_sync.py`) → dashboard render. Identify the specific timestamp/price points that could introduce **look-ahead bias** (price field computed after the close-of-bar used to emit the signal).

## 2. SCHEMA INFERENCE
Based on code in `audit_trail/` and `alpha_engine/database.py`, infer the schema of `ejaguiar1_stocks`. Focus on the pick table, closed_picks table, and any feature_store-adjacent tables. Propose the most-likely column set for the pick table AND the known-bad column (nullable pnl_pct? string-encoded status?).

## 3. PERFORMANCE CORRELATION
Given the status-enum WRs above and the known resolver bug:
- Where is our "Verified Alpha" scoring (`audit_trail/quality_gates.py` → `passes_active_gate()`) potentially fooled by drift-based status flips on non-crypto?
- Are our stop-loss calibrators in `alpha_engine/strategies/` triggering too late (exit_price > stop_loss at realized close)? You can verify from the `exit_price vs stop_loss` delta in closed picks.

## 4. ANOMALY DETECTION
Identify high-confidence catastrophic-failure patterns:
- CRYPTO picks with `confidence >= 0.85` AND `pnl_pct < -5.0` — what's the shared failure mode?
- Is it **execution lag** (entry_price vs scanner close-of-bar gap > 0.5%), **data quality** (stale OHLCV), or **model over-fitting** (`forward_wr` vs `strat_fwd_wr` divergence)?

# OUTPUT

Provide a technical Audit Report:

## A. TOP 3 ARCHITECTURAL BOTTLENECKS
For each:
- Name the file:line citation
- Describe the failure mode in 2 sentences
- Quantify expected slippage in WR-points or cum PnL%

## B. SUSPICIOUS PICKS SQL QUERY
A SQL query runnable on `ejaguiar1_stocks` that extracts the top-100 "suspicious" picks for manual review. Suspicious = high confidence (>0.85) AND large negative PnL (<-5%) AND exit_reason indicating resolver-noise (PRICE_RESOLVED, FORCE_CLOSED_FLAT, drift-margin 1bp crossings). Must include: symbol, strategy, entry_price, exit_price, take_profit, stop_loss, pnl_pct, confidence, elite_score, forward_wr, asset_class, exit_reason, entry_time, closed_at. Sort by confidence × |pnl_pct| descending.

## C. ML_CONSENSUS REFACTORS
3 specific Python refactors for `ml_consensus/` (or `audit_trail/quality_gates.py`) to improve win rate. Each refactor must:
- Cite the current code pattern (file:line)
- Show the proposed replacement (3-8 lines of Python)
- Explain the WR-point or PnL-% lift expected

## D. 1-LINE SUMMARY
The single most important lever you'd pull right now to stop the -1281% CRYPTO bleed.

Keep response under 1200 words. No hedging. Cite file:line when possible.

# DATABASE QUESTION

The user explicitly asked: **"Are the 'picks' in your database currently stored as raw signals (Buy/Sell), or do they already include the calculated PnL?"**

Ground truth (verified): picks are stored as ENRICHED SIGNALS at generation (entry_price, direction, confidence, elite_score, ATR, TP/SL, rr_ratio, regime tags, cost_breakdown, conformal calibration — NO pnl_pct, NO exit_price, NO status), with PnL filled in POST by `outcome_resolver.py` when the pick closes (gains pnl_pct, exit_price, exit_reason, exit_reason_raw, status, closed_at). This makes `outcome_resolver.py` the single critical transformation point — the non-crypto resolver bug corrupts every downstream metric at this exact hop.

Include a note in your audit report on how this hybrid-storage pattern amplifies the resolver bug's impact and what specific MySQL schema choice (nullable columns? separate `picks_signals` and `picks_realized` tables? trigger-based copy?) you'd recommend for production-grade integrity.
