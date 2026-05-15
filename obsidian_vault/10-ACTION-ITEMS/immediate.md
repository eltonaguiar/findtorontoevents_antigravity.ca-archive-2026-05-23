# IMMEDIATE ACTION ITEMS (Next 48 Hours)

**Priority: CRITICAL**

---

## Day 1 - Today

### 🔴 CRYPTO: BLOCK TRXUSDT & MATICUSDT (Permanent)

**Rationale:** TRXUSDT -10,064% PnL, MATICUSDT 0% WR across 424 trades. Both are systemic value-destroyers.

**Implementation:**

```bash
# 1. Update blocked_symbols_config.json
cat > /mnt/c/Users/zerou/crypto_research/database/blocked_symbols_config.json << 'EOF'
{
  "blocked_symbols": {
    "TRXUSDT": {
      "reason": "catastrophic_performance",
      "pnl_total": "-10064.00%",
      "win_rate": "0.00%",
      "trades": 142,
      "blocked_since": "2026-05-14",
      "block_scope": ["spot", "futures", "margin"],
      "block_duration": "permanent"
    },
    "MATICUSDT": {
      "reason": "zero_win_rate",
      "win_rate": "0.00%",
      "trades": 424,
      "blocked_since": "2026-05-14",
      "block_scope": ["spot", "futures"],
      "block_duration": "permanent"
    }
  }
}
EOF
```

```python
# 2. Gate in live_signal_system.py
from crypto_research.database.symbol_blocker import SymbolBlocker
blocker = SymbolBlocker('/mnt/c/Users/zerou/crypto_research/database/blocked_symbols_config.json')

def generate_signals(market_data):
    for asset, data in market_data.items():
        if blocker.is_blocked(asset):
            continue  # Skip permanently
        # ... rest of signal generation
```

**Verification:**
```sql
-- After deployment, query for any signals that tried to trade these
SELECT symbol, COUNT(*) as attempts
FROM unified_prediction_ledger
WHERE symbol IN ('TRXUSDT', 'MATICUSDT')
  AND prediction_time >= NOW() - INTERVAL 1 DAY;
-- Should return 0 rows
```

---

### 🔴 CRYPTO: KILL alpha_engine Strategy

**Rationale:** 34.5% WR, -51.64% PnL on 524 trades. Proven losing.

**Implementation:**

```sql
-- Mark as killed in mutation registry
INSERT INTO mutation_registry (strategy_id, status, killed_at, reason)
VALUES ('alpha_engine', 'KILLED', NOW(), '34.5% WR, -51.64% PnL, 524 trades');
```

```python
# Exclude from active_picks generation
# In alpha_engine/generate_picks.py
if strategy_id == 'alpha_engine':
    return []  # Return empty - disabled
```

**Alternative:** Instead of killing, start inverse mutation (see CRYPTO report). Either path removes the bleeding.

**Verification:**
```bash
# No new alpha_engine picks in upcoming cycle
python3 -c "from alpha_engine.generate_picks import run; print(run())"
# Should show 0 picks or exclude alpha_engine
```

---

### 🟡 EQUITY: Verify 10-Blocked-Symbols Enforcement

**Rationale:** EQUITY is STABLE (267 trades) but kimi_riseoftheclaw alone carries 254% of PnL — single-point risk. 10 symbols are reportedly blocked but enforcement must be verified.

**Implementation:**

```python
# In equity_signal_generator.py
BLOCKED_EQUITY_SYMBOLS = [
    'CENC', 'GFI', 'BTU', 'AGQC',  # Confirmed blocked
    'VER', 'MGM', 'CHW', 'OPRA', 'PLTR', 'PCRX'  # Should verify
]

def generate(symbol, data):
    if symbol in BLOCKED_EQUITY_SYMBOLS:
        return None  # Skip entirely
```

**Verification:**
```sql
SELECT symbol, COUNT(*) as n_signals
FROM unified_prediction_ledger
WHERE asset_class = 'EQUITY'
GROUP BY symbol
ORDER BY n_signals DESC;
-- Ensure blocked symbols show 0 recent signals
```

---

### 🟡 FOREX: Run Corrupted Outcome Deduplication

**Rationale:** -986% total PnL largely caused by duplicated/corrupted outcome rows. Cleanup could rescue performance.

**Implementation:**

```sql
-- Run deduplication script (from CERT-4921 fix)
DELETE fp
FROM forex_picks fp
INNER JOIN (
    SELECT MIN(id) as keep_id, symbol, entry_time
    FROM forex_picks
    GROUP BY symbol, entry_time
    HAVING COUNT(*) > 1
) dup ON fp.symbol = dup.symbol AND fp.entry_time = dup.entry_time
WHERE fp.id NOT IN (dup.keep_id);

-- Count cleanup
SELECT COUNT(*) as rows_removed FROM forex_picks WHERE deleted = 1;
```

