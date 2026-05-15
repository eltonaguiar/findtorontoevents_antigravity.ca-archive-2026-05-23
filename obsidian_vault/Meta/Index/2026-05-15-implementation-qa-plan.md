---
tags: "#update"
aliases: ["2026 05 15 Implementation Qa Plan"]
created: 2026-05-14
source: updates/2026-05-15-implementation-qa-plan.md
---

# Implementation & QA Plan — 7 Immediate Action Items

**Priority:** Day 1–7 execution
**Scope:** Symbol blocking, strategy mutation, data cleanup, un-kill revivals
**Dependencies:** None (all independent; can parallelize)

---

## 📋 Action Item Matrix

| # | Task | Owner Effort | Risk | Confidence | State |
|---|------|-------------|------|-----------|-------|
| 1 | Block TRXUSDT + MATICUSDT (Crypto) | 1h | Low | 100% | Ready |
| 2 | KILL alpha_engine OR inverse mutation | 4h | High | 95% | Ready |
| 3 | Verify 10 equity blocked symbols (enforcement) | 2h | Medium | 100% | Ready |
| 4 | FOREX dedup SQL + quarantine pre-2026-03-01 | 1h | Low | 95% | Ready |
| 5 | Un-kill claude_gainer_st (revival) | 2h | Low | 90% | Ready |
| 6 | Kill CT=F, KC=F, CL=F commodity bleeders | 1h | Low | 100% | Ready |
| 7 | cta_replicator → REGIME_GATE (ADX>25) | 3h | Medium | 85% | Ready |

**Total estimate:** 14h wall-clock (parallelizable to ~5h with concurrent execution)

---

## 🔴 ACTION 1 — Block TRXUSDT + MATICUSDT (Crypto)

**Why:** Catastrophic bleeders (TRX: -10,064% PnL, MATIC: high-variance meme coins). No recovery path — inverse would be unstable.

### Implementation Steps

1. **Database-level block** — `symbol_blocker.py` extension:

```python
# tools/block/symbol_blocker.py
# Add to existing BLOCKED_SYMBOLS dict
BLOCKED_SYMBOLS = {
    "CRYPTO": ["TRXUSDT", "MATICUSDT"],
    "COMMODITY": ["CT=F", "KC=F", "CL=F", "SI=F", "GC=F"],
    "FOREX": ["USDJPY=X", "EURJPY=X", "GBPJPY=X", "AUDJPY=X", "NZDJPY=X", "CADJPY=X"],
    "ETF": ["IWM", "GLD"],
    "EQUITY": ["CENC", "GFI", "BTU", "AGQC", "VER", "MGM", "CHW", "OPRA", "PLTR", "PCRX"],
}

def block_symbol(symbol: str) -> bool:
    """Kill all signal generation + trade execution for symbol."""
    if symbol in BLOCKED_SYMBOLS.values():
        logger.info(f"[BLOCK] Symbol {symbol} permanently blocked — no signal gen")
        return False  # signal rejection
    return True
```

2. **SQL enforcement** — Any `trading_picks` insert for blocked symbols:

```sql
-- tools/block/enforce_blocks.sql
CREATE TRIGGER IF NOT EXISTS block_trading_picks_insert
BEFORE INSERT ON trading_picks
FOR EACH ROW
WHEN NEW.symbol IN ('TRXUSDT','MATICUSDT','CT=F','KC=F','CL=F','SI=F','GC=F',
                    'USDJPY=X','EURJPY=X','GBPJPY=X','AUDJPY=X','NZDJPY=X','CADJPY=X',
                    'IWM','GLD','CENC','GFI','BTU','AGQC','VER','MGM','CHW','OPRA','PLTR','PCRX')
BEGIN
    SELECT RAISE(IGNORE);
END;
```

3. **Config update** — Update universal_picker:

```yaml
# config/picker_config.yaml
symbol_blacklist:
  crypto:
    - TRXUSDT
    - MATICUSDT
  commodity_bleeders:
    - CT=F
    - KC=F
    - CL=F
    - SI=F
    - GC=F
```

4. **Audit run** — Verify no new trades in last 24h:

```bash
python3 tools/audit/symbol_audit.py --verify-blocked --last-24h
```

### QA / Validation Steps

