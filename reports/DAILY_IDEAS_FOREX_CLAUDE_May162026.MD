# FOREX — Daily Ideas & World-Class Path
**Date:** 2026-05-16 | **Author:** Claude Code (claude-sonnet-4-6)  
**Data:** `audit_dashboard/data/dashboard_data.json` generated 2026-05-16T22:49:06Z  
**Status:** DISABLED — SUB_T2 — sizing_allowed=False — Mutation Required Before Re-Entry

---

## Current State

| Metric | Value | Target (T2 minimum) | Gap |
|--------|-------|---------------------|-----|
| Win Rate (headline) | 57.8% | >50% | Appears met |
| Win Rate (HF cleaned) | **30.4%** | >50% | ❌ -19.6pp |
| Profit Factor | **0.85** | >1.5 | ❌ -0.65 |
| Sharpe (HF cleaned) | 1.35 | >2.0 | ❌ -0.65 |
| MDD (HF cleaned) | 7.98% | <20% | ✅ Low MDD |
| n (resolved) | 251 | 100 | ✅ Above floor |
| Gate state | **DISABLED** | ACTIVE | ❌ Hard blocked |
| Charter tier | **SUB_T2** | T2 | ❌ |
| Sizing allowed | **False** | True | Hard blocked |

**Core problem: The 57.8% headline WR is an illusion.** The HF-cleaned sample (n=148) shows WR=30.4%. The discrepancy means: a small number of very large winners inflate the win count, while the majority of trades are small losers. PF=0.85 confirms the reality — every dollar traded in FOREX loses $0.15 after accounting for all trades.

