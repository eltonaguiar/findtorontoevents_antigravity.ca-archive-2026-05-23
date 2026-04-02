# TESTING_PROTOCOL

Date: 2026-04-01  
Scope: Crypto, Stocks, ETFs, Forex, Futures, Commodities  
Primary DB: `mysql.50webs.com` -> `ejaguiar1_stocks`

## 1) Objective

Standardize a multi-layer testing pipeline so strategy promotion is evidence-based:
- Backtest -> walk-forward -> statistical validation -> forward test -> test portfolios.
- Track top performers and low-pick scarcity.
- Run loser what-if remediation (SL/TP tweaks, inverse, DNA mutation).
- Detect cross-symbol / cross-asset "super strategies".

---

## 2) Layered Testing Stack (Required)

### Layer 0: Data Integrity
- Use adjusted prices where relevant (splits/dividends for equities/ETFs).
- Normalize timestamps to UTC.
- Version source snapshots used per run.
- Include transaction cost + slippage model metadata in each run record.

### Layer 1: In-Sample Backtest
- Baseline universe per asset class.
- Fixed universe for IS period.
- Store full parameters, seed, and symbol list.

### Layer 2: Out-of-Sample (OOS)
- Required split target:
  - IS: first 70%
  - OOS validation: next 15%
  - final holdout/live-forward: last 15%
- Reject if OOS drift is too severe vs IS.

### Layer 3: Walk-Forward
- Rolling train window (example: 2 years) + forward test (example: 3 months).
- Re-estimation allowed only in train window.
- Mandatory for promotion.

### Layer 4: Statistical Significance
- Raw p-value + multiple-testing correction:
  - Benjamini-Hochberg (FDR)
  - Bonferroni
- Fisher combined p-value for strategy families.

### Layer 5: Robustness/Stress
- Bootstrap / Monte Carlo confidence intervals.
- Regime checks (bull/bear/sideways/high-vol).
- Shock scenarios (drawdown and recovery behavior).

### Layer 6: Forward Test + Test Portfolios
- Strategies passing Layers 1-5 must enter controlled test portfolios.
- Track live-like TP/SL execution and realized outcomes.

### Layer 7: Promotion Gate
- Promote only if multi-layer pass persists in forward tracking.

---

## 3) Promotion Status Model

Every strategy must have one status:
- `CANDIDATE`
- `BACKTEST_PASS`
- `WF_PASS`
- `STATS_PASS`
- `FORWARD_PASS`
- `PRODUCTION`
- `PROBATION`
- `BANNED`

---

## 4) Current Live Test Systems

### A) Real-money simulation tracker
- File: `alpha_engine/real_money_tracker.py`
- Purpose: strict picks from proven strategies and quality gates.

### B-E) Theory portfolios
- File: `alpha_engine/portfolio_theories.py`
- B: News sentiment contrarian
- C: Technical confluence
- D: Funding contrarian
- E: Multi-asset proven

### Institutional validation
- File: `alpha_engine/validation/institutional_backtest_suite.py`
- Output:
  - `alpha_engine/data/institutional_backtest_report.json`
  - `alpha_engine/data/institutional_backtest_report_round2.json`

---

## 5) Round-2 Test Evidence (Executed)

Commands run:
- `python -m alpha_engine.validation.institutional_backtest_suite --strategy-results alpha_engine/data/walk_forward_results.json --pair-results backtest_results/walk_forward_results.json --output alpha_engine/data/institutional_backtest_report_round2.json --bootstrap-sims 10000`
- `python alpha_engine/real_money_tracker.py`
- `python alpha_engine/portfolio_theories.py`

Observed highlights:
- Multiple-testing significant (BH + Bonferroni): `ema_crossover`, `bollinger_bounce`
- Robust-edge candidates after strict gates: none
- Portfolio risk remains elevated for several pairs (example: high SL-hit frequencies on `SOL/USDT`, `DOGE/USDT`, `ARB/USDT`)
- Test portfolios are active and producing fresh tracked positions.

### Further QA (local, 2026-04-02)

