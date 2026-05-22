# Hourly Audit — 2026-05-22 06Z

**Generated:** 2026-05-22T06:xx UTC  
**Dashboard snapshot:** `2026-05-22T02:19:15Z` ⚠️ STALE — age ~232 min (~3.9h) at audit time  
**Refs:** issues #685 #686 #693 | previous audit PR #1310 (merged this cycle)

> **Data quality note:** The cron refresh has not fired since 02:19Z. Numbers below are identical to the 03Z/04Z/05Z audit reports. No new real-world signal can be extracted this cycle. Delta computation is against the issue #686 baseline (2026-05-02).

---

## 1 — Dashboard Refresh Status

| Field | Value |
|-------|-------|
| `generated_at` | `2026-05-22T02:19:15.549944+00:00` |
| `repo_sha` | `3632bdc9767b3c1af1d1de6505af58f3abe74ac7` |
| Age at audit | ~232 min (3.9h) |
| Stale? | **YES** — 4th consecutive audit on same snapshot |
| `data_freshness.stale_warning` | present in payload |

---

## 2 — Per-Asset PF/WR (24h / 7d / 30d)

Source: `picks.recent_closed` (n=3,500), computed from `closed_at` timestamps against UTC 06:xx.

| Class | PF (24h) | WR (24h) | n (24h) | PF (7d) | WR (7d) | n (7d) | PF (30d) | WR (30d) | n (30d) | Status |
|-------|----------|----------|---------|---------|---------|--------|----------|----------|---------|--------|
| **CRYPTO** | 1.386 | 47.8% | 159 | 1.256 | 47.9% | 987 | 1.294 | 46.3% | 2780 | Stable ✅ |
| **EQUITY** | 1.678 | 55.6% | 9 | **0.755** | **35.6%** | 45 | 1.379 | 42.3% | 142 | 7d sub-T2 ⚠️ |
| **FOREX** | 1.520 | 50.0% | 8 | 1.442 | 36.4% | 11 | 2.591 | 48.9% | 94 | Recovery holds ✅ |
| **COMMODITY** | 1.933 | 33.3% | 3 | **0.246** | **11.4%** | 35 | 0.943 | 40.5% | 79 | CRITICAL ⚠️⚠️ |
| **ETF** | 0.000 | 0.0% | 2 | 0.884 | 8.3% | 12 | 2.248 | 58.9% | 56 | 7d thin |
| **BOND** | 0.000 | 0.0% | 1 | 0.000 | 0.0% | 5 | 0.000 | 0.0% | 5 | n too thin |

### asset_class_health (rolling, from payload)

| Class | PF | WR | n |
|-------|----|----|---|
| CRYPTO | 1.355 | 48.2% | 1085 |
| EQUITY | 0.921 | 36.4% | 55 |
| FOREX | 3.406 | 53.8% | 156 |
| COMMODITY | 1.296 | 50.8% | 61 |
| FUTURES | 0.956 | 16.7% | 12 |
| BOND | 0.000 | 0.0% | 7 |

---

## 3 — Delta vs Baselines

### vs Issue #686 baseline (2026-05-02)

| Class | Metric | Baseline | Current | Delta | Direction |
|-------|--------|----------|---------|-------|-----------|
| CRYPTO | PF 24h | 2.65 | 1.386 | −1.26 | ↓ (regime normalized) |
| CRYPTO | PF 7d | 1.21 | 1.256 | +0.05 | ↑ stable |
| EQUITY | PF 7d | 0.87 | 0.755 | −0.12 | ↓ further decline |
| EQUITY | PF 30d | 1.41–2.18 | 1.379 | −0.03–−0.80 | ↓ |
| FOREX | PF 7d | 0.14 | 1.442 | **+1.30** | ↑ post-PR-#687 recovery ✅ |
| COMMODITY | PF 30d | 1.78 | 0.943 | −0.84 | ↓ deteriorating |

### vs Previous hour (05Z)

All metrics identical — same stale snapshot. No delta to report.

---

## 4 — COMMODITY Deep-Dive (7d, n=35)

COMMODITY 7d PF=0.246 / WR=11.4% is the most critical finding. Strategy attribution:

| Strategy | n (7d) | WR | PF | Gate (n≥20) |
|----------|--------|----|----|-------------|
| `futures_momentum` | 17 | 11.8% | 0.087 | 3 trades from gate |
| `cftc_cot_commercial_signal` | 16 | 12.5% | 0.409 | 4 trades from gate |
| `futures_bb_mean_reversion` | 2 | 0.0% | 0.000 | n too thin |

Top losing symbols (7d):

| Symbol | n | WR | Sum PnL% |
|--------|---|----|----------|
| CT=F (Cotton) | 14 | 21.4% | −24.55% |
| SI=F (Silver) | 9 | 0.0% | −39.82% |
| PL=F (Platinum) | 6 | 0.0% | −18.00% |
| ZW=F (Wheat) | 3 | 0.0% | −13.37% |
| KC=F (Coffee) | 2 | 0.0% | −10.46% |

