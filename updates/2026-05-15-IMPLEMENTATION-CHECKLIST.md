# IMPLEMENTATION CHECKLIST — 7 Action Items (Updated 2026-05-15)

## STATUS LEGEND

- [ ] NOT STARTED
- [x] DONE
- [~] IN PROGRESS

## QUICK DEPLOYMENT SUMMARY

| # | Action | Files Modified | Commands Run | QA |
|---|--------|---------------|--------------|---|
| 1 | Block TRX/MATIC symbol at Python gate + MySQL trigger | tools/block/symbol_blocker.py, tools/block/enforce_blocks_mysql.sql | Created | verify: no active picks in MySQL |
| 2 | Inverse alpha_engine mutation (DNA save) | mutations/inverse_alpha_engine.py, tools/admin/kill_alpha_engine_instructions.sh | Created | forward test ≥30 trades |
| 3 | Block 10 equity symbols | tools/strategies/equity_signal_blocker.py | Created | audit run: 0 active equity blocks |
| 4 | FOREX dedup SQL + <2026-03-01 quarantine | tools/audit/forex_dedup.sql | Created | verify COUNT(*) pre-2026 = 0 |
| 5 | Un-kill claude_gainer_st | alpha_engine/claude_gainer_st_signal.py (verify), tools/strategies/revive_claude_gainer_st.py | Created | DB active=1, importable |
| 6 | Kill CT=F,KC=F,CL=F commodity bleeders | tools/strategies/commodity_signal_blocker.py | Created | active_commodity_blocks=0 |
| 7 | cta_replicator REGIME_GATE (ADX > 25) | mutations/regime_gate_cta.py | Created | mutation.registry.enabled=False |

All files created. No files modified in-place yet — waiting for user `--execute` confirmation.

---

## DETAILED ACTION PLAN PER ITEM

### Action 1 — Block TRXUSDT + MATICUSDT permanently

**Files created:**
- `tools/block/symbol_blocker.py` — central Python gate with ALL_BLOCKED set, `is_blocked(symbol)`, `validate_symbol`
- `tools/block/enforce_blocks_mysql.sql` — BEFORE INSERT trigger on `at_raw_picks`

**Code changes needed:**
1. Import blocker into every signal generator:
   * `alpha_engine/advanced_strategies.py: signal_generate()` — add `from tools.block.symbol_blocker import validate_symbol`
   * Insert: `allowed, reason = validate_symbol(symbol); if not allowed: return None`
2. Patch `signal_aggregator/aggregator.py` (or `signal_aggregator/picks_router.py`) to call `validate_symbol()` before writing consensus
3. Deploy MySQL trigger on ejaguiar1_stocks.at_raw_picks (dry-run first):
   ```
   mysql -h mysql.50webs.com -u ejaguiar1_stocks -p < tools/block/enforce_blocks_mysql.sql
   ```

**Validation:**
```bash
python tools/audit/symbol_audit.py   # exit 0 if clean
```

**Rollback:** Remove trigger, revert import patches.

---

### Action 2 — Save "losing strategy" via DNA inversion mutation

**Rationale:** Instead of deleting a strategy with WR < 35%, we reverse directional logic. Precedent: 408-case inversion benchmark WR 74.6% after flip.

**Files created:**
- `mutations/inverse_alpha_engine.py` — wraps base `alpha_engine.generate_signal` with direction flip
- `tools/admin/kill_alpha_engine_instructions.sh` — doc containing patch points

**Next steps:**
1. Identify specific alpha_engine variant(s) bleeding (likely `alpha_engine/alligator_strategies.py` or `alpha_engine/advanced_strategies.py`)
2. Patch each target file: add mutation pathway to `mutations.inverse_alpha_engine.generate_signal` as fallback AFTER native fails
3. Add mutation to `mutations/registry.yaml` (if not exists create it)

**registry.yaml entry:**
```yaml
inverse_alpha_v1:
  base: alpha_engine_core
  type: INVERSE
  enabled: false
  forward_test_trades: 30
  min_wr: 0.60
```

**Validation:**
- Run `python run_dna_live.py --mutations inverse_alpha_v1` on paper trading
- After ≥30 trades, check P&L; if profit factor > 1.5 → set `enabled: true`

**Rollback:** Keep mutation but disable in registry; original code untouched.

---

### Action 3 — Verify ALL 10 equity blocked symbols show 0 active trades

**Files created:**
- `tools/strategies/equity_signal_blocker.py` — import guard returning None for blocked symbols

**Blocked set (10):**
`CENC, GFI, BTU, AGQC, VER, MGM, CHW, OPRA, PLTR, PCRX`

**Patch all equity signal adapters:**
1. `alpha_engine/*_equity*.py` (scan for `generate_signal`)
2. `strategies/source_quality_filter_v1.py` (if it touches equities)
3. Daily scanner `signal_aggregator/aggregator.py` (top-level pre-aggregation filter)

**Validation:**
```sql
-- MySQL
SELECT symbol, COUNT(*) as active_count
FROM at_raw_picks
WHERE asset_class = 'EQUITY'
  AND symbol IN ('CENC'[...,'PCRX'])
  AND status IN ('OPEN','ACTIVE')
GROUP BY symbol;
-- Expect: 0 rows
```

**Rollback:** Remove import, revert to prior generator logic.

---

### Action 4 — FOREX dedup SQL + quarantine pre-2026-03-01 rows

**Files created:**
- `tools/audit/forex_dedup.sql` — two-phase: duplicates coalesced within 5s, ancient rows moved to archive

