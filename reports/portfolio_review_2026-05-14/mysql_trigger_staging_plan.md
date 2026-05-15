# MySQL Trigger Staging-Test Plan — `block_at_raw_picks_insert`

Pre-deployment checklist for `tools/block/enforce_blocks_mysql.sql` before pointing `tools/admin/deploy_mysql_trigger.py` at `ejaguiar1_stocks` production.

## Why staging-test first

- The trigger uses `SIGNAL SQLSTATE '45000'` which **rolls back the entire inserting transaction** in MySQL — if any upstream caller batches inserts, one blocked row aborts the whole batch.
- The trigger does NOT exist in any version of the schema yet — first-time deploy.
- The blocklist is data-driven (swarm-verified) but could still hit a legitimate edge case during a live run.

## Step 0 — Confirm caller behavior under SIGNAL SQLSTATE '45000'

Before deploying anywhere, grep for the actual INSERT INTO at_raw_picks paths and inspect their error handling:

```bash
grep -RIn "INSERT INTO at_raw_picks\|INSERT IGNORE INTO at_raw_picks\|REPLACE INTO at_raw_picks" \
    audit_trail/ alpha_engine/ signal_aggregator/ tools/ | head -30
```

For each call site, verify:
- Is the insert wrapped in try/except / on-error-continue?
- Does a SIGNAL on row N abort rows N+1..M in the same batch?

If any path does `executemany(...)` over a list including a blocked symbol and DOES NOT catch the 45000 error per-row, the trigger will silently drop legitimate rows in the same batch. **Hard requirement: every caller must handle 45000 row-by-row.** If unclear, switch the trigger to use `IF ... THEN ... SIGNAL` only for explicit insert, and have the Python `is_blocked()` gate handle the actual blocking. The Python gate is already shipping in PR #1024 — the SQL trigger is the redundant safety net, NOT the primary mechanism.

## Step 1 — Create sandbox DB

Use a fresh MySQL instance OR a snapshot of `ejaguiar1_stocks`. **Do NOT test against the live trading DB.**

```sql
CREATE DATABASE IF NOT EXISTS sandbox_block_test;
USE sandbox_block_test;

-- Minimal at_raw_picks schema (mirror the production columns relevant to the trigger)
CREATE TABLE at_raw_picks (
    id VARCHAR(100) PRIMARY KEY,
    symbol VARCHAR(20),
    direction VARCHAR(10),
    status VARCHAR(20),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

## Step 2 — Install trigger

```bash
mysql -h sandbox-host -u sandbox-user -p sandbox_block_test < tools/block/enforce_blocks_mysql.sql
```

Verify:

```sql
SHOW TRIGGERS LIKE 'block_at_raw_picks_insert';
-- Expect: trigger present, ACTION_TIMING=BEFORE, EVENT_MANIPULATION=INSERT
```

## Step 3 — Smoke test (manual SQL)

Each block-status case must do the right thing:

```sql
-- (a) Allowed symbol — should INSERT cleanly
INSERT INTO at_raw_picks (id, symbol, direction, status)
VALUES ('test-allow-1', 'BTCUSDT', 'LONG', 'OPEN');
-- expect: 1 row inserted

-- (b) Blocked CRYPTO symbol — should SIGNAL 45000
INSERT INTO at_raw_picks (id, symbol, direction, status)
VALUES ('test-block-1', 'TRXUSDT', 'LONG', 'OPEN');
-- expect: ERROR 1644 (45000): Blocked symbol insert: TRXUSDT

-- (c) Blocked ETF
INSERT INTO at_raw_picks (id, symbol, direction, status)
VALUES ('test-block-2', 'GLD', 'LONG', 'OPEN');
-- expect: ERROR 1644

-- (d) Symbol NOT on blocklist that looks similar (case mismatch test)
INSERT INTO at_raw_picks (id, symbol, direction, status)
VALUES ('test-allow-2', 'trxusdt', 'LONG', 'OPEN');
-- expect: 1 row inserted (trigger compares case-sensitive; the Python gate
-- normalizes via .upper() — confirm whether SQL trigger needs the same)

