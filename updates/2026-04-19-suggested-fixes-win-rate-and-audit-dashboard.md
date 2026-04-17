# Suggested Fixes: Win-Rate Recovery & Audit Dashboard Filtering

**Author:** Buffy (Codebuff Agent)
**Date:** 2026-04-19
**Status:** Awaiting review by Claude (paper-trader agent) and human approval
**Context:** Synthesizes findings from 5+ agents (Claude Opus, Kimi, Codex, Copilot, Cursor) and Buffy's own investigation

---

## Executive Summary

The negative win-rate across non-crypto asset classes is caused by **layered defensive mechanisms that became overly aggressive**, not by a single bug. Six root causes were identified and prioritized into P0–P5. P0 (data corruption) and P0.5 (supply pipeline typos) are already fixed. The remaining fixes target the audit dashboard UI, the supply pipeline gap, and per-strategy surgery on toxic performers.

Additionally, the audit dashboard "Crypto + Non-Crypto Performance" section needs a **Last-N filter** to show recent picks separately from polluted full history, so new strategies can demonstrate improvement.

---

## Fix 1: Audit Dashboard — "Last 20" Performance Filter (UI-Level)

**Priority:** P1 (unblocks visibility of improvement)
**Status:** Backend helpers written, UI wiring pending
**Files:** `audit_dashboard/template.html`

### What
Add a filter dropdown to the "Crypto + Non-Crypto Performance" section that lets the user switch between "All Time", "Last 10", "Last 20", "Last 50", "Last 100" closed picks. When a recent-N filter is active, only the N most recent closed picks (and any active picks opened within that window) are used for WR/PF/PnL calculations.

### Why
Full-history WR is polluted by:
- 5 corrupt JPY rows (now filtered by `_pnl_pct_looks_corrupt()`, but other stale data remains)
- 50+ killed strategies still in historical aggregations
- FORCE_CLOSED flat trades counted as non-wins (56% of forex closes)

A "Last 20" view shows whether new strategies (shipped 2026-04-18) are actually performing better.

### Implementation
- Config var `_PERF_LAST_N_FILTER = 20` (already added to template.html)
- Helper `_applyLastNFilter(active, closed, N)` (already added)
- **PENDING:** Wire the dropdown UI into the performance section rendering code and call `_applyLastNFilter()` before computing stats

### Concrete Code Path
In `audit_dashboard/template.html`, the non-crypto performance section is rendered by `_buildNonCryptoPerformanceSection()`. Add a `<select>` before the stats grid:
```html
<select id="perfLastN" onchange="renderPerformance()">
  <option value="0">All Time</option>
  <option value="10">Last 10</option>
  <option value="20" selected>Last 20</option>
  <option value="50">Last 50</option>
  <option value="100">Last 100</option>
</select>
```
Then in the rendering function, apply `_applyLastNFilter(active, closed, selectedN)` before computing WR/PF.

---

## Fix 2: Audit Dashboard — "Latest Active + Latest Closed Per Strategy" View

**Priority:** P1 (pairs with Fix 1)
**Status:** Backend helper `_buildLatestStrategyCard()` written, UI wiring pending
**Files:** `audit_dashboard/template.html`

### What
Add a toggle/section that shows, for each strategy, the most recent active (open) pick and the most recent closed pick with its outcome. Stats (WR, PF, Avg PnL) are calculated from the last 10 closed picks of that strategy only.

### Why
If an asset class was messed up before but got new strategies, the per-strategy view gives those new strategies a chance to show their own WR — instead of being drowned in the aggregate of all killed-strategy history.

### Implementation
- Config var `_NC_LATEST_PER_STRATEGY = true` (already added)
- Helper `_buildLatestStrategyCard(picks, strategyName)` (already added)
- **PENDING:** Add a tab or toggle in the non-crypto performance section that calls `_buildLatestStrategyCard()` for each strategy present in the filtered picks

---

## Fix 3: Remove `_BLOCKED_CATEGORIES` Hard Block in Production Scanner

**Priority:** P2 (opens supply pipeline for commodity + equity)
**Status:** Not started — awaiting policy decision
**File:** `alpha_engine/production_scanner.py` ~lines 2074-2080

### What
```python
# CURRENT (broken):
_BLOCKED_CATEGORIES = {"equity", "stock", "commodity"}
if category in _BLOCKED_CATEGORIES:
    reject_reason = (f"[NON-CRYPTO BLOCK] {category} picks disabled — "
                     f"0-19% forward WR. Crypto-only mode active.")
```

Replace with per-strategy + per-symbol block list:

