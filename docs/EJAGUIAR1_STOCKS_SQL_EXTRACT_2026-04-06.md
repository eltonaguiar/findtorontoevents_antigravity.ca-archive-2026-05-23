# `ejaguiar1_stocks` — SQL extract analysis (Apr 6, 2026)

**Source file:** `C:\Users\zerou\Downloads\ejaguiar1_stocks_apr62026_extract.sql`  
**Size:** ~3.92 GiB (4,209,539,011 bytes)  
**Dump tool:** phpMyAdmin 5.2.1  
**Host (export):** `10.123.0.33:3306`  
**Server:** MySQL **8.4.7**  
**Database:** `ejaguiar1_stocks` (utf8mb4 / utf8mb4_0900_ai_ci)

This note is derived from **streaming the dump** (header, all `CREATE TABLE` blocks, and approximate `INSERT` batch statistics). The file is too large to load whole-file in typical editors.

---

## 1. Why the file is huge

| Table (approx rows from `),(` batch counting) | ~Rows | Role |
|-----------------------------------------------|------:|------|
| **`bt_backtest_trades`** | **~80,712** | Bulk imported historical/simulated trades (`raw_data` JSON, multi-asset enums) — **dominant row count and likely most bytes** |
| `at_filter_log` | ~1,923 | Gate/filter reasons per pick path |
| `at_raw_picks` | ~1,551 | Aggregator raw picks (UUID `id`, `raw_payload`, TP/SL, outcome fields) |
| `at_discord_notifications` | ~487 | Discord notification audit |
| Remaining tables | small → medium | See §3 |

**Caveat:** phpMyAdmin often uses **multi-line** `INSERT` (one `(…),` per line). Row counts from counting `),(` **only on the same line** undercount tables like `algorithms` (verified **142** algorithm rows by counting lines starting with `(` in the first `INSERT INTO \`algorithms\`` block). Treat script output as **lower bound** for those tables; `bt_backtest_trades` is still the bulk.

**Tool:** `python tools/analyze_sql_dump_stats.py "<path-to-dump.sql>"` — improves over time; for exact counts use `mysql` on the live DB or `wc`/custom parsers per INSERT style.

---

## 2. Schema families (how to think about the DB)

### A. **Stock alpha / factor pipeline (mostly MyISAM)**

| Table | Purpose |
|-------|---------|
| `algorithms` | Catalog of named strategies (CAN SLIM, factors, “No-Bed-Time”, academic factors, etc.) — **metadata**, not live picks |
| `algorithm_performance` | Rolled-up stats per `algorithm_name` |
| `algorithm_rolling_perf` | Rolling windows (`period` e.g. `30d`, `calc_date`) |
| `alpha_universe` | Universe membership (`ticker`, sector, cap tier, `active`) |
| `alpha_fundamentals` | Per-ticker fundamentals snapshot + `raw_json` |
| `alpha_factor_scores` | Rich factor grid: momentum/quality/value/vol/growth/composite + `factors_json` |
| `alpha_earnings` | EPS actual vs estimate / surprise |
| `alpha_macro` | Daily macro regime row: VIX, SPY, yields, DXY, `regime`, `regime_detail` |
| `alpha_picks` | **Equity-style picks:** `ticker`, `strategy`, `pick_date`, `entry_price`, **`score`**, conviction, horizon, **% TP/SL**, rationale, hashes |
| `alpha_refresh_log` / `alpha_status` | ETL health, counts, `summary_json` |

**Implication:** This is a **parallel** “quant equity” layer: factors + macro + catalog. It aligns with docs like `docs/STOCKS_DATABASE_EDGES_ANALYSIS_2026-04-05.md` / `EDGE_FINDINGS_2026-04-06.md` (non-crypto edge discussion).

### B. **Cross-asset aggregator / audit trail (InnoDB, `at_*`)**

Shared **`asset_class` enum:** `CRYPTO`, `FOREX`, `EQUITY`, `PENNY_STOCK`, `MEMECOIN`, `SPORTS`, `FUTURES`, `ETF`, `COMMODITY`, `UNKNOWN`.