**Quarantine old trades:**
```sql
-- Move trades older than 2026-03-01 to quarantine table
INSERT INTO forex_picks_quarantine
SELECT * FROM forex_picks
 WHERE entry_time < '2026-03-01';

DELETE FROM forex_picks WHERE entry_time < '2026-03-01';
```

**Verification:**
```sql
-- Recompute WR
SELECT
    COUNT(*) as trades,
    AVG(CASE WHEN pnl_percent > 0 THEN 1 ELSE 0 END) * 100 as WR,
    SUM(pnl_percent) as total_pnl
FROM audit_trail.universal_resolved_picks
WHERE asset_class = 'FOREX'
  AND prediction_time >= '2026-03-01';
-- Target: WR moves from horrific to +14% recent (per Buffy)
```

---

### 🟢 CRYPTO: UN-KILL claude_gainer_st

**Rationale:** Killed as stale data but actually 66.7% WR on 81 trades — worth reviving with fresh parameters.

**Implementation:**

```python
# 1. Restore from backup/battleground if retired
# 2. Re-run signal generator with latest data
# 3. Validate output with smoke test
from claude_gainer_st import generate_signals
test = generate_signals(lookback_days=7)
assert len(test) > 0, "Signal generator dead"
assert test[0].confidence > 0.6, "Confidence too low"

# 4. Enable in cross_aggregation/super_signals.json
#    Add claude_gainer_st back to aggregator weights
```

**Verification:**
```bash
# After 7 days, check win rate
SELECT
    COUNT(*) as trades,
    SUM(CASE WHEN pnl_percent > 0 THEN 1 ELSE 0 END) * 100.0 / COUNT(*) as WR
FROM unified_prediction_ledger
WHERE strategy = 'claude_gainer_st'
  AND prediction_time >= DATE_SUB(NOW(), INTERVAL 7 DAY);
-- Target WR ≥ 60%
```

---

## Day 2 - Tomorrow

### 🔴 COMMODITY: Kill CT=F, KC=F, CL=F Symbols

**Rationale:** CT=F (8.3% WR, -8.41% PnL), KC=F (8.3%, -6.02%), CL=F (16.7%, -5.25%). Bleeders must be blocked.

**Implementation:**

```json
# commodity_blocklist.json
{
  "blocked_commodities": ["CT=F", "KC=F", "CL=F"],
  "dead_commodities": ["SI=F", "GC=F"]  // Already killed, verify no residual picks
}
```

**Verification:**
```sql
SELECT symbol, COUNT(*) as active_picks
FROM active_picks
WHERE asset_class = 'COMMODITY'
  AND symbol IN ('CT=F', 'KC=F', 'CL=F');
-- Must return 0
```

---

### 🔴 COMMODITY: Tune cta_replicator or Kill

**Rationale:** cta_replicator at 40.8% WR (801 trades) is losing. Needs mutation.

**Action:** Apply REGIME_GATE mutation (only trade in high-trend regimes).

**Recipe:**

```python
class CtaReplicatorRegimeGate:
    def __init__(self, base_cta):
        self.base = base_cta

    def predict(self, data):
        # Only trade when ADX > 25 (strong trend)
        if data['adx'].iloc[-1] < 25:
            return {'direction': 'NEUTRAL', 'skip': True}
        return self.base.predict(data)
```

**Verification:** Forward test 30 days. Expect WR > 55% with fewer trades.

---

### 🟡 BOND: Raise Allocation Thresholds

**Rationale:** n=18 is too thin for live trading.

**Implementation:**

```python
# In capital_allocator.py
BOND_MIN_TRADES = 50  # Was unspecified, now 50
BOND_MIN_WIN_RATE = 0.52
BOND_MIN_PF = 1.8

if (bond_data.n_trades < BOND_MIN_TRADES or
    bond_data.win_rate < BOND_MIN_WIN_RATE):
    allocation = 0  # No capital until threshold met
```

**Verification:**
```python
from capital_allocator import get_allocation
assert get_allocation('BOND') == 0, "BOND allocation should be 0 until n>=50"
```

---

## Ongoing Monitoring (Weekly)

Create a health dashboard:

```sql
-- Asset class health summary
SELECT
    asset_class,
    COUNT(*) as total_trades,
    AVG(win_rate) * 100 as avg_wr,
    SUM(pnl_percent) as total_pnl,
    COUNT(CASE WHEN pnl_percent <= 0 THEN 1 END) as losing_trades
FROM audit_trail.universal_resolved_picks
WHERE prediction_time >= DATE_SUB(NOW(), INTERVAL 30 DAY)
GROUP BY asset_class
ORDER BY total_pnl DESC;
```