**Interpretation:** `futures_momentum` and `cftc_cot_commercial_signal` are both approaching the n=20 kill gate but have NOT crossed it yet. Per CLAUDE.md §"Strategy demotion" — no kill action until n≥20 AND 3-AI consensus. Both strategies are FINDING-59 (continuing from prior audits).

**New: SI=F (Silver) at 0% WR / n=9 + PL=F 0% / n=6** — neither meets the n=20 gate for symbol-level block, but the pattern warrants attention next cycle.

---

## 5 — Mutation Analysis Findings

Full output from `python tools/mutation_analysis.py --json`:

### Axis 1: Direction-flip candidates

| Strategy | LONG WR | n(LONG) | SHORT WR | n(SHORT) | Spread | Action |
|----------|---------|---------|----------|----------|--------|--------|
| `ig_contrarian_sentiment` | 16.5% | 200 | 60.3% | 58 | 44pp | LONG-only mutation needed |
| `myfxbook_retail_contrarian` | 13.7% | 124 | 50.0% | 14 | 36pp | LONG-only mutation needed |
| `quan_engine_swing` | 26.0% | 104 | 60.0% | 5 | 34pp | SHORT-only n too thin |
| `cta_cross_asset_tsmom` | 29.4% | 85 | 49.7% | 179 | 20pp | Monitor |

### Axis 3: Symbol-allowlist candidates

| System | Worst symbols | WR | n | Action |
|--------|---------------|----|---|--------|
| `rapid_fire` | UUSDT, ESPUSDT | 0%, 0% | 34, 5 | UUSDT meets n≥20 gate → sandbox block candidate |
| `cta_replicator` | NG=F, ZC=F | 0%, 0% | 24, 8 | NG=F meets n≥20 → sandbox block candidate |

### PF<0.5 + n≥20 across full closed set

**None found.** Clean scan — no new auto-kill triggers.

---

## 6 — New Findings for Issue #686

**FINDING-NEW-01: `rapid_fire` UUSDT 0% WR on n=34 — symbol block candidate**
- System: `rapid_fire` (CRYPTO)
- UUSDT: n=34, WR=0%, avg −0.17%
- Gate met: n≥20 ✅, WR<35% ✅, pattern matches existing symbol kills (quan_engine HYPEUSDT killed PR #694)
- Action: propose `BLOCKED_STRATEGY_SYMBOL_PAIRS += ("rapid_fire", "UUSDT")` pending 3-AI consensus

**FINDING-NEW-02: `cta_replicator` NG=F 0% WR on n=24 — COMMODITY symbol drag**
- System: `cta_replicator`, symbol NG=F (Natural Gas futures)
- n=24, WR=0%, avg −0.03%, part of the COMMODITY 7d collapse
- Gate met: n≥20 ✅
- Action: flag to issue #686 for 3-AI consensus before any block

**FINDING-CONT-59 (continuing): `futures_momentum` COMMODITY n=17, `cftc_cot_commercial_signal` n=16**
- Both sub-T2 but sub-20. Monitor next 2–3 cycles. If either crosses n=20, mutation analysis required before kill.

---

## 7 — PR Triage

### Hold set (#660 #658 #681 #661)
All closed ✅ (confirmed prior sessions)

### Author-rebase PRs (#669 #676 #608 #665 #644 #597 #615 #655)
All closed ✅ (confirmed prior sessions)

### Active open PRs

| PR | Title | Mergeable | CI | REQUEST_CHANGES | Action |
|----|-------|-----------|----|----|--------|
| **#1310** | audit(hourly): 05Z | clean | 3/3 ✅ | None | **MERGED** ✅ |
| **#1299** | chore(loop): LOOP_COMPLETE | dirty (conflict) | 3/3 ✅ | None | HOLD — merge conflict |
| **#1287** | feat(b10): UEPS KPI panel | clean | test(3.11) FAILED | None | HOLD — CI failure |
| **#1279** | docs: AGENTS.md cloud VM | N/A | N/A | None | HOLD — DRAFT |

### Plan v2.1 guardrails
No open PRs citing Plan v2.1 stats (PF 5.81, ml_score 0.90, WINNER_FILTER). Clean ✅

---

## 8 — PRs Merged This Cycle

| PR | Title | Method |
|----|-------|--------|
| **#1310** | audit(hourly): 05Z 2026-05-22 — snapshot stale 3h | squash |

---

## 9 — Action Items for Next Cycle

1. **Check dashboard freshness** — if cron still hasn't fired by 07Z, this is a 5h stale window and warrants a manual [skip ci] trigger check
2. **Issue #686 update**: post FINDING-NEW-01 (rapid_fire UUSDT) + FINDING-NEW-02 (cta_replicator NG=F) for 3-AI consensus
3. **COMMODITY watch**: `futures_momentum` n=17 → 3 more trades from n=20 kill gate
4. **EQUITY 7d** continues below T2 (PF=0.755); post-#692 goldmine_6x_consensus kill should accrue — monitor 14d window per issue #693 recommendation
5. **#1299** — needs author rebase to clear conflict before merge eligibility
6. **#1287** — needs test(3.11) fix before merge eligibility

---

*Generated by Claude Code (audit/hourly-06z-2026-05-22). Refs: issues #685 #686 #693.*