- Regenerated `institutional_backtest_report_round2.json` with `--bootstrap-sims 10000`; refreshed `promotion_gate_report.json` from that file (`production_candidates: 0`).
- `tools/validate_production_pnl.py` — re-scan production JSON for zero / extreme PnL anomalies (see `alpha_engine/data/pnl_validation_report.json`).
- `pytest tests/test_validation_gate.py tests/test_quality_gates.py` — **15 passed** after aligning `passes_active_gate` / `passes_smart_gate` with tests: non-crypto raw score floor + blocked asset×strategy pairs, `history_wr_bayes` in edge ratio for consensus picks, concentration exclusion for Smart Picks on non-verified rows; test fixtures use **fresh UTC timestamps** so staleness rules stay stable.

---

## 6) Scarcity Analysis (Top Strategies With Too Few Picks)

### Goal
Identify strong strategies that under-fire and test controlled entry loosening.

### Rule
Scarcity candidate if:
- win_rate >= 0.58
- profit_factor >= 1.5
- trades < percentile_30 by asset class OR trades < fixed minimum (ex: <25)

### What-if loosening plan
For each scarce strategy, test variants:
- Entry threshold loosen +5%, +10%, +15%
- Volume filter loosen (ex: 1.5x -> 1.3x)
- RSI bands relaxed by 2-5 points

Accept loosened variant only if:
- pick_count increases >= 30%
- win_rate drop <= 5 percentage points
- PF remains >= 1.5

---

## 7) Loser Remediation Protocol

For strategies in bottom decile:

### A) SL/TP What-if
- Test SL tighten grid (example: 0.8x, 0.9x, 1.0x baseline ATR)
- Test TP/SL rebalancing (R:R targets 1.2, 1.5, 2.0)

### B) Inverse Variant
- Flip long/short logic with identical filters.
- Keep only if OOS metrics improve and remain significant post-correction.

### C) DNA Mutation
- Apply controlled parameter mutation (+/-10% to +/-20%)
- Mutation families: `tight`, `loose`, `inverse`, `regime-filtered`
- Track lineage: parent strategy, mutation id, parameter diff.

Promotion rule for remediated variants:
- Must re-pass Layers 1-6
- Must outperform parent on OOS and forward test.

---

## 8) Super-Strategy Detection

A strategy is `SUPER_CANDIDATE` if:
- Passes significance after correction
- Positive OOS performance across >=3 symbols
- Works in >=2 asset classes
- Regime pass in bull + bear + high-vol buckets
- No single-symbol concentration > 60% of total edge

Upgrade to `SUPER_STRATEGY` only after forward portfolio confirmation.

---

## 9) MySQL Tracking Schema (Required)

Run these tables in `ejaguiar1_stocks` and sync from pipeline jobs.

