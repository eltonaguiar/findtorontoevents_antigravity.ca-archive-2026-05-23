-- FOREX Data Cleanup — Dedup + Ancient Row Quarantine
-- Target: ejaguiar1_stocks.at_raw_picks (or consensus_picks depending on storage layer)
-- Date: 2026-05-14
-- 
-- This is a two-phase migration:
-- PHASE A — Identify duplicates within ±5 seconds on same symbol/direction
-- PHASE B — Quarantine rows pre-2026-03-01 into at_raw_picks_archive
--
-- Usage:
--   mysql -h mysql.50webs.com -u ejaguiar1_stocks -p < tools/audit/forex_dedup.sql
--
-- !!  Run inside a transaction and review COUNT(*) before applying DELETE !!
--

-- ── PHASE A — Identify duplicates ─────────────────────────────────────────
-- Duplicate coalescing window: 5 seconds on (symbol, direction)
-- Frequent FOREX ticker: EURUSD=X, GBPUSD=X, USDJPY=X, etc.

CREATE TEMPORARY TABLE forex_dupes AS
SELECT
    symbol,
    direction,
    signal_timestamp,
    id,
    ROW_NUMBER() OVER (
        PARTITION BY symbol, direction
        ORDER BY signal_timestamp ASC
    ) AS rn
FROM at_raw_picks
WHERE asset_class = 'FOREX'
  AND signal_timestamp >= '2026-03-01'
  AND signal_timestamp < NOW()
  AND status IN ('OPEN', 'ACTIVE')
  AND EXISTS (
      SELECT 1 FROM at_raw_picks p2
      WHERE p2.symbol = at_raw_picks.symbol
        AND p2.direction = at_raw_picks.direction
        AND ABS(TIMESTAMPDIFF(SECOND, p2.signal_timestamp, at_raw_picks.signal_timestamp)) <= 5
        AND p2.id != at_raw_picks.id
  );

-- Manual review step:
-- SELECT * FROM forex_dupes WHERE rn > 1;
-- If you see unexpected rows, adjust the 5-second window up to 10 seconds for noisier FX.

-- PHASE B — Quarantine pre-2026-03-01 FOREX rows
-- Insert to audit backup first (manual backup recommended before DELETE-run)
-- Uncomment to perform moves:

-- START TRANSACTION;

-- Step 1 — Move to archive table (create if needed):
-- CREATE TABLE IF NOT EXISTS at_raw_picks_archive LIKE at_raw_picks;
--
-- INSERT INTO at_raw_picks_archive
-- SELECT * FROM at_raw_picks
-- WHERE asset_class = 'FOREX'
--   AND signal_timestamp < '2026-03-01 00:00:00';

-- Step 2 — Delete from live
-- DELETE FROM at_raw_picks
-- WHERE asset_class = 'FOREX'
--   AND signal_timestamp < '2026-03-01 00:00:00';

-- Step 3 — Dedup remaining (keep rn=1)
-- DELETE FROM at_raw_picks
-- WHERE id IN (
--     SELECT id FROM (
--         SELECT id FROM forex_dupes WHERE rn > 1
--     ) AS to_kill
-- );

-- COMMIT;

-- ⚠️  NOTE: These migrations are destructive.Always back up ejaguiar1_stocks
--     before running. We made one on 2026-05-04 but another HERE is prudent.

-- Verification queries (run AFTER commit):
-- SELECT COUNT(*) AS remaining_active_forex
--   FROM at_raw_picks
--   WHERE asset_class = 'FOREX' AND status IN ('OPEN','ACTIVE');
-- 
-- SELECT COUNT(*) AS archived_forex
--   FROM at_raw_picks_archive
--   WHERE signal_timestamp < '2026-03-01';
