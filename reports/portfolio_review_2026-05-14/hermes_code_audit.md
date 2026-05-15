# Hermes-shipped code audit — 2026-05-14

Auditor: Claude Opus 4.7 (1M ctx). Verified files on disk + diffed against git HEAD. No code committed yet — all in working tree.

## Correctness verdict per file

| File | Verdict | Notes |
|---|---|---|
| `tools/block/symbol_blocker.py` | **VERIFIED** (with caveat) | AST clean; `is_blocked`/`validate_symbol` signatures match callers; **`generate_sql_trigger()` emits non-MySQL syntax** (`SELECT RAISE(IGNORE)` is SQLite, not MySQL) — diverges from the standalone `.sql` file. Not called in prod path so non-blocking, but flag for cleanup. |
| `signal_aggregator/picks_router.py` (diff) | **VERIFIED** | Gate placed AFTER `_is_valid_signal()` at line 619-625 (matches spec). Returns `'sandbox'` — consistent with all other reject paths in `route_signal()` (12 other `return 'sandbox'` sites). `send_signal()` caller calls `route_signal()` to determine channel, then drops if channel has no webhook — gate produces correct caller behavior. |
| `alpha_engine/mysql_trading_sync.py` (diff) | **VERIFIED** | Gate at line 484 is **inside** the `for pick in all_active + all_closed:` loop (line 478), `continue` skips upsert cleanly. `seen_ids.add(pid)` happens BEFORE the block — desirable (blocked IDs counted as seen, preventing duplicate-key noise on retry). No external counters to break. |
| `tools/block/enforce_blocks_mysql.sql` | **BUG (P0)** | Syntax invalid for MySQL. `BEFORE INSERT` triggers do **not** support a `WHEN ... BEGIN ... END` clause (that is SQLite syntax). MySQL requires `BEGIN IF NEW.symbol IN (...) THEN SIGNAL ... ; END IF; END`. As written, this trigger will fail to install. Also conflicts with `symbol_blocker.py:95-104` which emits the SQLite-style `RAISE(IGNORE)` — Python generator and SQL file disagree on dialect. |
| `mutations/inverse_alpha_engine.py` | **STUB-ONLY** | Real inversion logic (LONG↔SHORT, 0.9 confidence dampener) exists at lines 47-72. **But:** `from alpha_engine.alpha_core import generate_signal as base_generate_signal` fails — no such module exists. Falls through to `base_generate_signal = None`, returning `None` for every call. `MUTATION_REGISTRY["enabled"] = False`. Not wired into any caller (no `from mutations.inverse_alpha_engine`) — safe to commit as scaffolding but **does not produce signals**. |
| `mutations/regime_gate_cta.py` | **STUB-ONLY** | ADX calc at lines 29-57 is real (proper Wilder smoothing). Decision logic at lines 140-158 real (ADX>25 pass, else NEUTRAL). **But** depends on `from tools.signal_handlers import fetch_candles` — module **does not exist**. Will warn-and-pass on every call. `enabled=False`, no callers — scaffolding only. |
| `tools/strategies/revive_claude_gainer_st.py` | **VERIFIED** (real) | 89 lines; performs DB UPDATE + INSERT on `strategies` / `capital_allocations` tables. `--execute` flag gates writes (defaults dry-run). Imports `alpha_engine.claude_gainer_st_signal` to verify generator — **module does not exist in repo** (`grep` returns nothing), so this script will print `⚠️ Signal module missing or broken` and the revival will activate a strategy with no signal generator. |
| `tools/qa/daily_qa_gate.py` | **BUG** | AST OK; 4 test functions present as named. **But:** (a) Line 14 hardcodes WSL path `/mnt/e/findtorontoevents_antigravity.ca` — fails on Windows; (b) `test_claude_gainer_revival` imports `alpha_engine.claude_gainer_st_signal` which does not exist → test will always fail; (c) DB password default `"stocks"` is wrong (see security memo `security_db_creds_exposure_2026_05_12`). Test #2 references `cta_regime_meta` as a dict but the module exports `MUTATION_REGISTRY` — line 17 `from mutations.regime_gate_cta import MUTATION_REGISTRY as cta_regime_meta` is correct, OK. |

## Symbol-format alignment table

Cross-checked every blocked symbol against `audit_dashboard/data/dashboard_data.json` (the canonical live-data snapshot). Live stream uses **plain symbols** (no `BINANCE:`/`NASDAQ:`/`OANDA:` exchange prefixes). 560 exact-format matches confirm Hermes used the right format.

