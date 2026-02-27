# Bundle Registry
## Canonical Record of All Baby Bundles

**Last Updated:** 2026-02-27  
**Purpose:** Prevent duplicate bundle creation by maintaining official registry

---

## Active Bundles

### Bundle #1: Single_Symbol Single_Timeframe Long_Only
```yaml
Bundle ID: bundle_single_symbol_single_timeframe_long_only_20260227
Status: ACTIVE
Classification:
  Symbol Scope: single_symbol
  Timeframe Scope: single_timeframe
  Direction Bias: long_only
Created: 2026-02-27

Strategies (3):
  1. crypto_multiframe_breakout_pulse_v1 (cursor)
     - Best: SOL/USDT 1h
     - Backtest: Sharpe 5.41, WR 83.3%, DD 4.5%
     
  2. nylondon_flow_session_momentum_v1 (cursor)
     - Best: SOL/USDT 1h
     - Backtest: Sharpe 4.47, WR 78.6%, DD 5.7%
     
  3. crypto_multiframe_regime_router_v1 (cursor)
     - Best: ETH/USDT 1h
     - Backtest: Sharpe 4.41, WR 66.7%, DD 1.1%

Forward Performance:
  Status: PAPER (Early Stage)
  Total Trades: 0
  Realized PnL: 0.0%
  Warning: <100 trades - metrics unreliable
```

---

## Reserved Bundle Slots

The following bundle classifications are RESERVED but not yet created:

| Classification | Symbol Scope | Timeframe | Direction | Status |
|----------------|--------------|-----------|-----------|--------|
| Multi_Symbol Multi_Timeframe Both | multi_symbol | multi_timeframe | both | RESERVED |
| Single_Symbol Multi_Timeframe Long_Only | single_symbol | multi_timeframe | long_only | RESERVED |
| Broad Single_Timeframe Both | broad | single_timeframe | both | RESERVED |
| Multi_Symbol Single_Timeframe Short_Only | multi_symbol | single_timeframe | short_only | RESERVED |

---

## Before Creating a New Bundle

**CHECKLIST:**
- [ ] Search this file for existing bundle with same classification
- [ ] Verify no bundle exists with identical (symbol × timeframe × direction) combo
- [ ] Query database: `SELECT * FROM bundle_babies WHERE symbol_scope='X' AND timeframe_scope='Y' AND direction_bias='Z'`
- [ ] If bundle exists with same classification, ADD strategies to existing bundle instead
- [ ] Only create new bundle if classification combination is unique

---

## Duplicate Detection Query

```sql
-- Run this before creating any bundle
SELECT bundle_id, name, strategy_names 
FROM bundle_babies 
WHERE symbol_scope = ? 
  AND timeframe_scope = ? 
  AND direction_bias = ?;
```

If returns 1+ rows → Bundle exists, add strategies to existing  
If returns 0 rows → Safe to create new bundle

---

## Classification Definitions

### Symbol Scope
| Value | Definition | Min Symbols |
|-------|------------|-------------|
| `single_symbol` | Works on exactly 1 symbol | 1 |
| `multi_symbol` | Passes on BTC/ETH/SOL (Tier 1) | 3 |
| `broad` | Passes on 4+ symbols | 4+ |

### Timeframe Scope
| Value | Definition | Pass Criteria |
|-------|------------|---------------|
| `single_timeframe` | Only passes 1 timeframe | 1 of 3 (1h/4h/1d) |
| `partial_timeframe` | Passes 2 timeframes | 2 of 3 |
| `multi_timeframe` | Passes all 3 (Tier 2) | 3 of 3 |

### Direction Bias
| Value | Definition |
|-------|------------|
| `long_only` | Only LONG signals |
| `short_only` | Only SHORT signals |
| `both` | LONG and SHORT signals |

---

## Bundle Naming Convention

```
bundle_{symbol_scope}_{timeframe_scope}_{direction_bias}_{YYYYMMDD}
```

Example: `bundle_single_symbol_single_timeframe_long_only_20260227`

---

## Database Schema Reference

```sql
CREATE TABLE bundle_babies (
    bundle_id TEXT PRIMARY KEY,
    name TEXT,
    symbol_scope TEXT,
    timeframe_scope TEXT,
    direction_bias TEXT,
    strategy_names TEXT,  -- JSON array
    best_symbol TEXT,
    best_timeframe TEXT,
    best_direction TEXT,
    backtest_sharpe REAL,
    backtest_win_rate REAL,
    backtest_max_dd REAL,
    backtest_trades INTEGER,
    backtest_total_return REAL,
    forward_status TEXT,
    forward_sharpe REAL,
    forward_win_rate REAL,
    forward_max_dd REAL,
    forward_trades INTEGER,
    forward_realized_pnl REAL,
    forward_unrealized_pnl REAL,
    max_concurrent_trades INTEGER,
    last_updated TEXT,
    created_at TEXT
);
```

---

## Change Log

| Date | Action | Bundle ID |
|------|--------|-----------|
| 2026-02-27 | Created | bundle_single_symbol_single_timeframe_long_only_20260227 |

---

*⚠️ CRITICAL: Always check this file before creating bundles to prevent duplicates!*
