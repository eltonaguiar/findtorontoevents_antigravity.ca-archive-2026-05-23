---
tags: [research, dna-mutation, lifecycle, pipeline]
created: 2026-05-14
related: [dna-mutation-engine, winners-registry]
---

# DNA Mutation Lifecycle

## Stages

```
┌──────────────┐
│ 1. GENERATE  │ — Mutation applied to parent, child strategy record created
├──────────────┤
│ 2. TRACK    │ — First 5 trades logged, metrics accumulating
├──────────────┤
│ 3. EVALUATE │ — Post-5-trade checkpoint: check thresholds
├──────────────┤
│ 4. ACT      │ — Route to KILL / PROMOTE / CONTINUE based on metrics
└──────────────┘
```

## Detailed Flow

### Stage 1: GENERATE

**Input:**
- Parent strategy (active or killed)
- Mutation type (INVERSE, WALKFORWARD, PARAMETER_TWEAK, FEAR_GREED_VARIANTS)
- Symbol universe (subject to blacklists)

**Output:**
- New strategy record in Winners Registry
- parent_id set for lineage tracking
- status: active
- fields: created_at, mutation_type, asset_class, symbol_list

### Stage 2: TRACK

Monitor first 5 trades to ensure:
- Executions logged correctly
- Symbol routing respects blacklist
- P&L calculation accurate

**No evaluation yet** — insufficient sample.

### Stage 3: EVALUATE

After 5 trades accumulated → check:

```
IF trades_count ≥ 10:
  IF winrate < 35% OR pnl < -5:
    → ROUTE TO KILL
  ELSE IF winrate > 55% AND pnl > 5:
    → ROUTE TO PROMOTE_QUEUE
  ELSE:
    → CONTINUE TRACKING (more data needed)
```

### Stage 4: ACT

**Kill:**
- status → killed
- kill_reason recorded (e.g., "wr_34.2_pct")
- Archive strategy (no further trades)

**Promote:**
- status → promoted
- promote_go_live flag set
- Schedule production deployment (10% allocation)

**Continue:**
- Keep tracking, re-evaluate at next checkpoint (e.g., every 10 additional trades)

## Lifecycle Duration Estimates

| Stage | Typical Duration |
|-------|------------------|
| GENERATE | Instant |
| TRACK (first 5 trades) | 1–30 days (depends on strategy frequency) |
| EVALUATE → ACT | Immediate after checkpoint |
| KILL | Permanent end |
| PROMOTE | 30-day forward test → then production |

## Current Audit State (2026-05-14)

- **Generated:** 884 total
- **Evaluated:** Unknown how many reached ≥10 trades
- **Killed:** 11
- **Promoted:** 0

**Gap analysis:** 884 - 11 = 873 strategies in CONTINUE or not yet evaluated. Need to force evaluation checkpoint on all strategies with trades≥10.

## Action Items

- [ ] Run batch job: Evaluate all strategies with trades≥10 but status=active
- [ ] Update winners_registry: set evaluation_timestamp, status, reason
- [ ] Quarantine strategies with trades 5–9 (insufficient data) — flag as "pending_eval"
- [ ] Create lifecycle dashboard: pie chart of status distribution (active, killed, promoted, pending)

---

*Parent: [[01-ARCHITECTURE/dna-mutation-engine]]*
