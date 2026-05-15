---
tags: [audit, auto-kill, success-rate]
created: 2026-05-14
related: [dna-mutation-engine, unkill-vs-kill-taxonomy]
---

# Auto-Kill Success Rate Audit

## Summary

- **Total strategies:** 884
- **Auto-killed:** 11
- **Auto-promoted:** 0
- **Kill rate:** 1.2% (11 / 884)

## Kill Rate Analysis

1.2% kill rate is **suspiciously low**. Possible explanations:

### Hypothesis A: Thresholds Too Conservative

- kill_wr_threshold = 35.0% might be too lenient
- Many strategies with WR 35–40% survive but are actually losing
- **Recommendation:** Lower kill threshold to 30% OR force evaluation at n=20 trades instead of n=10

### Hypothesis B: Many Strategies Insufficient Data

- 884 total, only 11 killed → 873 either haven't reached n=10 evaluation gate OR are stuck in tracking
- **Action:** Force-evaluate all strategies with trades≥10 that are still marked "active"

### Hypothesis C: Kill Logic Not Routed

- Auto-kill thresholds defined but not connected to evaluation workflow
- Strategies accumulate trades but never re-evaluated
- **Action:** Run batch eval job: UPDATE strategies SET status='killed' WHERE (trades>=10 AND wr<35) OR (pnl<-5)

## Breakdown of 11 Killed Strategies

**Available data:** Only counts, not identities.

Need to dig into winners_registry to answer:
- How many killed by WR<35% vs P&L<-5%?
- How many killed on n=10–20 trades (early) vs n=100+ (late)?
- How many were stale-data kills (should have been quarantined not killed)?
- Kill reasons distribution

## Promotions Stuck at Zero

**Possible causes:**
1. Promote thresholds WR>55% AND PnL>5% too strict
2. No strategy has reached both thresholds simultaneously
3. Promote pipeline not implemented (code gap)

**Diagnostic:** Count strategies with WR>55% AND PnL>5% AND trades≥20 that are still active → these should be promoted.

## Recommendations

1. **Lower kill threshold** from 35% to 30% to catch more losers
2. **Raise promote threshold slightly** from 55% to 60% to ensure quality (but then expect fewer promotions)
3. **Implement periodic batch evaluation** (daily cron) to enforce thresholds automatically
4. **Audit kill reasons** — reclassify stale-data kills to "quarantine" not "killed"
5. **Log every threshold crossing** to audit trail

## Action Items

- [ ] Query winners_registry: count(strategies) WHERE trades>=10 AND (wr<35 OR pnl<-5) AND status='active' → should be killed but aren't
- [ ] Query: count(strategies) WHERE wr>55 AND pnl>5 AND trades>=20 AND status='active' → these should be promoted
- [ ] Run forced evaluation batch, update status accordingly
- [ ] Review kill_reasons of 11 killed: how many were truly negative edge vs stale data?

---

*Parent: [[09-ERROR-AUDIT/overview]] — Source: [[winners-registry]]*
