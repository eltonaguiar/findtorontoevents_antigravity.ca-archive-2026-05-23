# Closed-trade Export SQL (2026-04-10 batch)

Copy-paste queries for Step 0 of `docs/MUTATION_THREE_AXIS_PROTOCOL.md`. Each
query should be redirected to `closed_picks.csv` and then fed to:

```bash
python tools/mutation_analysis.py --csv closed_picks.csv
```

Table: `trading_picks` (adjust schema name if your MySQL client requires it).
Closed statuses assumed: `'WON'`, `'LOST'`, `'CLOSED'`. If your resolver uses
different status strings, extend the `IN (...)` clause accordingly.

Common column set exported:

```
strategy, source_system, symbol, direction, timeframe,
entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
```

---

## 1. quan_engine_scalp

```sql
SELECT strategy, source_system, symbol, direction, timeframe,
       entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
FROM trading_picks
WHERE strategy = 'quan_engine_scalp'
  AND status IN ('WON','LOST','CLOSED')
ORDER BY closed_at DESC;
```

## 2. ml_enhanced_TRXUSDT_1d_B_lightgbm

```sql
SELECT strategy, source_system, symbol, direction, timeframe,
       entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
FROM trading_picks
WHERE strategy = 'ml_enhanced_TRXUSDT_1d_B_lightgbm'
  AND status IN ('WON','LOST','CLOSED')
ORDER BY closed_at DESC;
```

## 3. drawdown_recovery_rsi (base only — NOT the ETH variant)

```sql
SELECT strategy, source_system, symbol, direction, timeframe,
       entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
FROM trading_picks
WHERE strategy = 'drawdown_recovery_rsi'
  AND symbol NOT LIKE 'ETH%'     -- extra safety: exclude ETH rows if the base strategy string is shared
  AND status IN ('WON','LOST','CLOSED')
ORDER BY closed_at DESC;
```

If `drawdown_recovery_rsi_ETH` is actually a distinct `strategy` string,
drop the `symbol NOT LIKE` clause — the strategy filter alone is sufficient.
Verify first with:

```sql
SELECT DISTINCT strategy FROM trading_picks WHERE strategy LIKE 'drawdown_recovery_rsi%';
```

## 4. ig_contrarian_sentiment (forex)

```sql
SELECT strategy, source_system, symbol, direction, timeframe,
       entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
FROM trading_picks
WHERE strategy = 'ig_contrarian_sentiment'
  AND status IN ('WON','LOST','CLOSED')
ORDER BY closed_at DESC;
```

Also export the 2,074 open picks separately:

```sql
SELECT strategy, source_system, symbol, direction, entry_price, opened_at
FROM trading_picks
WHERE strategy = 'ig_contrarian_sentiment' AND status = 'OPEN'
ORDER BY opened_at DESC;
```

## 5. smart_money_consensus (equity)

```sql
SELECT strategy, source_system, symbol, direction, timeframe,
       entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
FROM trading_picks
WHERE strategy = 'smart_money_consensus'
  AND status IN ('WON','LOST','CLOSED')
ORDER BY closed_at DESC;
```

## 6. connors_rsi2 (equity / penny)

```sql
SELECT strategy, source_system, symbol, direction, timeframe,
       entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
FROM trading_picks
WHERE strategy = 'connors_rsi2'
  AND status IN ('WON','LOST','CLOSED')
ORDER BY closed_at DESC;
```

Optional split by market cap (if you have a `market_cap_bucket` column):

```sql
SELECT market_cap_bucket, COUNT(*) AS n,
       SUM(CASE WHEN outcome='WON' THEN 1 ELSE 0 END)/COUNT(*)*100 AS wr_pct
FROM trading_picks
WHERE strategy = 'connors_rsi2' AND status IN ('WON','LOST','CLOSED')
GROUP BY market_cap_bucket;
```

## 7. cta_golden_cross_200 (equity)

```sql
SELECT strategy, source_system, symbol, direction, timeframe,
       entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
FROM trading_picks
WHERE strategy = 'cta_golden_cross_200'
  AND status IN ('WON','LOST','CLOSED')
ORDER BY closed_at DESC;
```

## 8. kimi_signal_tracking (source_system, NOT strategy)

Because `strategy` is empty on the 336 rows, filter on `source_system`:

```sql
SELECT strategy, source_system, symbol, direction, timeframe,
       entry_price, exit_price, pnl_pct, opened_at, closed_at, outcome, asset_class
FROM trading_picks
WHERE source_system = 'kimi_signal_tracking'
  AND status IN ('WON','LOST','CLOSED')
ORDER BY closed_at DESC;
```

Strategy-field gap diagnostic:

```sql
SELECT COALESCE(NULLIF(strategy,''), '<empty>') AS strat, COUNT(*) AS n
FROM trading_picks
WHERE source_system = 'kimi_signal_tracking'
GROUP BY strat
ORDER BY n DESC;
```

---

## Batched one-shot export (optional)

If your client supports it, export all 8 in one file with a `label` column:

```sql
SELECT 'quan_engine_scalp' AS label, tp.*
  FROM trading_picks tp
 WHERE strategy='quan_engine_scalp' AND status IN ('WON','LOST','CLOSED')
UNION ALL
SELECT 'ml_enhanced_TRXUSDT_1d_B_lightgbm', tp.*
  FROM trading_picks tp
 WHERE strategy='ml_enhanced_TRXUSDT_1d_B_lightgbm' AND status IN ('WON','LOST','CLOSED')
UNION ALL
SELECT 'drawdown_recovery_rsi', tp.*
  FROM trading_picks tp
 WHERE strategy='drawdown_recovery_rsi' AND status IN ('WON','LOST','CLOSED')
UNION ALL
SELECT 'ig_contrarian_sentiment', tp.*
  FROM trading_picks tp
 WHERE strategy='ig_contrarian_sentiment' AND status IN ('WON','LOST','CLOSED')
UNION ALL
SELECT 'smart_money_consensus', tp.*
  FROM trading_picks tp
 WHERE strategy='smart_money_consensus' AND status IN ('WON','LOST','CLOSED')
UNION ALL
SELECT 'connors_rsi2', tp.*
  FROM trading_picks tp
 WHERE strategy='connors_rsi2' AND status IN ('WON','LOST','CLOSED')
UNION ALL
SELECT 'cta_golden_cross_200', tp.*
  FROM trading_picks tp
 WHERE strategy='cta_golden_cross_200' AND status IN ('WON','LOST','CLOSED')
UNION ALL
SELECT 'kimi_signal_tracking', tp.*
  FROM trading_picks tp
 WHERE source_system='kimi_signal_tracking' AND status IN ('WON','LOST','CLOSED')
ORDER BY label, closed_at DESC;
```
