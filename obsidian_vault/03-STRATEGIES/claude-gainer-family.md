---
tags: [strategy-family, claude-gainer, unkill-case-study]
created: 2026-05-14
related: [inverse-strategies, losing-strategy-recovery]
---

# Claude Gainer Family

## Overview

Claude Gainer is a **signal family** within the FindTorontoEvents ecosystem. Multiple variants exist: claude_gainer_st, claude_gainer_1h, claude_gainer_scalp, etc.

## Stale-Kill → Revive Case Study

### Initial Kill

- Strategy: claude_gainer_st
- Reason: Data stale (>90 days old, no recent trades)
- Action: Auto-kill flagged (status transition: active → killed)

### Revival Discovery

- Fresh analysis shows: 66.7% WR on 81 trades
- Classification: **STALE DATA ONLY** — not actually a losing strategy
- Action: Un-kill (status transition: killed → active)

## Lessons Learned

1. **Stale ≠ Dead** — A strategy with no recent trades may simply be dormant, not degraded
2. **Time-based kills need grace periods** — Consider "quarantine" state before kill if last trade >90 days old
3. **Forward test before kill** — Run 30-day forward test on dormant strategies before permanent kill

## Decision Tree for Stale Strategies

```
Strategy with >90 days no trades:
  ├─ Run 30-day forward test replay (use recent market data)
  │   ├─ Forward test WR > 55%? → UN-KILL, return to active
  │   └─ Forward test WR < 40%? → KILL, confirmed degraded
  └─ If forward test unavailable → QUARANTINE 30 days, re-evaluate
```

## Integration with Other Families

- **Inverse claude_gainer variants** also exist:
  - inverse_claude_gainer_1h: 78.7% WR (proven)
- **Fear-greed claude_gainer variants** exist:
  - fear_greed_claude_gainer_st: performance unknown

## Action Items

- [ ] Audit all killed strategies for stale-data false positives
- [ ] Implement quarantine state: >60 days inactive → quarantine (not kill)
- [ ] Forward test all quarantined strategies before final kill decision
- [ ] Document forward test results in strategy performance log

---

*Parent: [[03-STRATEGIES/overview]] — Related: [[inverse-strategies]] (inverse variant exists)*
