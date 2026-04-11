# Forward Validation Candidates (2026-04-11)

**Source:** `cross_asset_edge_finder_results.json` (2026-04-05) + `AMPERE_EDGE_FEEDBACK_REVIEW_2026-04-11.md`
**Purpose:** Track strategies that look strong in backtests but lack live forward evidence. **Do not deploy real money on these until they pass the graduation criteria.** This is the holding pen between "interesting backtest" and "PROVEN tier".

---

## How a candidate graduates

A strategy moves from **CANDIDATE → WATCH → PROVEN** in this exact order:

| Stage | Criterion | Source |
|---|---|---|
| **CANDIDATE** | Backtest passing the cross-asset edge finder thresholds | `cross_asset_edge_finder_results.json` |
| **WATCH** | ≥ 5 forward picks closed AND `fwd_wr` ≥ 0.45 | `audit_trail/data/strategy_stats_rollup.json` after nightly run |
| **PROVEN (Gate B-alt)** | n ≥ 15, fwd_wr ≥ 0.52, fwd_pf ≥ 1.3, fwd_max_dd ≤ 0.15, fwd_window_days ≥ 30, halves_stable | `audit_trail/forward_only_trust_gate.py` |
| **PROVEN (A-exception)** | n ≥ 25, fwd_wr ≥ 0.65, fwd_pf ≥ 1.8, fwd_max_dd ≤ 0.10, halves_stable | same |
| **PROVEN (Wilson-exceptional, 2026-04-11)** | n ≥ 15, wilson_lower_95 ≥ 0.65, fwd_pf ≥ 1.5, fwd_max_dd ≤ 0.10, halves_stable | same |

**A backtest result alone never qualifies for PROVEN.** The Wilson-exceptional path was added so legitimate winners with upstream data quirks (e.g. `claude_gainer_ml` writes all picks with the same `closed_at`) don't get permanently stuck in WATCH.

---

## The proven winner today (2026-04-11)

| Strategy | Asset | n | Forward WR | PF | Wilson↓ | Halves stable |
|---|---|---|---|---|---|---|
| **`st_fear_greed_contrarian`** | crypto | 16 | **93.8%** | 35.17 | 0.717 | ✅ |

This is the only strategy currently classified PROVEN by the rollup as of commit `fb0e4af25d`. Promoted via the Wilson-exceptional path.

---

## Cross-asset CANDIDATES (NOT yet proven — need forward validation)

### Top 15 by Sharpe ratio (backtest only)

| # | Asset | Strategy | Symbol | TF | n | WR | PF | Sharpe | Max DD | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | EQUITY | A_SuperTrend_VWMA | GOOGL | 1d | 36 | 69.4% | 2.32 | 2.43 | 28.2% | ⚠️ DD too high for prop |
| 2 | COMMODITY | C_Triple_Confirmation | GC=F | 1h | 59 | 72.9% | 1.91 | 2.26 | **8.8%** | 🟢 Best risk-adjusted candidate |
| 3 | COMMODITY | C_Triple_Confirmation | NG=F | 1h | 63 | 61.9% | 1.86 | 2.25 | 18.7% | 🟡 Watch |
| 4 | COMMODITY | A_SuperTrend_VWMA | SI=F | 1h | 50 | 64.0% | 1.92 | 2.18 | 21.3% | 🟡 Watch |
| 5 | FOREX | F_SHORT_Only_Contrarian | EURUSD=X | 1d | **13** | 84.6% | 4.23 | 2.15 | **2.1%** | ⚠️ n too small (Ampere flagged) |
| 6 | EQUITY | A_SuperTrend_VWMA | MSFT | 1d | 43 | 62.8% | 2.00 | 2.11 | 20.5% | 🟡 Watch |
| 7 | EQUITY | A_SuperTrend_VWMA | QQQ | 1d | 35 | 71.4% | 2.18 | 2.06 | 22.8% | 🟡 Watch |
| 8 | ETF_LEVERAGED | A_SuperTrend_VWMA | XLP | 1h | 44 | 65.9% | 1.89 | 2.04 | **5.5%** | 🟢 Strong DD profile |
| 9 | EQUITY | A_SuperTrend_VWMA | WMT | 1d | 26 | 69.2% | 2.27 | 2.01 | 26.0% | 🟡 Watch |
| 10 | EQUITY | A_SuperTrend_VWMA | XOM | 1h | 40 | 65.0% | 1.84 | 1.89 | 14.8% | 🟡 Watch |
| 11 | EQUITY | A_SuperTrend_VWMA | IWM | 1h | 32 | 65.6% | 2.02 | 1.89 | 7.5% | 🟢 Strong DD profile |
| 12 | COMMODITY | F_SHORT_Only_Contrarian | HG=F | 1d | **10** | 80.0% | 3.27 | 1.82 | 4.9% | ⚠️ n too small |
| 13 | EQUITY | A_SuperTrend_VWMA | JNJ | 1d | 42 | 59.5% | 1.60 | 1.44 | 26.5% | 🟡 Watch |
| 14 | EQUITY | A_SuperTrend_VWMA | AAPL | 1h | 33 | 57.6% | 1.67 | 1.43 | 7.9% | 🟢 Strong DD profile |
| 15 | COMMODITY | A_SuperTrend_VWMA | CL=F | 1h | 42 | 57.1% | 1.62 | 1.42 | 11.6% | 🟡 Watch |

