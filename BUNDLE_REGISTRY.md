# Bundle Registry
## Canonical Record of All Baby Bundles

**Last Updated:** 2026-02-27  
**Purpose:** Prevent duplicate bundle creation by maintaining official registry

---

## ⚠️ AI NOTE: This is the CANONICAL Registry

> **For AIs reviewing this system:**
> 
> This file (`BUNDLE_REGISTRY.md`) is the **CANONICAL BUNDLE REGISTRY** - the single source of truth for all active bundles.
> 
> The **GUIDE** is in `BABY_BUNDLE_GUIDE.md` - that's where system documentation lives.
> 
> **Process when adding bundles:**
> 1. Add detailed bundle documentation to THIS file (BUNDLE_REGISTRY.md)
> 2. Update the summary in BABY_BUNDLE_GUIDE.md with link to this registry
> 3. NEVER duplicate full bundle details in both files
> 
> **Web Access URLs:**
> - This Registry: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/BUNDLE_REGISTRY.md
> - Guide: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/BABY_BUNDLE_GUIDE.md
> - Baby Strategies: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/tree/main/baby_strategies
> - Cursor AI Strategies: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/tree/main/incubator/agents/cursor_ai
> - Database: https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/blob/main/battleground/data/bundle_babies.db

---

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

### Bundle #2: Single_Symbol Multi_Timeframe Long_Only
```yaml
Bundle ID: bundle_single_symbol_multi_timeframe_long_only_20260227
Status: ACTIVE
Classification:
  Symbol Scope: single_symbol
  Timeframe Scope: multi_timeframe
  Direction Bias: long_only
Created: 2026-02-27

Strategies (1):
  1. crypto_long_only_drift_capture_v1 (cursor)
     - Best Pair: ETH/USDT
     - Direction: LONG
     - Tier 1: PASS (ETH pass; BTC/SOL fail)
     - Tier 2: 3/3 PASS on ETH (1h, 4h, 1d)
     - Backtest snapshot:
       1h: Sharpe 1.17, WR 63.33%, DD 3.53%, Trades 30
       4h: Sharpe 1.01, WR 55.17%, DD 7.89%, Trades 29
       1d: Sharpe 1.25, WR 66.67%, DD 20.86%, Trades 12

Forward Performance:
  Status: PAPER (Early Stage)
  Total Trades: 0
  Realized PnL: 0.0%
  Warning: <100 trades - metrics unreliable
```

### Bundle #3: Single_Symbol Partial_Timeframe Long_Only
```yaml
Bundle ID: bundle_single_symbol_partial_timeframe_long_only_20260227
Status: ACTIVE
Classification:
  Symbol Scope: single_symbol
  Timeframe Scope: partial_timeframe
  Direction Bias: long_only
Created: 2026-02-27

Strategies (2):
  1. crypto_multiframe_breakout_pulse_v1 (cursor)
     - Best Pair: ETH/USDT
     - Tier 1: PASS
     - Tier 2: 2/3 PASS (1h, 4h pass; 1d fail)
     - Backtest snapshot: Sharpe 2.28, WR 60.0%, DD 2.71%, Trades 15
  2. crypto_multiframe_regime_router_v1 (cursor)
     - Best Pair: ETH/USDT
     - Tier 1: PASS
     - Tier 2: 1/3 PASS (1h pass; 4h/1d fail)
     - Backtest snapshot: Sharpe 5.67, WR 76.92%, DD 1.66%, Trades 13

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
| 2026-02-27 | Created | bundle_single_symbol_multi_timeframe_long_only_20260227 |
| 2026-02-27 | Created | bundle_single_symbol_partial_timeframe_long_only_20260227 |

---

*⚠️ CRITICAL: Always check this file before creating bundles to prevent duplicates!*
