---
tags: [research, taxonomy, unkill-kill]
created: 2026-05-14
related: [losing-strategy-recovery, auto-kill-success-rate]
---

# Unkill vs Kill Taxonomy

## Purpose

Define precise criteria distinguishing **recoverable strategies** ( worthy of unkill or mutation) from **terminal strategies** (automatic kill).

## Two Axes of Classification

Strategies positioned on two dimensions:

### Axis 1: Edge Strength (Signal Quality)

| Level | Win Rate | P&L | Interpretation |
|-------|---------|-----|----------------|
| Strong positive | WR > 60% | P&L > +15% | Already winning, keep |
| Marginal positive | WR 55–60% | P&L +5 to +15% | Nearly there, threshold tweak maybe |
| Random (null) | WR 45–55% | P&L -5% to +5% | No edge, likely noise |
| Marginal negative | WR 35–45% | P&L -5% to -15% | Weak edge, salvageable via mutation |
| Strong negative | WR < 35% | P&L < -15% | Clear loser, kill or invert |

### Axis 2: Data Freshness (Recency)

| Recency | Last Trade | Action |
|---------|------------|--------|
| Fresh | <30 days | Trust metrics |
| Stale | 30–90 days | Forward test before decision |
| Ancient | >90 days | Kill unless forward test resurrects |

## Decision Matrix

| Edge \ Recency | Fresh (<30d) | Stale (30–90d) | Ancient (>90d) |
|----------------|--------------|----------------|----------------|
| **Strong +** | Keep | Extend forward test | Revive if valid |
| **Marginal +** | Threshold tweak | Re-evaluate | Revive if tweaked |
| **Random** | Kill (no edge) | Kill (likely degraded) | Kill |
| **Marginal -** | Try inverse | Inverse after forward test | Inverse mutant |
| **Strong -** | Kill or invert immediately | Kill (already negative) | Kill (beyond recovery) |

## Colony Case: claude_gainer_st

- Original classification: **Killed (ancient, stale data)**
- Forward test result: WR 66.7% (strong positive)
- Action: **UN-KILL** → revived

**Lesson:** Ancient data ≠ dead strategy if underlying logic still valid.

## Colony Case: alpha_engine

- Edge: Strong negative (34.5% WR, -51.64% P&L) — fresh data
- Action: **INVERT** (not unkill), because edge is negative, not stale

## Colony Case: cta_replicator

- Edge: Marginal negative (40.8% WR) — fresh data
- Additional signal: Regime-dependent (likely)
- Action: **REGIME_GATE** first, reassess

## Operational Definitions

**"Kill"** — Auto-kill triggered, status → killed, strategy archived. Possible resurrection only via NEW MUTATION (create child, don't revive parent).

**"Unkill"** — Revive strategy from killed state, status → active. Only valid if kill reason was "stale_data" and forward test passes.

**"Rehab"** — Apply mutation (inverse, threshold_tweak, regime_gate) to existing strategy to generate improved child; parent may be killed or kept.

## Audit Questions

1. How many of 11 killed were stale-data false positives? → Need audit of kill_reasons
2. How many marginal-negative strategies could be inverted vs must be killed?
3. Is there a "zombie" population (ancient, no trades, but still technically active)? → should be purged

---

*Parent: [[10-ACTION-ITEMS/immediate]] — Related: [[07-PERFORMANCE-INSIGHTS/losing-strategy-recovery-tracking]]*
