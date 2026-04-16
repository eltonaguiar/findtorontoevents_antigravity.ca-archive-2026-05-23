# Non-Crypto Active Picks / FX + Equity Diagnosis

Date: 2026-04-16

## Scope

This is a diagnosis only. No code fixes were applied.

I based this on committed/live-relevant code plus current local data artifacts:

- `audit_trail/dashboard_generator.py`
- `audit_trail/quality_gates.py`
- `alpha_engine/production_scanner.py`
- `alpha_engine/asset_class.py`
- `audit_dashboard/data/dashboard_data.json`
- `multi_asset/data/active_picks.json`
- `alpha_engine/data/active_picks.json`
- `alpha_engine/data/core_whitelist.json`
- `KIMI_CLAW_RESEARCH_FEB162026/data/active_picks.json`
- `crypto_ml_edge/data/active_picks.json`

I did not run `check_active_picks.py`, `alpha_engine/smart_picks_engine.py`, or regenerate `audit_dashboard/index.html`.

## Diagnosis

### 1. Missing non-crypto active picks are caused by multiple suppression layers, not one bug

- The main scanner is still effectively crypto-only for most non-crypto classes in committed code. `alpha_engine/production_scanner.py:2060-2066` hard-blocks `equity`, `stock`, `etf`, `commodity`, `futures`, and `bond`.
- The dashboard's `active_raw` feed is not a true raw upstream snapshot. In `audit_trail/dashboard_generator.py:7173-7198`, the global kill list is applied before the `active_raw` snapshot is taken. The snapshot itself happens later at `12527-12554`.
- The published dashboard artifact confirms starvation before the UI layer. In `audit_dashboard/data/dashboard_data.json`, `picks.active_raw` contains `CRYPTO 117 / EQUITY 24 / FOREX 19 / SPORTS 6 / COMMODITY 0 / FUTURES 0 / ETF 0 / BOND 0`.
- The payload is internally inconsistent: `summary.total_active_picks = 51`, `summary.quality_stats.active_after_gates = 51`, but `len(picks.active) = 44`. Even the headline counts are stale after later filters.

### 2. Commodities and futures do exist upstream, but most are removed before publication

- `multi_asset/data/active_picks.json` currently contains `16` special non-crypto contract rows: `12 COMMODITY` and `4 FUTURES`.
- Of those `16`, `12` are on strategies already in the global kill list in `alpha_engine/data/core_whitelist.json`:
- `cot_positioning` = 4 rows
- `cta_commodity_momentum_term` = 4 rows
- `futures_bb_mean_reversion` = 2 rows
- `futures_momentum` = 2 rows
- Only `4` special rows are not kill-listed in that feeder: `cftc_cot_commercial_signal` (2) and `cta_cross_asset_tsmom` (2).
- Futures are also being bucket-starved by classification. In `audit_trail/dashboard_generator.py:3049-3156`, `=F` contracts with commodity roots or `cta/cot/commodity` hints are normalized to `COMMODITY`, not `FUTURES`. That means even valid futures contracts often never reach the `FUTURES` bucket.
- Net effect: the futures book is hit twice. First by kill-list removal, then by commodity re-bucketing.

### 3. ETF and bond feeders are malformed or mislabeled before they reach the dashboard

- `_extract_picks()` does load `activePicks` feeds (`audit_trail/dashboard_generator.py:5960-6016`), so the KIMI research feeder is not being skipped outright.
- `KIMI_CLAW_RESEARCH_FEB162026/data/active_picks.json` contains ETF/bond-ETF names including `BND`, but the feed labels them as `category: "stock"`.
- `_derive_asset_class()` trusts raw asset/category hints before symbol-set matching (`audit_trail/dashboard_generator.py:2948-3003`, `3060-3076`). Because `stock` maps to `EQUITY`, a bond ETF like `BND` is classified as `EQUITY` instead of `BOND`.
- I also found ETF-like rows entering other feeders with crypto labeling. Example: `crypto_ml_edge/data/active_picks.json` includes `SLV` with `asset_class: "Crypto"`.
- Result: ETF/bond ideas are not absent only because of lack of generation. Some exist, but arrive with metadata that routes them into the wrong asset class before gating even starts.
- Bond starvation is worst because there are almost no correctly formed active bond rows. I found bond-like source ideas, but not a healthy live feeder that emits them as `asset_class=BOND`.

### 4. Forex low PF is mostly a data-integrity problem, not a pure edge problem

- Current closed FOREX ledger from `audit_dashboard/data/dashboard_data.json`: `n=766`, `WR=51.4%`, `PF=0.034`, total PnL `-7015.03%`.
- That PF is being destroyed by a tiny set of impossible rows:
- `5` forex rows have `|pnl_pct| > 20` while actual price move from `entry_price` to `exit_price` is under `1%`.
- Those 5 rows sum to `-4855.22%` PnL by themselves.
- They are concentrated in `GBPJPY=X` and `AUDJPY=X`, mostly from `multi_asset_copytrader` / `forex_copy_trader`.
- Examples:
- `GBPJPY=X`, `ig_contrarian_sentiment`, `SHORT`, `entry 215.557007 -> exit 215.85600281`, recorded `pnl_pct = -2305.1539`
- `GBPJPY=X`, `ig_contrarian_sentiment`, `SHORT`, `entry 215.798996 -> exit 215.83399963`, recorded `pnl_pct = -2304.9188`
- `AUDJPY=X`, `myfxbook_retail_contrarian`, `SHORT`, `entry 114.035004 -> exit 114.08899689`, recorded `pnl_pct = -81.7331`
- When I restrict forex to `|pnl_pct| <= 10`, PF jumps from `0.034` to `2.068`, with total PnL turning positive at `+25.85%`.
- When I exclude only `GBPJPY=X` and `AUDJPY=X`, PF jumps to `11.757`, with total PnL `+223.22%`.
- When I exclude `multi_asset_copytrader` and `forex_copy_trader`, PF jumps to `12.654`, with total PnL `+113.36%`.
- Conclusion: the current forex headline PF is not trustworthy. It is dominated by resolver/PnL math corruption on a few JPY rows.

