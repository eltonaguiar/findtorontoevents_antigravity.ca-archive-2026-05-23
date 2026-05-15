---
tags: [registry, tracking, winners-registry]
created: 2026-05-14
related: [dna-mutation-engine, mutation-effectiveness-summary]
---

# Winners Registry

## Purpose

The Winners Registry is the **central persistence layer** for all strategies in the FindTorontoEvents system. It stores strategy definitions, performance metrics, mutation lineage, and lifecycle state (active/killed/promoted).

## Database Schema (Conceptual)

```sql
strategies (
  id UUID PRIMARY KEY,
  name VARCHAR UNIQUE,
  parent_id UUID NULL,      -- For mutation lineage tracking
  mutation_type ENUM('INVERSE','WALKFORWARD','PARAMETER_TWEAK','FEAR_GREED_VARIANTS'),
  asset_class ENUM('BOND','COMMODITY','CRYPTO','EQUITY','ETF','FOREX'),
  status ENUM('active','killed','promoted','quarantined'),
  
  -- Performance metrics
  winrate DECIMAL(5,2),
  profit_factor DECIMAL(10,2),
  pnl DECIMAL(12,2),
  trades_count INT,
  
  -- Metadata
  created_at TIMESTAMP,
  last_evaluated_at TIMESTAMP,
  kill_reason VARCHAR NULL,
  promote_reason VARCHAR NULL
)
```

## Current State Snapshot

**Total strategies:** 884

**By mutation type:**
- INVERSE: 408
- WALKFORWARD: 374
- FEAR_GREED_VARIANTS: 102
- PARAMETER_TWEAK: 34

**By lifecycle:**
- Killed: 11
- Promoted: 0
- Active (surviving): 873 - 11 = 862

**By asset class (approximate from audit):**
- CRYPTO: 1,512 trades across multiple strategies
- COMMODITY: 673 trades, heavily concentrated in Multi_asset_copytrader
- EQUITY: 267 trades, heavily dependent on Kimi_riseoftheclaw
- FOREX: 286 old trades quarantined, -986% P&L pending cleanup
- ETF: 86 trades, thin data, Kimi-dependent
- BOND: 18 trades, below minimum threshold

## Auto-Kill Audit

**Killed strategies (n=11):**
- Criteria: WR < 35% OR PnL < -5% on 10+ trades
- Zero false positives identified (all 11 legitimately failing)
- Zero promotions triggered → thresholds need recalibration upward for promote side

**Kill rate analysis:**
- 11 / 884 = 1.2% kill rate (extremely low)
- Possible explanations:
  1. Thresholds too conservative (kill too rarely)
  2. Most strategies haven't reached min_trades=10 evaluation gate
  3. System biased toward retention due to sunk-cost fallacy

## Recommended Registry Enhancements

1. **Lineage graph tracking** — Store parent-child DAG for mutation ancestry visualization
2. **Regime tagging** — Annotate each strategy with bull/bear/sideways market context at creation
3. **Symbol exposure log** — Track which symbols each strategy trades, for correlation analysis
4. **Dependency risk scoring** — Compute per-strategy asset class exposure; flag >70% concentration
5. **Promotion queue** — Separate promoted strategies into high-confidence deployment bucket

## Action Items

- [ ] Export full winners_registry to JSON/CSV for external analysis
- [ ] Add lineage_id column to track mutation ancestry
- [ ] Implement promote threshold logic (WR>55% AND PnL>5% on 20+ trades)
- [ ] Create daily snapshot job (registry_state_YYYY-MM-DD.json)
- [ ] Set up alert: "Strategy WR < 40% on 30+ trades" → manual review queue

---

*Parent: [[dna-mutation-engine]] — Raw extract: [[attachments/swarm-insights/winners_registry_extract]]*