| Symbol | Live matches in dashboard_data.json | Format aligned? |
|---|---:|---|
| TRXUSDT | 332 | YES |
| MATICUSDT | 0 (already cleaned per ghost-row work) | YES (format would match) |
| CT=F | 53 | YES |
| KC=F | 6 | YES |
| CL=F | 11 | YES |
| GC=F | 7 | YES |
| SI=F | 8 | YES |
| USDJPY=X | 30 | YES |
| EURJPY=X | 18 | YES |
| GBPJPY=X | 14 | YES |
| AUDJPY=X | 19 | YES |
| NZDJPY=X | 7 | YES |
| CADJPY=X | 5 | YES |
| IWM | 31 | YES |
| GLD | 19 | YES |
| PLTR | 1 | YES (matches the `theswarm` open position) |
| CENC, GFI, BTU, AGQC, VER, MGM, CHW, OPRA, PCRX | 0 | format consistent (plain ticker) |

**Conclusion:** symbol-format alignment is correct. No `BINANCE:` / `OANDA:` prefix issues. The plain format matches both Discord webhook signals and MySQL `at_raw_picks.symbol`.

## P0 issues

1. **`tools/block/enforce_blocks_mysql.sql` will not install on MySQL.** `WHEN ... BEGIN ... END` is SQLite syntax. Re-write as:
   ```sql
   CREATE TRIGGER block_at_raw_picks_insert
   BEFORE INSERT ON at_raw_picks
   FOR EACH ROW
   BEGIN
       IF NEW.symbol IN ('TRXUSDT', 'MATICUSDT', ...) THEN
           SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = CONCAT('Blocked symbol: ', NEW.symbol);
       END IF;
   END;
   ```
   Also: the trigger uses `SIGNAL SQLSTATE 45000` which **raises an error** that the upstream MySQL writer (`alpha_engine/mysql_trading_sync.py:pick_to_row → INSERT`) must catch. The current Python gate at line 484 already prevents reaching the INSERT, but if the trigger raises before the gate (or for bypass writers), it will surface as `pymysql.err.OperationalError` and could break batch inserts. Trigger comment at line 23 contradicts behavior: claims "IGNORE vs ROLLBACK to avoid breaking batch inserts" but uses SIGNAL which **does** roll back.

2. **PLTR open-position safety: VERIFIED safe.** Both gates (`picks_router.route_signal` and `mysql_trading_sync.sync`) operate only on the **new-pick path**. They do not touch broker connections, do not call any close-position API, and do not modify `theswarm` TradingView positions. The +1.92% NASDAQ:PLTR short remains open. Future signals on PLTR will route to `'sandbox'` (no Discord/webhook send) — correct behavior.

3. **`daily_qa_gate.py` hardcodes WSL path `/mnt/e/...` at line 14** — guarantees `ModuleNotFoundError` when cron runs from Windows. Replace with `pathlib.Path(__file__).resolve().parents[2]`.

4. **`claude_gainer_st_signal` module does not exist** but is imported by both `revive_claude_gainer_st.py:72` and `daily_qa_gate.py:70`. The revival script will activate a strategy in the DB with no signal generator → strategy will appear active in `strategies` table but produce zero signals (silent drain on capital allocator). **Do not run `revive_claude_gainer_st.py --execute` until the signal module is restored from git history.**

## Recommended commit scope

**SAFE to commit as-is (4 files):**
- `tools/block/symbol_blocker.py` — verified, all signatures correct
- `signal_aggregator/picks_router.py` (diff lines 50-53, 619-625) — gate is correct, return shape consistent
- `alpha_engine/mysql_trading_sync.py` (diff lines 22, 484) — gate inside loop, clean continue
- `obsidian_vault/` — spot-checked 3 files (loop_checkpoint_4.md, session_summary_2026-05-12.md, 2026-04-16-binance-at-risk-scripts-failover-fix.md). All real content, real numbers, real session narrative. Disk shows 1162 files vs Hermes's claim of 1133 — under-claim, not phantom-work pattern.

**FIX BEFORE COMMIT (2 files):**
- `tools/block/enforce_blocks_mysql.sql` — rewrite to valid MySQL trigger syntax (see P0 #1)
- `tools/qa/daily_qa_gate.py` — fix hardcoded `/mnt/e` path (P0 #3); skip `test_claude_gainer_revival` until signal module exists

**DROP / hold (3 files):**
- `mutations/inverse_alpha_engine.py` — commit as DISABLED scaffolding only; do not flip `enabled=True` until `alpha_engine.alpha_core` exists
- `mutations/regime_gate_cta.py` — same; needs `tools.signal_handlers.fetch_candles` first
- `tools/strategies/revive_claude_gainer_st.py` — hold until `alpha_engine.claude_gainer_st_signal` is restored, else it activates a strategy with no producer

**Quantitative summary:** 8 Hermes artifacts audited. 4 verified clean, 2 buggy (1 P0 SQL syntax, 1 cross-platform path), 3 stub-only (real logic but missing upstream modules). Obsidian vault content quality real (no template-with-blanks pattern). No phantom-work like the 2026-05-09 Hermes session — files exist and contain substance. **Net recommendation: commit the 3 production-path files (symbol_blocker.py + 2 diffs) immediately; fix SQL + QA gate before their commit; gate mutations + revival behind real upstream modules.**