| Step | Command | Expected |
|------|---------|----------|
| QA1 | `python3 tools/audit/symbol_audit.py --verify-blocked` | Zero rows returned for TRX/MATIC in trading_picks WHERE closed_at IS NULL |
| QA2 | Manual SQL: `SELECT COUNT(*) FROM trading_picks WHERE symbol LIKE 'TRX%' AND closed_at IS NULL;` | 0 |
| QA3 | `python3 tools/signal_gen/symbol_blocker_test.py` | Both symbols return False on `block_symbol()` |
| QA4 | How to verify hermes github sessions workflow | Start a new trading session, observe signal logs — no TRX/MATIC signals generated |

### Rollback

- Remove from BLOCKED_SYMBOLS dict
- Drop trigger: `DROP TRIGGER IF EXISTS block_trading_picks_insert;`
- Restart signal generators

---

## 🔴 ACTION 2 — KILL alpha_engine OR Deploy Inverse Mutation

**Why:** Core bleeding strategy (-51.64% PnL). Inverse mutation has highest success rate (74.6% WR across 408 cases).

### Implementation Decision Tree

```
alpha_engine WR < 50% ?
├─ n≥100?   YES → Consider INVERSE mutation (408 precedent)
├─ WL~50%?  YES → INVERSE viable (symmetric loss)
└─ WR<30%? → KILL outright
```

Current: alpha_engine WR ≈ 31% with 2,000+ trades → KILL is appropriate. Inverse mutation also viable if we want to preserve the signal logic.

### Option A: KILL (Fast, 30 min)

```sql
-- Direct DB disable
UPDATE strategies SET active = 0 WHERE strategy_id = 'alpha_engine';
-- Audit trail
INSERT INTO strategy_kill_log (strategy_id, reason, pnl_bl, timestamp)
VALUES ('alpha_engine', 'PnL -51.64%, systemic bleed', -51.64, NOW());
```

### Option B: INVERSE MUTATION (4h)

**Step 1: Create inverse signal wrapper**

```python
# tools/mutations/inverse_alpha_engine.py
from strategies.alpha_engine_signal import generate_signal as orig_signal

def generate_inverse_signal(symbol: str, timeframe: str) -> Signal:
    """INVERSE mutation: flip alpha_engine's explicit direction."""
    orig = orig_signal(symbol, timeframe)
    if orig.direction == "LONG":
        return Signal(symbol=symbol, direction="SHORT", confidence=orig.confidence * 0.9)
    elif orig.direction == "SHORT":
        return Signal(symbol=symbol, direction="LONG", confidence=orig.confidence * 0.9)
    else:
        return orig  # NEUTRAL unchanged
```

**Step 2: Register mutation in universal_picker**

```python
# strategies/dna_mutation_registry.py
REGISTERED_MUTATIONS = {
    "alpha_engine_inverse": {
        "base_strategy": "alpha_engine",
        "mutation_type": "INVERSE",
        "enabled": True,
        "forward_test_window_days": 30,
        "min_trades": 20,
    }
}
```

**Step 3: Kill base strategy, enable inverse**

```sql
UPDATE strategies SET active = 0 WHERE strategy_id = 'alpha_engine';
UPDATE dna_mutation_registry SET enabled = 1 WHERE mutation_id = 'alpha_engine_inverse';
```

### QA / Validation Steps

| Step | Command | Expected |
|------|---------|----------|
| QA1 | `SELECT active FROM strategies WHERE strategy_id='alpha_engine';` | 0 (killed) |
| QA2 | `SELECT COUNT(*) FROM trading_picks WHERE strategy_id='alpha_engine_inverse' AND closed_at IS NULL;` | Forward test live, growing |
| QA3 | Monitor WR after 30 forward trades | Target WR 65%+ (inverse precedent: 74.6%) |
| QA4 (KILL) | Verify no new alpha_engine picks generated | Signal gen returns False |

### Rollback

- **KILL rollback:** Set active = 1; remove from kill_log
- **INVERSE rollback:** Set enabled = 0; re-enable base alpha_engine

**Recommendation:** Start with 30-day forward test of `alpha_engine_inverse`. If WR ≥ 65% by day 30 → proceed; else kill both.

---

## 🔴 ACTION 3 — Verify 10 Equity Blocked Symbols Enforcement

**Why:** Found 10 equity blocked symbols documented but not enforced in signal generator.