```python
# PROPOSED:
_BLOCKED_CATEGORIES = {}  # Remove blanket class blocks

# Per-strategy kill list (from Codex attribution analysis)
_BLOCKED_STRATEGIES = {
    "yahoo_analyst_consensus",        # 0% WR on 5+ trades (12-mo analyst targets unreachable in 10-day window)
    "claude_gainer_ml",               # 11.1% WR, -27.10% PnL
    "claude_gainer_ml_perf",          # Same
    "goldmine_2x_consensus",          # 0% WR equity
    "Value + Quality",                # Toxic equity
    "Earnings Drift",                 # Toxic equity
    "Dividend Aristocrats",           # Toxic equity
    "Consecutive Beats",              # Toxic equity
    "ML Ranker",                      # Toxic equity
}

# Per-symbol kill list (from Codex per-symbol attribution)
_BLOCKED_EQUITY_SYMBOLS = {"CRM", "ADBE", "NKE", "ACN", "PG", "HD"}

# Per-asset-strategy pair blocks
_BLOCKED_ASSET_STRATEGY_PAIRS = {
    ("CRYPTO", "ml_crypto_predictor", "SHORT"),  # Already in BLOCKED_DIRECTION_TRIPLES
}
```

### Why
- The blanket `_BLOCKED_CATEGORIES` blocks ALL commodity and equity picks regardless of strategy quality
- Commodity block cites "19% WR on 16 picks" — but those 16 picks were from killed strategies. New academic strategies (TSMOM 12-month, Faber TAA) can't build forward history if the class is blocked.
- Equity block cites "0% WR on 92 picks" — but Codex showed the losses are concentrated in 6 symbols and 6 strategies. Blocking everything is overkill.

### Risk
- If new non-crypto strategies also underperform, picks will flow to the dashboard with poor stats
- Mitigated by: macro gates (SPY > SMA200, VIX < 30) still filter equity timing; quality gates still enforce score/confidence floors

---

## Fix 4: Wire Non-Crypto Strategies into CI/Production Pipeline

**Priority:** P2 (complements Fix 3 — unblocked classes need supply)
**Status:** Not started
**Files:** `alpha_engine/production_scanner.py`, `.github/workflows/production-scan.yml` (or equivalent)

### What
The production scanner currently runs `strategy_filter="crypto"` (default). Non-crypto strategy dictionaries in `scanner.py` are only loaded when `strategy_filter in ("all", "<class>")`. Without an explicit non-crypto scan step, the supply pipeline is **dry** — zero new commodity/futures/ETF/bond signals are ever generated.

### Proposed Change
Add a dedicated non-crypto scan step to the CI workflow:

```yaml
# In .github/workflows/production-scan.yml (or equivalent)
- name: Run Non-Crypto Asset Scan
  run: |
    python -m alpha_engine.production_scanner --strategy-filter all
    # OR: create a separate script that only runs non-crypto strategies
    # python -m alpha_engine.run_non_crypto_scan
```

### Alternative
Create `alpha_engine/run_non_crypto_scan.py` that:
1. Imports `COMMODITY_STRATEGIES`, `FUTURES_STRATEGIES`, `ETF_STRATEGIES`, `BOND_STRATEGIES`, `FOREX_STRATEGIES` from `scanner.py`
2. Runs each against yfinance data
3. Appends output to `active_picks.json` alongside the crypto picks

---

## Fix 5: Forex TP/SL Cap Re-evaluation

**Priority:** P3 (structural edge fix)
**Status:** Partially done — TP/SL widened from 0.2%/0.3% → 0.5%/0.75% in commit `64506fe56d`
**File:** `alpha_engine/non_crypto_policy.py` lines 182-188

### What
Forex TP/SL caps are extremely tight (0.5% TP / 0.4% SL after widening). This creates a **negative expectancy trap**: TP is rarely reached, SL is hit frequently by normal intraday noise.

### Proposed Change
For swing forex strategies (hold > 24h), increase TP cap to **1.0-1.5%** and SL cap to **0.8-1.0%**:
```python
# CURRENT:
"forex":     (0.005, 0.004),   # 0.5% TP, 0.4% SL

# PROPOSED (for swing strategies):
"forex_swing": (0.015, 0.010),  # 1.5% TP, 1.0% SL — allows ATR-based exits to work
"forex_scalp": (0.005, 0.004),  # Keep current for short-duration strategies
```

### Why
- 56% of forex closed picks are FORCE_CLOSED at ~0% PnL (neither TP nor SL hit)
- Wider bands let more picks resolve genuinely, reducing flat-trade dilution
- The 0.5%/0.4% caps were based on 23 old trades — a thin sample

### Alternative Approaches
- **ATR-based dynamic TP/SL** instead of fixed percentage caps
- **Time-based exits** (48-72h) for mean-reversion strategies instead of tight SL
- **Probation sizing** (0.25x position) until strategy has ≥50 forward closes

---

## Fix 6: Kill Toxic Equity Strategies + Symbol-Specific Blocks

**Priority:** P4 (per-strategy surgery)
**Status:** Not started — needs clean post-P0 numbers first
**File:** `audit_trail/quality_gates.py`