### Family-level summary

| Strategy family | Recommended count | Asset class spread | Promotion priority |
|---|---|---|---|
| **A_SuperTrend_VWMA** | 10/15 of top | EQUITY, ETF, COMMODITY | **HIGHEST** — broadest cross-asset robustness |
| **C_Triple_Confirmation** | 2/15 of top | COMMODITY only | High — best per-symbol DD profile (GC=F at 8.8% DD) |
| **F_SHORT_Only_Contrarian** | 2/15 of top | FOREX, COMMODITY | Low — small samples (n=10, n=13) |

---

## Promotion priority list (action order for forward validation)

### Tier A — start forward validation IMMEDIATELY (best DD + reasonable n)

1. **`COMMODITY|C_Triple_Confirmation|GC=F|1h`** — n=59, 72.9% WR, PF 1.91, **DD only 8.8%**, Sharpe 2.26. The cleanest candidate by risk-adjusted metric.
2. **`ETF_LEVERAGED|A_SuperTrend_VWMA|XLP|1h`** — n=44, 65.9% WR, PF 1.89, **DD only 5.5%**, Sharpe 2.04. Best DD profile in the entire list.
3. **`EQUITY|A_SuperTrend_VWMA|IWM|1h`** — n=32, 65.6% WR, PF 2.02, **DD only 7.5%**, Sharpe 1.89. Russell 2000 momentum, low DD.
4. **`EQUITY|A_SuperTrend_VWMA|AAPL|1h`** — n=33, 57.6% WR, PF 1.67, **DD only 7.9%**, Sharpe 1.43. Lower headline numbers but most-liquid name.

These four have **drawdown ≤ 10%** which means they can survive a $5K prop challenge's trailing-DD cap.

### Tier B — paper trade only (high backtest, but DD > 20% would blow a prop challenge)

5. EQUITY|A_SuperTrend_VWMA|GOOGL|1d (DD 28.2%)
6. EQUITY|A_SuperTrend_VWMA|MSFT|1d (DD 20.5%)
7. EQUITY|A_SuperTrend_VWMA|QQQ|1d (DD 22.8%)
8. EQUITY|A_SuperTrend_VWMA|WMT|1d (DD 26.0%)
9. COMMODITY|A_SuperTrend_VWMA|SI=F|1h (DD 21.3%)
10. EQUITY|A_SuperTrend_VWMA|JNJ|1d (DD 26.5%)

### Tier C — DO NOT promote (Ampere correctly flagged these)

- **`FOREX|F_SHORT_Only_Contrarian|EURUSD=X|1d`** — n=13, too few trades, single-direction-only inflates WR
- **`COMMODITY|F_SHORT_Only_Contrarian|HG=F|1d`** — n=10, even worse
- Any single-symbol candidate with **n < 20**