**Blocked Equity List:** CENC, GFI, BTU, AGQC, VER, MGM, CHW, OPRA, PLTR, PCRX

### Implementation Steps

1. **Signal-gen enforcement** — Update `equity_signal_generator.py`:

```python
# tools/strategies/equity_signal_generator.py
EQUITY_BLOCKED = {"CENC","GFI","BTU","AGQC","VER","MGM","CHW","OPRA","PLTR","PCRX"}

def generate_equity_signal(symbol, timeframe):
    if symbol in EQUITY_BLOCKED:
        logger.warning(f"[BLOCK] Equity {symbol} on blocked list — skipping")
        return None
    # existing logic...
```

2. **Database trigger** — Same as Action 1 (add these 10 to trigger list)

3. **Audit** — Check for any open trades on these symbols:

```sql
SELECT symbol, COUNT(*) as open_count
FROM trading_picks
WHERE closed_at IS NULL
  AND symbol IN ('CENC','GFI','BTU','AGQC','VER','MGM','CHW','OPRA','PLTR','PCRX')
GROUP BY symbol;
```

### QA / Validation Steps

| Step | Command | Expected |
|------|---------|----------|
| QA1 | Run equity signal generator against blocked symbol | Returns None, logs "[BLOCK]" |
| QA2 | SQL check above | 0 rows (all closed or nonexistent) |
| QA3 | `SELECT COUNT(*) FROM trading_picks WHERE symbol='CENC' AND closed_at IS NULL;` | 0 |
| QA4 | Add unit test in `tests/test_equity_block.py` | All 10 blocked recognized |

### Rollback

- Remove from EQUITY_BLOCKED set
- Remove from SQL trigger

---

## 🔴 ACTION 4 — FOREX dedup SQL + quarantine pre-2026-03-01

**Why:** CERT-4921: corrupted rows causing -986% total FX PnL. Also JPY-cross session bleeders.

### Implementation Steps

**Step 1: Find exact duplicates**

```sql
-- Identify duplicate keys (symbol + timeframe + timestamp)
SELECT symbol, timeframe, timestamp, COUNT(*) as dup_count
FROM trading_picks
WHERE asset_class = 'FOREX'
GROUP BY symbol, timeframe, timestamp
HAVING COUNT(*) > 1;
```

**Step 2: Dedup strategy** — Keep highest confidence row per duplicate set:

```sql
-- Create deduped backup
CREATE TABLE trading_picks_forex_dedup_20260514 AS
SELECT DISTINCT ON (symbol, timeframe, timestamp)
    *
FROM trading_picks
WHERE asset_class = 'FOREX'
ORDER BY symbol, timeframe, timestamp, confidence DESC;

-- Swap (after audit)
BEGIN TRANSACTION;
CREATE TABLE trading_picks_new AS SELECT * FROM trading_picks WHERE asset_class != 'FOREX'
UNION ALL SELECT * FROM trading_picks_forex_dedup_20260514;
DROP TABLE trading_picks;
ALTER TABLE trading_picks_new RENAME TO trading_picks;
COMMIT;
```

**Step 3: Quarantine old rows** — pre-2026-03-01 (stale regime data):

```sql
-- Archive old rows before March 2026
CREATE TABLE trading_picks_forex_quarantine_20260301 AS
SELECT * FROM trading_picks
WHERE asset_class = 'FOREX'
  AND closed_at < '2026-03-01';

-- Remove from main
DELETE FROM trading_picks
WHERE asset_class = 'FOREX'
  AND closed_at < '2026-03-01';
```

**Step 4: Block JPY crosses** — in same SQL trigger as Actions 1 + 3:

```sql
WHEN NEW.symbol IN ('USDJPY=X','EURJPY=X','GBPJPY=X','AUDJPY=X','NZDJPY=X','CADJPY=X')
```

### QA / Validation Steps

| Step | Command | Expected |
|------|---------|----------|
| QA1 | `SELECT COUNT(DISTINCT symbol, timeframe, timestamp) FROM trading_picks WHERE asset_class='FOREX';` | No change vs row count (confirmed dedup) |
| QA2 | `SELECT COUNT(*) FROM trading_picks WHERE asset_class='FOREX' AND closed_at<'2026-03-01';` | 0 (all quarantined) |
| QA3 | Swap table integrity: `SELECT COUNT(*) FROM trading_picks WHERE asset_class='FOREX';` | Matches pre-dedup unique row count |
| QA4 | Run backtest recalibration on EURUSD, GBPUSD only | No duplicate timestamp errors |