| Table | Purpose |
|-------|---------|
| `at_aggregation_runs` | Run UUID, status, counts, `regime_data` JSON, drawdown snapshot |
| `at_raw_picks` | Ingested signals: `source_system`, `strategy`, prices, `confidence`, **`raw_payload` JSON**, dedup/stale/ban flags, **settlement** (`status`, `pnl_pct`, `closed_at`) |
| `at_consensus_picks` | Merged consensus: `agreement_count`, `source_systems` / `source_strategies` JSON, tiers, Discord ids, outcomes |
| `at_filter_log` | **Why** picks were filtered (`filter_reason`, `details`) — key for debugging gates |
| `at_audit_events` | Generic audit events: `event_type`, `pick_id`, `payload` JSON |
| `at_signal_outcomes` | Simpler outcome ledger (legacy or parallel to raw/consensus) |
| `at_strategy_stats` | Aggregated strategy performance |
| `at_strategy_symbol_performance` | Per-strategy symbol stats (Sharpe, PF, etc.) |
| `at_discord_*` | Gate state, notifications, sent messages |
| `at_sqlite_imports` | Provenance for SQLite → MySQL imports |
| `at_incubator_*` / `at_large_backtest_results` | Incubator / large backtest bookkeeping |
| `at_permutation_*` | Permutation / robustness experiments |
| `at_local_picks` | Local pick buffer vs aggregator |

**Repo link:** `audit_trail/mysql_client.py` documents **`INSERT IGNORE INTO at_raw_picks`** — this schema matches the **live** audit path described in `CHATWITHIT.MD` / `TESTING_PROTOCOL.MD`.

### C. **Legacy / UI backtests (MyISAM)**

| Table | Purpose |
|-------|---------|
| `backtest_results` / `backtest_trades` | Portfolio-level backtest summary + trades (`algorithm_name`, `hold_days`, commissions) |

### D. **Bulk backtest import (InnoDB `bt_*`)**

| Table | Purpose |
|-------|---------|
| `bt_backtest_runs` | Import run metadata: `source_db`, `source_table`, strategy, asset class, headline metrics |
| `bt_backtest_trades` | **Very large** trade-level history: direction, TP/SL, times, `pnl_pct`, **`raw_data` JSON** |

**Implication:** The **4 GB** dump is not “millions of live picks”; it is largely **historical backtest rows + JSON**. For prediction **quality**, prioritize joins among **`at_raw_picks` / `at_consensus_picks` / `alpha_picks`** and closed `status` / `pnl_pct`, not raw `bt_*` volume unless you explicitly study that import source.

---

## 3. Approximate row counts (streaming helper)

From `tools/analyze_sql_dump_stats.py` (same-line `),(` batches — see §1 caveat):

```
at_raw_picks          ~1,551
at_consensus_picks    ~79
at_filter_log         ~1,923
at_discord_notifications ~487
bt_backtest_trades    ~80,712
alpha_factor_scores   ~38
alpha_fundamentals    ~134
algorithms            undercounted (true count 142 by line parse)
```

---

## 4. Evaluation hooks (scores vs outcomes)

| Question | Where to measure |
|----------|------------------|
| Does **`alpha_picks.score`** predict realized edge? | Join `alpha_picks` to a price/outcome source, or export closed picks with `pick_hash` / date + ticker |
| Does **`at_raw_picks.confidence`** or consensus tier predict `pnl_pct`? | Filter `status IN ('WON','LOST','CLOSED')`, rank by confidence / `agreement_count`, compare mean `pnl_pct` |
| Why were good signals dropped? | `at_filter_log` × `at_raw_picks` on `raw_pick_id` / run id |
| Multi-asset parity | Same queries with `asset_class` slice (aligns with `EDGE_FINDINGS` equity vs commodity notes) |

---

## 5. Gaps and optimizations (schema-level)

1. **No single “smart_score” column** in this extract for `at_*` rows — scoring may live in **`raw_payload` JSON** or downstream JSON (`dashboard_data.json`). Extract keys with SQL JSON functions or Python loads.
2. **`bt_*` vs `at_*`**: Different provenance; do not merge without `source_db` / `source_table` discipline.
3. **MyISAM `alpha_*` tables** — no FK/transactions; fine for read-heavy catalogs, risk of partial loads on failure (check `alpha_refresh_log`).
4. **Version drift**: Live `mysql.50webs.com` may have **extra tables** (e.g. `trading_picks`, `strategy_registry` mentioned in repo docs) **not** in this dump — confirm with `SHOW TABLES` on the server.

---

## 6. Related repo artifacts

- `audit_trail/mysql_client.py` — `at_raw_picks` insert shape  
- `live-monitor/api/db_config.php` — `ejaguiar1_stocks` credentials pattern (env on deploy)  
- `EDGE_FINDINGS_2026-04-06.md` — Part 4 MySQL discussion  
- `docs/PREDICTION_DB_SCORING_ANALYSIS_GUIDE_2026-04.md` — JSON vs SQL, Redis envelopes  

---

## Revision log

| Date | Change |
|------|--------|
| 2026-04-02 | Initial analysis from `ejaguiar1_stocks_apr62026_extract.sql` stream parse |