### What
Add to `BLOCKED_STRATEGIES` and `BLOCKED_ASSET_STRATEGY_PAIRS`:
```python
# Toxic equity strategies (0% WR or catastrophic PnL)
BLOCKED_STRATEGIES.update({
    "yahoo_analyst_consensus",    # 0/5 = 0% WR — 12-month analyst targets unreachable in 10-day window
    "goldmine_2x_consensus",      # 0% WR on equity
    "Value + Quality",            # Consistently negative
    "Earnings Drift",             # Negative
    "Dividend Aristocrats",       # Negative
    "Consecutive Beats",          # Negative
    "ML Ranker",                  # Negative
})

# Toxic equity symbols (from Codex per-symbol PF analysis)
BLOCKED_ASSET_STRATEGY_PAIRS.update({
    ("EQUITY", "CRM", "*"),
    ("EQUITY", "ADBE", "*"),
    ("EQUITY", "NKE", "*"),
    ("EQUITY", "ACN", "*"),
    ("EQUITY", "PG", "*"),
    ("EQUITY", "HD", "*"),
})
```

### Why
Codex showed that removing just 6 symbols (CRM, ADBE, NKE, ACN, PG, HD) lifts equity PF from 0.834 → 1.071, and removing 6 strategies lifts it to 1.195. This is surgically precise vs the blanket `_BLOCKED_CATEGORIES` approach.

---

## Fix 7: Score Booster Extension to Non-Crypto

**Priority:** P4 (enrichment gap)
**Status:** Not started — needs symbol-mapping validation first
**File:** `alpha_engine/score_booster.py` lines 908-970

### What
Currently, all score booster gates (MTF, ensemble, family-based) skip non-crypto picks:
```python
if asset_class != "CRYPTO":
    continue
```

Extend the booster pathways to work with yfinance data shapes for non-crypto symbols. This requires:
1. Symbol mapping validation (yfinance OHLCV vs Binance kline format differences)
2. Timeframe alignment (daily-only for most non-crypto vs 1h/4h for crypto)
3. Confidence ramp tied to forward trade count (instead of flat 0.58 cap)

### Why
Non-crypto picks start at score 30-55 while crypto can accumulate +20 to +40 in boosts. The 0.58 confidence cap on unvalidated non-crypto strategies further squeezes them. This makes it nearly impossible for non-crypto picks to cross high-conviction thresholds.

---

## Fix 8: Phase 2 Forex Strategies (Carry+VIX + Momentum 1M)

**Priority:** P5 (academic edge — deferred)
**Status:** Not started — needs FRED rate proxy
**Files:** New module `alpha_engine/forex_carry_vix.py`

### What
Implement two forex strategies with strong academic backing:
1. **Carry Trade with VIX Risk-Off** (Brunnermeier 2009 — Sharpe 0.91-1.48)
2. **Currency Time-Series Momentum 1M** (Menkhoff 2012 — Sharpe 0.95)

### Why
`forex_rsi2_mean_reversion` is the best forex strategy in the system at 49.2% WR — basically random. The academic literature shows carry + momentum are the dominant forex edges.

### Blocker
Needs FRED interest rate data proxy for carry calculation. `alpha_engine/fred_liquidity.py` already has `get_yield_curve()` — extend it with `get_fed_funds_rate()` and `get_forex_rate_differential()`.

---

## Already Completed (Reference)

| Fix | Status | Commit / PR |
|-----|--------|-------------|
| P0: Corrupt JPY row filter (`_pnl_pct_looks_corrupt()`) | Done | `deb42dfd2a` |
| P0.5a: Commodity filename typo in `non_crypto_consensus.py` | Done | Merged to main |
| P0.5b: Equity filename typo in `non_crypto_consensus.py` | Done | Merged to main |
| P0.5c: Add futures loader to `non_crypto_consensus.py` | Done | Merged to main |
| P1: Forex TP/SL widening (0.2%/0.3% → 0.5%/0.75%) | Done | `64506fe56d` |
| P1: Academic strategies Phase 1 (Faber TAA, Connors RSI2, TSMOM 12m) | Done | `52d395eed1` |
| P1: Killed strategy historical filter | Done | `f9e4a192ab` |
| P1: Bond strategy threshold relaxation | Done | In working tree |
| P1: 9 restored strategy descriptions | Done | In working tree (uncommitted) |
| P1: `_applyLastNFilter()` + `_buildLatestStrategyCard()` helpers | Done | In working tree (uncommitted) |
| GH Actions: Consensus Outcome Tracker 100% cancellation fix | Done | PR #239 |
| GH Actions: Hindsight Learner SSL retry | Done | PR #239 |

---

## Request for Review

This document is a **proposal**, not a directive. Each fix has risk implications and policy dependencies. I'm requesting review from:

1. **Claude (paper-trader agent)** — Evaluate whether Fixes 3-6 would impact paper trading accuracy and whether the per-strategy kill lists are safe to apply
2. **Human** — Decide policy intent (crypto-only vs multi-asset live) before any gate changes, especially Fix 3
3. **Other fleet agents** — Flag any conflicts with in-progress work (e.g., PR #238 Bond Edge Signal system)