---

## What Ampere got wrong (per `AMPERE_EDGE_FEEDBACK_REVIEW_2026-04-11.md`)

1. **Connors RSI-2 is NOT proven.** `AUDIT_REPORT_2026-02-18.md` shows backtest WR 75.7%, Sharpe 4.835, but **forward trades = 0**. Listed here as a known historical candidate only.
2. **"Exactly 2 proven edges" is too neat.** Real picture: 1 PROVEN (`st_fear_greed_contrarian`) + 1 family with strong cross-asset backtest signal (`A_SuperTrend_VWMA`) + a long tail of small-n / single-symbol candidates that need forward proof.
3. **The "+11%/week portfolio" expectancy math at the end of Ampere's note assumes** zero alpha decay, zero correlation across signals, zero capacity drift, and treats backtest and forward as equivalent. **Discard that section.**

---

## What you should NOT do

- ❌ Deploy real money on any Tier B or Tier C candidate until forward evidence accumulates
- ❌ Treat the "+11%/week" portfolio number as a forecast — it ignores selection bias, correlation, decay, and capacity
- ❌ Promote `Connors RSI-2` to PROVEN tier — it has zero forward trades in this repo
- ❌ Promote any n<20 candidate even if WR/PF look great
- ❌ Build a new ML stack — peer audit (`r(BT,Fwd)=−0.91`) shows the existing ML family is **anti-correlated** with forward performance

---

## What to track per candidate (graduation checklist)

For each Tier A candidate, paper-trade through `tools/hyro_filter_from_dashboard.py` (winrate filter shadow mode) and watch:

1. **Forward pick count per week** — should be ≥ 1 to accumulate samples
2. **Forward WR after first 5 picks** — if < 0.40, demote and stop
3. **Forward WR after first 15 picks** — if ≥ 0.45, graduate to WATCH
4. **Halves drift after first 20 picks** — if > 15 pp, demote (curve fit)
5. **Wilson 95% lower bound after n=15** — if ≥ 0.45, eligible for PROVEN via Gate B-alt
6. **Wilson 95% lower bound after n=15** — if ≥ 0.65, eligible for PROVEN via Wilson-exceptional path

**Time budget:** 30-90 days of forward picks per candidate. No shortcuts. The peer audit `r=−0.91` is the proof that backtest performance does not transfer to forward performance in this repo, so the only real validation is forward samples.

---

## CLI to check current status of any strategy

Use [tools/check_strategy_status.py](../tools/check_strategy_status.py):

```bash
python tools/check_strategy_status.py "A_SuperTrend_VWMA"
python tools/check_strategy_status.py "st_fear_greed_contrarian"
python tools/check_strategy_status.py "Connors_RSI2"
```

Returns: current rollup tier, n, WR, PF, Wilson floor, halves stability, incubator status, recommendation.

---

## References

- [HIGH_CONVICTION_EDGE_ANALYSIS_v2.md](../HIGH_CONVICTION_EDGE_ANALYSIS_v2.md) — the canonical HC policy doc
- [AMPERE_EDGE_FEEDBACK_REVIEW_2026-04-11.md](../AMPERE_EDGE_FEEDBACK_REVIEW_2026-04-11.md) — original Ampere review
- [audit_trail/forward_only_trust_gate.py](../audit_trail/forward_only_trust_gate.py) — where the gates live
- [audit_trail/strategy_stats_rollup.py](../audit_trail/strategy_stats_rollup.py) — nightly producer
- [alpha_engine/incubator/incubator_db.py](../alpha_engine/incubator/incubator_db.py) — existing incubator state machine
- `cross_asset_edge_finder_results.json` (root) — backtest source for the candidates
- Redis keys: `claude:strict-mode-picks:2026-04-11`, `claude:coordination:hc-proven-winners-audit:2026-04-11:complete`

Commit reference: `fb0e4af25d` (Wilson-exceptional path that promoted `st_fear_greed_contrarian` to PROVEN).
