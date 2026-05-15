---
tags: "#update"
aliases: ["2026 05 14 Mysql Database Verification Tests"]
created: 2026-05-14
source: updates/2026-05-14-mysql-database-verification-tests.md
---

# 2026-05-14 - MySQL 50webs verification tests

## What was missing

There was no single opt-in pytest suite that validates both live MySQL schemas on `mysql.50webs.com` (`ejaguiar1_stocks` and `ejaguiar1_backtests`) for basic production readiness checks.

## What changed

Added a new integration/network smoke test module:

- `tests/test_mysql_50webs_connectivity.py`

The new tests are read-only and validate for each DB:

1. Authentication + selected schema identity (`DATABASE()`, `USER()`, `@@version`)
2. Non-zero table count from `information_schema.tables`
3. Presence of at least one expected core table per schema

Credential resolution in tests:

1. `<PREFIX>_PASSWORD` (`DB_STOCKS_PASSWORD` / `DB_BACKTESTS_PASSWORD`)
2. `DB_PASSWORD`
3. Workspace fallback convention: `<part_after_underscore> + "123"`

Tests are opt-in with:

- `LIVE_DB_SMOKE=1`

They are also marked with `integration` and `network`, and auto-skip if DNS/TCP reachability to `mysql.50webs.com:3306` fails.

## Verification

Local validation done:

- `pytest --collect-only tests/test_mysql_50webs_connectivity.py`

Notes:

- The live query execution path is intentionally opt-in (`LIVE_DB_SMOKE=1`) to avoid accidental external dependency failures in default runs.