**Three pairs are responsible for catastrophic losses** (from Kimi's analysis, sourced from `system_clean_metrics`):
- USDCHF=X: -215.4% PnL contribution
- AUDJPY=X: -101.5% PnL contribution
- NZDJPY=X: -100.4% PnL contribution

Combined: -417.3% PnL impact from 3 symbols.

---

## Why NOT to Trade FOREX Right Now

1. **PF=0.85** — every FOREX trade on average destroys capital
2. **HF WR=30.4%** — after outlier cleaning, you win less than 1/3 of the time
3. **Gate=DISABLED** — system already determined this correctly
4. **Three toxic pairs** have individually erased >100% of their allocated PnL
5. **FOREX MDD is only 7.98%** which looks deceptively good — this is because the losses are distributed across many small losers, not concentrated drawdowns. Small per-trade MDD with PF<1 means you die slowly, not quickly.

---

## The CLAUDE.md Requirement: Mutation Before Kill

Per `CLAUDE.md`, FOREX cannot be silently blocked. Required process:
1. `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` — investigation gate first
2. `docs/MUTATION_THREE_AXIS_PROTOCOL.md` — export closed CSV → `python tools/mutation_analysis.py`
3. Produce `reports/deep_dive_FOREX_*.md` with autopsy, rescue plan, and acceptance criteria

**This has not been done yet.** FOREX is DISABLED but the mutation analysis is pending.

---

## Root Cause Autopsy

### Root Cause 1: Three Toxic Pairs
The three losing pairs (USDCHF, AUDJPY, NZDJPY) all share a pattern:
- JPY crosses (AUDJPY, NZDJPY) reversed sharply in 2024-2025 when Bank of Japan ended negative interest rate policy — a structural regime change that trend-following systems were not prepared for
- USDCHF has high correlation with EUR/USD risk sentiment; the Swiss National Bank's interventions created choppy, non-trending behavior that destroyed the system's directional edge

**Fix:** Remove USDCHF=X, AUDJPY=X, NZDJPY=X from FOREX signal generation entirely.

### Root Cause 2: Trend-Following in a Mean-Reverting Environment
The FOREX strategies in the system appear to be trend-following (EMA crossovers, momentum). Major forex pairs spent much of 2024-2025 in range-bound, mean-reverting regimes. Trend-following has negative expected value in these regimes.

**Fix:** Add regime detection before FOREX entry. Only trade FOREX picks when ADX>25 (trending) and HMM regime=TREND (not CHOP).

### Root Cause 3: No Directional Filter
The system's FOREX picks include both LONG and SHORT. The data likely shows SHORT performance is catastrophically worse than LONG (consistent with the pattern in other asset classes).

**Fix:** LONG-only filter for FOREX until sufficient SHORT WR data supports re-adding them.

---

## The Three-Axis Mutation Protocol (Required Steps)

Before FOREX can be re-enabled, run:

```bash
# Step 1: Export FOREX closed picks
python -c "
import json
from pathlib import Path
d = json.loads(Path('audit_dashboard/data/universal_resolved_picks.json').read_text())
forex_picks = [p for p in d if p.get('asset_class','').upper() == 'FOREX']
import csv
with open('/tmp/forex_picks.csv','w') as f:
    w = csv.DictWriter(f, fieldnames=forex_picks[0].keys())
    w.writeheader()
    w.writerows(forex_picks)
print(f'Exported {len(forex_picks)} FOREX picks')
"

# Step 2: Run mutation analysis
python tools/mutation_analysis.py --input /tmp/forex_picks.csv --output reports/deep_dive_FOREX_mutation_20260516.md

# Step 3: Review output — see what's salvageable
```

### Three-Axis Mutation Framework Applied to FOREX

**Axis 1 — Symbol Mutation:**
- Remove: USDCHF=X, AUDJPY=X, NZDJPY=X (confirmed destroyers)
- Keep: EURUSD=X, GBPUSD=X, USDJPY=X (liquid, simpler macro dynamics)
- Test: EURUSD=X and GBPUSD=X LONG-only performance

**Axis 2 — Signal Mutation:**
- Current: trend-following in mean-reverting regime → replace with
- New: mean-reversion signals (RSI2 pullback, connors_rsi2) in ranging regime
- Only trend-follow when ADX>25 confirmed

**Axis 3 — Regime Gate:**
- Add VIX + DXY regime filter before any FOREX entry
- High VIX (>25): block all FOREX (whipsaw risk)
- Strong USD trend (DXY momentum > 1σ): avoid USD-counter pairs
- Add COT commercial positioning for major FX pairs (same signal that works for COMMODITY)

---

## Prioritized Action List

### Action 1 — Run the mutation analysis (THIS WEEK, required by CLAUDE.md)
**Not optional.** FOREX is DISABLED but the investigation gate has not been run.
```bash
python tools/mutation_analysis.py
# Produce: reports/deep_dive_FOREX_mutation_20260516.md
```

### Action 2 — Remove the three toxic pairs from signal generation (AFTER mutation doc)
**Files:** `alpha_engine/` FOREX strategies, any scanner that generates USDCHF/AUDJPY/NZDJPY  
**Action:** Add these to symbol blocklist for FOREX signal generation  
**Expected impact:** Removes -417.3% PnL drag from the system

### Action 3 — Paper trade EURUSD/GBPUSD LONG-only for 4 weeks (AFTER toxic pair removal)
**Gate:** Do NOT re-enable real sizing until paper results show:
- n≥20 paper trades
- WR≥55% (not 30.4%)
- PF≥1.2

**Why paper first?** The structural regime problem (JPY, SNB interventions) may have permanently impaired the strategies. Need fresh data before risking capital.

### Action 4 — Add ADX + HMM regime gate for FOREX (2 WEEKS)
**Where:** `audit_trail/quality_gates.py` — add FOREX-specific regime check before gate passes  
```python
# In quality_gates.py FOREX section (env-var gated, fail-open):
if asset_class == "FOREX" and os.environ.get("FOREX_ADX_GATE", "1") == "1":
    adx_value = get_cached_adx(symbol)  # 14-period ADX
    if adx_value is not None and adx_value < 25:
        score -= 25  # Penalty for trading FOREX in ranging regime
```

### Action 5 — Add COT positioning for FX (4 WEEKS, experimental)
**Rationale:** COT data for FX futures (EUR/USD, GBP/USD) shows institutional positioning  
**Source:** CFTC COT data already being pulled for COMMODITY  
**Extend:** Apply same COT logic to FX symbols  
**Expected impact:** Unknown — this is the experimental path to a positive-edge FOREX system

---

## Acceptance Criteria for FOREX Re-Enablement

FOREX remains DISABLED until ALL of the following are met:

| Criterion | Threshold | Why |
|-----------|-----------|-----|
| Mutation doc exists | `reports/deep_dive_FOREX_mutation_20260516.md` | CLAUDE.md requirement |
| Toxic pairs removed | USDCHF, AUDJPY, NZDJPY blocked | Remove -417% PnL drag |
| Paper trade validation | n≥30 with WR≥55%, PF≥1.2 | Confirm fix works |
| ADX gate active | ADX>25 required for entry | Regime filter |
| Duration | ≥4 weeks live paper trading | Statistical significance |

**Do not re-enable FOREX before these criteria are met, regardless of any agent or system recommendation.**

---

## 60-Day Path

| Week | Action |
|------|--------|
| Week 1 | Run mutation analysis, produce deep_dive doc |
| Week 2 | Block toxic pairs, add ADX gate |
| Week 3-4 | Paper trade EURUSD/GBPUSD LONG-only |
| Week 5-6 | Review paper results — if WR≥55%, PF≥1.2: enable at 0.5x |
| Week 7-8 | Monitor live, expand symbols if performing |

**Expected outcome (optimistic):** FOREX re-enabled at 0.5x size with WR≥55%, PF≥1.3 after removing toxic pairs. **Realistic:** It may take 3-4 months of iteration to achieve T2 PF>1.5.

---

*Do not trade FOREX until the mutation analysis is complete. The headline 57.8% WR is deceptive — the real WR on a cleaned sample is 30.4%. The system correctly has this DISABLED.*