-- (e) Verify final state
SELECT COUNT(*), symbol FROM at_raw_picks GROUP BY symbol;
-- expect: BTCUSDT=1, trxusdt=1 (no blocked rows)
```

If (d) inserts but the Python gate would have rejected (via `.upper().strip()`), there's a case-sensitivity drift between the two layers. Decide: either uppercase the SQL trigger comparison via `UPPER(NEW.symbol)`, or document that the Python gate is canonical and the trigger is only-for-already-normalized inserts.

## Step 4 — Batch-insert test (the danger case)

```sql
-- (f) Batch with one blocked row in the middle — what happens to the others?
INSERT INTO at_raw_picks (id, symbol, direction, status) VALUES
    ('batch-1', 'BTCUSDT',   'LONG', 'OPEN'),
    ('batch-2', 'TRXUSDT',   'LONG', 'OPEN'),
    ('batch-3', 'ETHUSDT',   'LONG', 'OPEN');
-- WATCH: does row 1 commit, row 2 fail, row 3 commit?
-- Or does the whole statement roll back?
SELECT id FROM at_raw_picks WHERE id LIKE 'batch-%';
```

MySQL behavior under SIGNAL SQLSTATE '45000' inside a BEFORE INSERT trigger: **the statement fails entirely** — all rows in the multi-row INSERT are rolled back (the trigger fires per row but the statement-level transaction aborts on the first 45000).

If callers do `executemany()` over batches, this means the gate has cliff-edge behavior. Mitigation options:
- Switch trigger from `SIGNAL` to silent-drop pattern (set NEW.id = NULL + add `BEFORE INSERT ON ... SKIP-ON-NULL`-equivalent — MySQL doesn't have a clean equivalent; you'd need to mutate NEW columns to fail a NOT NULL constraint, which is ugly)
- Recommend pre-filtering in Python (which is already what `symbol_blocker.is_blocked()` does in `picks_router.py` and `mysql_trading_sync.py`)
- Keep the SQL trigger as a defense-in-depth signal AND document the cliff-edge — the Python gates are the primary path

## Step 5 — Performance test

```sql
-- Insert 10k allowed rows + 100 blocked rows interspersed; measure trigger overhead
-- (script outside this doc — run via Python or mysql client)
```

Trigger should add < 1ms per INSERT for allowed rows (IF check is trivial).

## Step 6 — Deploy to production with rollback ready

Once Steps 1-5 pass on sandbox:

```bash
# Pre-flight: backup at_raw_picks schema
mysqldump -h mysql.50webs.com -u ejaguiar1_stocks -p ejaguiar1_stocks at_raw_picks --no-data > /tmp/at_raw_picks_schema_pre_trigger.sql

# Apply
python tools/admin/deploy_mysql_trigger.py

# Verify present
mysql -h mysql.50webs.com -u ejaguiar1_stocks -p -e "SHOW TRIGGERS LIKE 'block_at_raw_picks_insert';"
```

## Rollback procedure (if anything breaks)

```sql
DROP TRIGGER IF EXISTS block_at_raw_picks_insert;
```

Atomic. The Python gate continues to function independently — the SQL trigger is the redundant defense layer; removing it doesn't disable blocking.

## Monitoring after deploy

For 48h after deploy, watch:
- `audit_trail/db_audit.log` or wherever insert errors surface
- Count of `symbol_blocked` reject tokens in `signal_aggregator` metrics (the rename from `sandbox` makes this observable)
- Any spike in `at_raw_picks_insert_failure` style errors

## Sign-off criteria (must all be true to consider trigger production-ready)

- [ ] Steps 1-5 all pass on sandbox DB
- [ ] Step 0 caller-behavior audit completed; either every caller handles 45000 per-row, OR the trigger is downgraded to defense-in-depth only (Python gate primary)
- [ ] Case-sensitivity decision made (Step 3d) and trigger updated if needed
- [ ] Rollback procedure tested (drop + reinstall round-trip works)
- [ ] Monitoring queries dry-run successfully

## Owner
This plan to be executed by the next operator with access to the prod credentials. The Python gate is safe to ship immediately via PR #1024; the MySQL trigger waits on this staging completion.