```sql
CREATE TABLE IF NOT EXISTS strategy_registry (
  strategy_id VARCHAR(128) PRIMARY KEY,
  asset_class VARCHAR(32) NOT NULL,
  status VARCHAR(32) NOT NULL,
  parent_strategy_id VARCHAR(128) NULL,
  mutation_type VARCHAR(32) NULL,
  created_at DATETIME NOT NULL,
  updated_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS strategy_test_runs (
  run_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  strategy_id VARCHAR(128) NOT NULL,
  test_layer VARCHAR(32) NOT NULL,
  symbol VARCHAR(64) NULL,
  asset_class VARCHAR(32) NULL,
  period_start DATETIME NULL,
  period_end DATETIME NULL,
  trades INT DEFAULT 0,
  win_rate DECIMAL(8,4) NULL,
  profit_factor DECIMAL(10,4) NULL,
  sharpe DECIMAL(10,4) NULL,
  max_drawdown DECIMAL(10,4) NULL,
  p_value DECIMAL(12,8) NULL,
  q_value_bh DECIMAL(12,8) NULL,
  p_value_bonf DECIMAL(12,8) NULL,
  pass_flag TINYINT(1) DEFAULT 0,
  metadata_json TEXT NULL,
  created_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS strategy_symbol_coverage (
  strategy_id VARCHAR(128) NOT NULL,
  symbol VARCHAR(64) NOT NULL,
  asset_class VARCHAR(32) NOT NULL,
  tested_backtest TINYINT(1) DEFAULT 0,
  tested_walkforward TINYINT(1) DEFAULT 0,
  tested_forward TINYINT(1) DEFAULT 0,
  last_result_at DATETIME NULL,
  PRIMARY KEY (strategy_id, symbol)
);

CREATE TABLE IF NOT EXISTS strategy_whatif_results (
  whatif_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  strategy_id VARCHAR(128) NOT NULL,
  variant_name VARCHAR(128) NOT NULL,
  variant_type VARCHAR(32) NOT NULL,
  params_json TEXT NOT NULL,
  baseline_win_rate DECIMAL(8,4) NULL,
  baseline_pf DECIMAL(10,4) NULL,
  baseline_trades INT NULL,
  variant_win_rate DECIMAL(8,4) NULL,
  variant_pf DECIMAL(10,4) NULL,
  variant_trades INT NULL,
  delta_win_rate DECIMAL(8,4) NULL,
  delta_pf DECIMAL(10,4) NULL,
  delta_trades INT NULL,
  accepted TINYINT(1) DEFAULT 0,
  created_at DATETIME NOT NULL
);

CREATE TABLE IF NOT EXISTS test_portfolio_positions (
  portfolio_name VARCHAR(64) NOT NULL,
  position_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  strategy_id VARCHAR(128) NOT NULL,
  symbol VARCHAR(64) NOT NULL,
  direction VARCHAR(8) NOT NULL,
  entry_price DECIMAL(18,8) NOT NULL,
  take_profit DECIMAL(18,8) NOT NULL,
  stop_loss DECIMAL(18,8) NOT NULL,
  status VARCHAR(16) NOT NULL,
  opened_at DATETIME NOT NULL,
  closed_at DATETIME NULL,
  pnl_pct DECIMAL(10,4) NULL,
  metadata_json TEXT NULL
);

CREATE TABLE IF NOT EXISTS super_strategy_candidates (
  strategy_id VARCHAR(128) PRIMARY KEY,
  symbols_passed INT DEFAULT 0,
  asset_classes_passed INT DEFAULT 0,
  regimes_passed INT DEFAULT 0,
  concentration_ratio DECIMAL(10,4) NULL,
  fisher_p DECIMAL(12,8) NULL,
  status VARCHAR(32) NOT NULL,
  notes TEXT NULL,
  updated_at DATETIME NOT NULL
);
```

---

## 10) Operational Queries

### A) Top performers with scarcity
```sql
SELECT strategy_id, asset_class,
       AVG(win_rate) AS avg_wr,
       AVG(profit_factor) AS avg_pf,
       SUM(trades) AS total_trades
FROM strategy_test_runs
WHERE test_layer IN ('walk_forward','forward_test')
GROUP BY strategy_id, asset_class
HAVING AVG(win_rate) >= 0.58
   AND AVG(profit_factor) >= 1.5
   AND SUM(trades) < 25
ORDER BY avg_pf DESC, avg_wr DESC;
```

### B) Losers for remediation queue
```sql
SELECT strategy_id, asset_class,
       AVG(win_rate) AS avg_wr,
       AVG(profit_factor) AS avg_pf,
       AVG(max_drawdown) AS avg_dd
FROM strategy_test_runs
WHERE test_layer IN ('walk_forward','forward_test')
GROUP BY strategy_id, asset_class
HAVING AVG(win_rate) < 0.45
    OR AVG(profit_factor) < 1.0
ORDER BY avg_pf ASC, avg_wr ASC;
```

### C) Super-strategy candidates
```sql
SELECT strategy_id,
       COUNT(DISTINCT symbol) AS symbols_ok,
       COUNT(DISTINCT asset_class) AS classes_ok
FROM strategy_test_runs
WHERE pass_flag = 1
GROUP BY strategy_id
HAVING COUNT(DISTINCT symbol) >= 3
   AND COUNT(DISTINCT asset_class) >= 2
ORDER BY classes_ok DESC, symbols_ok DESC;
```

---

## 11) Cadence

- Hourly:
  - Update test portfolios (`real_money_tracker`, `portfolio_theories`)
  - Sync open/closed positions to MySQL
- Daily:
  - Run institutional suite + scarcity and loser queues
  - Execute what-if batch
- Weekly:
  - Walk-forward full run
  - Promotion/probation/banning decisions

---

## 12) Definition of Done (Per Strategy)

A strategy is production-eligible only when all are true:
- Walk-forward pass
- Multiple-testing corrected significance
- Bootstrap CI not implying fragile edge
- Forward test positive expectancy in portfolio tracking
- Symbol coverage logged in DB
- Scarcity/loser what-if checks completed and recorded

