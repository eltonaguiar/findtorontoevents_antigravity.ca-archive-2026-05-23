# Phase 1: Week 1 — Critical Fixes & Validation

**Goal:** Stabilize bleeding strategies, enforce blocks, run forward tests

---

## Schedule

| Day | Task | Status |
|-----|------|--------|
| Mon | BLOCK TRXUSDT/MATICUSDT | ✅ Done Day 1 |
| Mon | KILL alpha_engine (or inverse) | ⏳ Pending |
| Tue | FOREX deduplication script | Todo |
| Tue | cta_replicator REGIME_GATE | Todo |
| Wed | Verify 10 equity blocks | Todo |
| Thu | Forward test inverse_quan_engine_scalp (30d) | Todo |
| Fri | Health dashboard to /audit | Todo |

---

## Deliverables

- [[05-SYMBOLS/blocked-symbols.md]] enforced
- [[03-STRATEGIES/alpha-engine-crisis.md]] resolved
- [[02-ASSET-CLASSES/COMMODITY.md]] tuned

---

## Go/No-Go Decision

✅ GO Week 2 if:
- No alpha_engine or TRX/MATIC trades
- cta_replicator WR ≥50% after 20 trades
- FOREX deduplication succeeded

❌ No-Go if any bleeding continues