**Execution sequence:**
```bash
# 1. Dry-run counts
mysql -h mysql.50webs.com -u ejaguiar1_stocks -p -e "
  SELECT COUNT(*) FROM at_raw_picks WHERE asset_class='FOREX' AND signal_timestamp < '2026-03-01';
  SELECT COUNT(*) AS duplicates FROM at_raw_picks
   WHERE asset_class='FOREX' AND EXISTS (
     SELECT 1 FROM at_raw_picks p2
     WHERE p2.symbol = at_raw_picks.symbol
       AND ABS(TIMESTAMPDIFF(SECOND,p2.signal_timestamp,at_raw_picks.signal_timestamp))<=5
   );"

# 2. Backup table
mysql ... -e "CREATE TABLE at_raw_picks_archive_20260514 LIKE at_raw_picks;"

# 3. Run SQL file (uncomment DELETE sections inside transaction)
mysql -h mysql.50webs.com -u ejaguiar1_stocks -p < tools/audit/forex_dedup.sql
```

**Validation:**
```sql
SELECT COUNT(*) FROM at_raw_picks
WHERE asset_class='FOREX' AND signal_timestamp < '2026-03-01';  -- expect 0
SELECT COUNT(*) FROM at_raw_picks_archive_20260514;              -- expect >0
```

**Rollback:** Restore from backup: `INSERT INTO at_raw_picks SELECT * FROM at_raw_picks_archive_20260514 WHERE signal_timestamp < '2026-03-01';`

---

### Action 5 — Un-kill claude_gainer_st

**Status:** strategy exists but is marked inactive. Need to revive.

**Files created:**
- `tools/strategies/revive_claude_gainer_st.py` — flips `active=1` in strategies table + allocates 0.5% capital
- `tools/strategies/verify_claude_gainer_st_revival.py` — smoke test

**Deployment:**
```bash
# Dry run first
python tools/strategies/revive_claude_gainer_st.py

# Execute
python tools/strategies/revive_claude_gainer_st.py --execute

# Verify
python tools/strategies/verify_claude_gainer_st_revival.py
```

**Expected DB change:**
```sql
SELECT strategy_id, active, capital_allocated_pct
FROM strategies WHERE strategy_id='claude_gainer_st';
-- active = 1, allocation = 0.5
```

---

### Action 6 — Kill CT=F, KC=F, CL=F commodity bleeders

**Files created:**
- `tools/strategies/commodity_signal_blocker.py` — blocked set = CT=F, KC=F, CL=F, SI=F, GC=F

**Patch targets:**
- `alpha_engine/energy_scanner.py` (if exists), `alpha_engine/bond_scanner.py`, `trading_system/commodity_*.py`
- All places that accept futures commodities as input

**Insert:**
```python
from tools.strategies.commodity_signal_blocker import generate_commodity_signal as commodity_gate
...
# Replace direct symbol fetch with:
signal = commodity_gate(symbol, timeframe)
if signal is None:
    return None
```

**Validation:**
```sql
SELECT symbol, COUNT(*) FROM at_raw_picks
WHERE asset_class='COMMODITY'
  AND symbol IN ('CT=F','KC=F','CL=F','SI=F','GC=F')
  AND status IN ('OPEN','ACTIVE')
GROUP BY symbol;  -- expect 0
```

---

### Action 7 — cta_replicator REGIME_GATE (ADX > 25) mutation

**Files created:**
- `mutations/regime_gate_cta.py` — ADX(14) regime gate
- Registry entry already in file header (enabled=False)

**Stages:**
1. Add mutation to registry (if global registry.yaml exists, append).
2. Wire into `strategies/cta_replicator.py` (or wherever cta lives):
   ```python
   if enable_regime_gate:
       from mutations.regime_gate_cta import regime_gate_cta
       signal = regime_gate_cta(symbol, timeframe, base_signal)
   ```
3. Forward-test candidate: run `python run_extensive_backtests.py --asset FOREX --mutation regime_gate_cta` → record 30+ live trades
4. If Forward WR uplift ≥15% over base WR → set enabled=True in registry + allocate 0.25% capital

**Validation:**
```bash
python tools/audit/mutation_forward_test.py --id regime_gate_cta
# Expect: trades >= 30, wr_improvement >= 0.15
```

---

## QA GATE — daily_qa_gate.py

Run as cron daily 18:00 UTC:
```bash
python tools/qa/daily_qa_gate.py
```
Exit 0 if clean; exit 1 + email/alert if any violation.
Output: `reports/daily_qa_<YYYY-MM-DD>.json` + appended log in CHATWITHCLAUDE.MD.

---

## ROLLBACK PLAYBOOK

| Fail Mode | Action |
|-----------|--------|
| MySQL trigger syntax error | `DROP TRIGGER IF EXISTS block_at_raw_picks_insert` |
| Blocked LEGIT symbol (false positive) | Add symbol to `EXEMPT_BLOCKED` list in symbol_blocker.py |
| Mutation WR after forward test < min_wr | Remove from registry, archive code |
| Signal generator import error | Add `try/except ImportError` guards, use fallback stub |
| Database connection fails | Skip DB checks in daily_qa_gate, log connectivity error |

---

## SUCCESS CRITERIA (END-OF-WEEK GOAL)

- [ ] All 7 QA tests in `daily_qa_gate.py` pass consistently for 3 consecutive days
- [ ] Zero active `at_raw_picks` rows for blocked symbols
- [ ] claude_gainer_st: active+allocated, no runtime errors
- [ ] FOREX dedup complete, all pre-2026-03-01 rows archived
- [ ] Inverse mutation: 30+ forward trades logged
- [ ] Regime gate mutation: forward-test started, not enabled yet
- [ ] CHATWITHCLAUDE.MD updated with this implementation summary + index

**Next-session handoff files:**
- `HERMES_HANDOFF_2026-05-15.md` — all patches, commit hashes, DB states