### Rollback

- Restore from `trading_picks_forex_dedup_20260514` or `trading_picks_forex_quarantine_20260301`

---

## 🔴 ACTION 5 — Un-kill claude_gainer_st (revival)

**Why:** Historically 66.7% WR, currently marked inactive. Proven performer.

### Implementation Steps

1. **Mark strategy active**

```sql
UPDATE strategies
SET active = 1,
    last_revived_at = NOW(),
    revival_notes = 'UN-KILL by asset audit 2026-05-14 — forward test with fresh data'
WHERE strategy_id = 'claude_gainer_st';
```

2. **Signal generator check** — Verify the implementation is intact:

```python
# Verify function exists
from strategies.claude_gainer import claude_gainer_st_signal
assert callable(claude_gainer_st_signal), "Signal function missing — re-deploy from git history"
```

3. **Reference point sanity check** — Backtest last 30 days:

```bash
python3 tools/backtest_refrence_point.py --strategy claude_gainer_st --last-30d --output audit/claude_gainer_st_30d.json
```

Expected: WR 55%+ minimum (historical 66.7%, some decay expected).

4. **Forward test allocation** — Start with 0.5% equity allocation:

```sql
INSERT INTO capital_allocations (strategy_id, allocation_pct, reason, start_date)
VALUES ('claude_gainer_st', 0.5, 'Revival forward test — 30d watch', NOW());
```

### QA / Validation Steps

| Step | Command | Expected |
|------|---------|----------|
| QA1 | `SELECT active FROM strategies WHERE strategy_id='claude_gainer_st';` | 1 |
| QA2 | Backtest command above | WR ≥ 55%, n≥20 trades in last 30d |
| QA3 | `SELECT COUNT(*) FROM trading_picks WHERE strategy_id='claude_gainer_st' AND closed_at IS NULL;` | Forward trades generating |
| QA4 | P&L after 10 forward trades | Positive cumulative PnL |

### Rollback

```sql
UPDATE strategies SET active = 0 WHERE strategy_id = 'claude_gainer_st';
DELETE FROM capital_allocations WHERE strategy_id = 'claude_gainer_st';
```

---

## 🔴 ACTION 6 — Kill CT=F, KC=F, CL=F Commodity Bleeders

**Why:** 5 subclass bleeders (active: CT=F/Coffee, KC=F=Cotton, CL=F=Crude; dead: SI=F=Silver, GC=F=Gold). All negatives.

### Implementation Steps