### 5. Equity/stocks low PF is mostly real strategy toxicity, with some classification contamination

- Current closed EQUITY ledger from `audit_dashboard/data/dashboard_data.json`: `n=725`, `WR=40.4%`, `PF=0.834`, total PnL `-276.44%`.
- The largest negative strategies are real drains:
- `goldmine_2x_consensus`: `n=20`, `PnL -110.13%`, `PF 0.174`
- `Value + Quality`: `n=56`, `PnL -110.09%`, `PF 0.591`
- `Earnings Drift`: `n=17`, `PnL -64.40%`, `PF 0.204`
- `Dividend Aristocrats`: `n=8`, `PnL -49.62%`, `PF 0.000`
- `Consecutive Beats`: `n=40`, `PnL -39.57%`, `PF 0.738`
- `ML Ranker`: `n=30`, `PnL -32.14%`, `PF 0.596`
- `202` of the `725` closed equity rows are on strategies already named in `BLOCKED_STRATEGIES` / `BLOCKED_ASSET_STRATEGY_PAIRS` in `audit_trail/quality_gates.py`, and they sum to `-288.14%` PnL.
- The largest toxic symbols are tightly concentrated:
- `CRM`: `n=16`, `PnL -108.34%`, `PF 0.030`
- `ADBE`: `n=18`, `PnL -73.79%`, `PF 0.081`
- `NKE`: `n=8`, `PnL -66.78%`, `PF 0.000`
- `ACN`: `n=11`, `PnL -48.31%`, `PF 0.110`
- `PG`: `n=7`, `PnL -40.08%`, `PF 0.000`
- `HD`: `n=9`, `PnL -29.79%`, `PF 0.006`
- Excluding those six symbols alone lifts equity PF from `0.834` to `1.071` and turns total PnL positive at `+90.65%`.
- Excluding the worst strategy set lifts equity PF to `1.195` and total PnL to `+162.02%`.
- That means the stock problem is not “all equities are bad.” It is a concentrated bad-strategy / bad-symbol-selection problem.

### 6. Equity metrics are also being contaminated by non-equity rows

- I found `83` rows currently counted as `EQUITY` that are really ETFs, bond ETFs, futures, or crypto proxies.
- Frequent examples: `QQQ`, `XLE`, `SPY`, `IWM`, `GLD`, `TLT`, `BCH-USD`, `GC=F`.
- This contamination is not the main reason equity PF is negative, but it makes the stock scorecard noisier and harder to trust.
- The root cause is the same metadata problem as the ETF/bond starvation issue: raw feeder categories are often wrong, and `_derive_asset_class()` trusts them early.

## Suggested Plan To Fix

### Priority 1: Fix measurement before changing strategy policy

- Add a resolver sanity check for forex rows: if `pnl_pct` is impossible relative to `(entry_price, exit_price, direction)`, quarantine or recompute it before it enters the closed ledger.
- Rebuild forex WR/PF from a clean ledger before making any keep/kill decisions on forex strategies.
- Add explicit tests for JPY pairs, especially `GBPJPY=X` and `AUDJPY=X`.

### Priority 2: Unblock asset-class transport end-to-end

- Remove the crypto-only non-crypto hard block from the committed scanner path in `alpha_engine/production_scanner.py`.
- Separate commodity futures from index/rate futures intentionally instead of relying on generic `=F` heuristics plus hint text.
- Preserve a true pre-filter active feed in the dashboard generator. `active_raw` should mean upstream raw, not “already survived kill list + cleanup.”

### Priority 3: Fix feeder metadata normalization

- Normalize ETF and bond research feeds before asset-class classification so `BND`, `TLT`, `GLD`, `SPY`, `QQQ`, etc. cannot arrive as `stock` or `crypto`.
- Add deterministic tests for:
- `BND`, `TLT`, `HYG`
- `SPY`, `QQQ`, `GLD`, `SLV`
- `GC=F`, `ZN=F`, `NQ=F`
- `AUDJPY=X`, `GBPJPY=X`

### Priority 4: Tighten the real equity losers after the ledger is clean

- Keep or expand blocks around the concentrated toxic equity strategies and symbols.
- Treat `goldmine_*`, `Value + Quality`, `Earnings Drift`, `Dividend Aristocrats`, `Consecutive Beats`, and `ML Ranker` as the first rehabilitation targets, because they explain most of the real stock drag.

### Priority 5: Re-publish only after parity checks

- Verify source-file counts by asset class.
- Verify `picks.active_raw`, `picks.active`, and `summary.total_active_picks` agree.
- Verify non-crypto card counts match the underlying payload.
- Verify forex PF/WR before and after corrupt-row cleanup so the dashboard is not ranking on poisoned stats.

## Verification

I verified this with read-only analysis only:

- inspected committed code paths and gate constants
- inspected active and closed JSON artifacts
- computed per-asset, per-strategy, per-system, and per-symbol WR/PF/PnL
- isolated impossible forex rows by comparing `pnl_pct` against actual price move implied by `entry_price` and `exit_price`
- checked upstream feeder counts versus published dashboard counts

No fixes were applied in this session.