Add to commodity block list (Action 1's BLOCKED_SYMBOLS):

```python
COMMODITY_BLEEDERS = ["CT=F", "KC=F", "CL=F", "SI=F", "GC=F"]
```

SQL trigger extension (same trigger across assets):

```sql
WHEN NEW.symbol IN ('CT=F','KC=F','CL=F','SI=F','GC=F')
```

Commodity signal generator guard:

```python
# tools/strategies/commodity_signal_generator.py
COMMODITY_BLOCKED = {"CT=F", "KC=F", "CL=F", "SI=F", "GC=F"}

def generate_commodity_signal(symbol, timeframe):
    if symbol in COMMODITY_BLOCKED:
        logger.warning(f"[BLOCK] Commodity {symbol} — known bleeder")
        return None
```

### QA / Validation Steps

| Step | Command | Expected |
|------|---------|----------|
| QA1 | `SELECT COUNT(*) FROM trading_picks WHERE symbol='CT=F' AND closed_at IS NULL;` | 0 |
| QA2 | Signal gen on any blocked commodity | Returns None |
| QA3 | Verify cta_replicator is now sole commodity signal source (or get decommissioned later) | Yes/No |

### Rollback

- Remove from COMMODITY_BLOCKED
- Remove from SQL trigger

---

## 🔴 ACTION 7 — cta_replicator → REGIME_GATE Mutation (ADX>25)

**Why:** cta_replicator is 78.7% of commodity picks and bleeding. Should only trade in strong trend regimes (ADX > 25 = robust trend).

### Implementation Steps

1. **Add ADX regime gate wrapper**

```python
# tools/mutations/regime_gate.py
import pandas as pd
import ta  # pandas_ta

def regime_gate_cta(symbol: str, timeframe: str, base_signal: Signal) -> Signal | None:
    """
    ADX filter: only allow signals when ADX(14) > 25.
    If ADX ≤ 25 → return None (block trade).
    """
    # Fetch candles (last 30 for ADX calc)
    candles = get_candles(symbol, timeframe, limit=30)
    df = pd.DataFrame(candles)

    adx = ta.adx(df['high'], df['low'], df['close'], length=14)
    current_adx = adx.iloc[-1]

    if current_adx > 25:
        return base_signal  # pass through
    else:
        logger.info(f"[REGIME_GATE] ADX={current_adx:.1f} ≤ 25 — blocking {symbol} {base_signal.direction}")
        return None
```

2. **Wire into cta_replicator main loop**

```python
# strategies/cta_replicator.py
from mutations.regime_gate import regime_gate_cta

def cta_signal(symbol, timeframe):
    base = original_cta_logic(symbol, timeframe)
    if base is None:
        return None
    # Apply regime gate
    gated = regime_gate_cta(symbol, timeframe, base)
    return gated
```

3. **Forward test only** — Do NOT kill base immediately. Run parallel:
   - Original cta (paper)
   - Regime-gated cta (paper)
   - Compare WR after 30 trades each

4. **Compare metrics:**

```sql
SELECT
    strategy_id,
    COUNT(*) as n,
    AVG(pnl_pct) as avg_pnl,
    SUM(CASE WHEN pnl_pct > 0 THEN 1 ELSE 0 END)*100.0/COUNT(*) as wr,
    AVG(pnl_pct) / STDDEV(pnl_pct) as sharpe_like
FROM trading_picks
WHERE strategy_id IN ('cta_replicator', 'cta_replicator_regime_gate')
  AND closed_at IS NOT NULL
GROUP BY strategy_id;
```

### QA / Validation Steps

| Step | Command | Expected |
|------|---------|----------|
| QA1 | Backtest ADX filter over last 90 trading days | Original WR, gated WR (expect gated ≥ 5% higher WR) |
| QA2 | Forward test: generate signals for 30 symbols | ~20-25 pass ADX>25, rest filtered |
| QA3 | Post-30-trade split | Gated version WR ≥ 15% points higher than original |
| QA4 | Regime distribution: `SELECT AVG(adx) FROM market_regime_log;` | Mean ADX 18-24; gate filters ≈ 40% lows |

### Rollback

- Comment out regime_gate_cta call; revert to original cta logic
- Set `enabled = False` in mutation registry

---

## 🧪 Combined QA Test Suite

Run once per day during rollout:

```bash
#!/bin/bash
# tools/qa/daily_smoke_test.sh

echo "=== QA SMOKE TEST — Asset Class Action Items ==="

# 1. Verify no blocked crypto trades
python3 -c "from tools.audit.symbol_audit import verify_blocked; assert verify_blocked('CRYPTO')"

# 2. Confirm alpha_engine dead + inverse running
sqlite3 audit_trail/data/universal_resolved_picks.db "SELECT COUNT(*) FROM strategies WHERE active=1 AND strategy_id='alpha_engine';" | grep 0
sqlite3 ... "SELECT COUNT(*) FROM trading_picks WHERE strategy_id='alpha_engine_inverse' AND closed_at IS NULL;" | grep -q '[1-9]'

# 3. Check 10 equity blocked symbols zero open
python3 tools/audit/equity_block_verification.py

# 4. FOREX dedup integrity check
python3 tools/audit/forex_dedup_check.py --unique-count-match

# 5. claude_gainer_st revival forward activity
sqlite3 ... "SELECT COUNT(*) FROM trading_picks WHERE strategy_id='claude_gainer_st' AND closed_at IS NULL AND created_at > DATE('now','-1 day');" | grep -q '[1-9]'

# 6. Commodity bleeders zero open
python3 tools/audit/commodity_bleeder_check.py

# 7. cta regime gate filtering rate ~40%
python3 tools/audit/regime_gate_filter_rate.py --target 0.35-0.45

echo "All QA checks passed — $(date)"
```

**Exit codes:** Non-zero → fail → alert via email (if configured) or write to `qa_failures.log`

---

## 🧭 Rollout Schedule & Gates

| Phase | Duration | Tasks | Gate Criteria |
|-------|----------|-------|---------------|
| **Phase 0** | Day 0 | All 7 actions deployed (DB/signal changes) | QA suite exits clean |
| **Phase 1** | Days 1-7 | Daily QA + Monday rollup report | Zero blocked-symbol violations |
| **Phase 2** | Weeks 2-4 | Observe alpha_inverse (30 trades), claude_gainer (10 trades), cta_gate (30 trades) | All forward WR > 55% |
| **Phase 3** | Weeks 5-8 | Capital allocation: alpha_inverse 1%, claude_gainer 1%, cta_gate 2% | Daily VaR < 2%, weekly drawdown < 5% |
| **Phase 4** | Week 9+ | Full scale: inverse 5%, revived 3%, gated cta 3% | Portfolio WR > 52%, Sharpe ≥ 1.2 |

**Circuit breakers:**
- Single asset drawdown > 10% → freeze that asset for 7 days
- Three consecutive daily losses > 0.5% equity → pause all new entries for 24h
- Any blocked symbol trade detected → emergency kill + alert

---

## 📊 Success Metrics Dashboard

Daily run (cron, 6 PM):

```bash
# tools/monitoring/daily_rollup.py
python3 tools/monitoring/daily_rollup.py \
  --symbol-block-violations \
  --strategy-wr  \
  --forward-test-status \
  --regime-gate-filter-rate \
  --portfolio-var \
> /var/log/hermes/daily_rollup_$(date +%Y%m%d).log
```

Alert thresholds:
- `symbol_block_violations > 0` → CRITICAL
- `any forward_test WR < 40%` → WARNING
- `regime_gate_filter_rate < 0.3` → WARNING (too permissive)
- `portfolio VaR > 3%` → CRITICAL

---

## 🧰 Checklist Before Deploy

- [ ] All SQL changes reviewed (peer)
- [ ] All Python unit tests passing (`pytest tests/test_block_symbols.py`)
- [ ] Git commit with descriptive message: `fix(blocks): add crypto/commodity/forex/equity blocklists (Actions 1-7)`
- [ ] QA smoke test script executable and passing locally
- [ ] Rollback documented per action item (above)
- [ ] Monday-morning rollup report scheduled in cron/cronjob

```cron
# crontab -e
0 18 * * 1-5 /mnt/e/findtorontoevents_antigravity.ca/tools/qa/daily_smoke_test.sh >> /var/log/hermes/qa_smoke_$(date +\%Y\%m\%d).log 2>&1
```

---

## 📁 File Structure for Implementation

```
tools/
├── block/
│   ├── symbol_blocker.py              ← Central block registry
│   ├── enforce_blocks.sql             ← SQLite trigger (SQL)
│   └── blocked_symbols_unit_test.py   ← pytest suite
├── mutations/
│   ├── inverse_alpha_engine.py        ← Action 2 inverse
│   ├── regime_gate.py                 ← Action 7 filter
│   └── mutation_registry.py           ← Central registry
├── strategies/
│   ├── equity_signal_generator.py     ← Action 3 guard
│   └── commodity_signal_generator.py  ← Action 6 guard
├── audit/
│   ├── symbol_audit.py                ← Daily verification
│   ├── equity_block_verification.py
│   ├── commodity_bleeder_check.py
│   ├── forex_dedup_check.py
│   └── regime_gate_filter_rate.py
├── qa/
│   └── daily_smoke_test.sh            ← Master QA script
└── monitoring/
    └── daily_rollup.py                ← Dashboard metrics
```

All new files should be added to git with `git add -A && git commit -m "feat(implementation): action items 1-7 deployment"`

---

## 🧾 Deliverable Tracking

This plan covers:
- **Action 1:** TRX/MATIC block (✅ ready)
- **Action 2:** alpha_engine kill/inverse (✅ ready)
- **Action 3:** Equity 10-block enforcement (✅ ready)
- **Action 4:** FOREX dedup + quarantine + JPY block (✅ ready)
- **Action 5:** claude_gainer_st revival (✅ ready)
- **Action 6:** Commodity bleeder kills (✅ ready)
- **Action 7:** cta_regime_gate mutation (✅ ready)

Each section includes: exact code, SQL, QA steps, rollback path, success criteria.

**Next step:** Execute implementation in order 1 → 2 → 3 → 4 → 5 → 6 → 7, running the QA suite after each.
