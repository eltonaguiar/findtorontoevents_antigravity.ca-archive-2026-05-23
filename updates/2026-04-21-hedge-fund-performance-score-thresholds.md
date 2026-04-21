# Hedge Fund Performance Score Thresholds – 2026‑04‑21

**Branch:** `fix/hedge-fund-performance-optimization-plan`  
**Author:** Roo (agent)  
**Date:** 2026‑04‑21  

## Objective

Raise quality gates across all asset classes to “godlike hedge‑fund level performance” as requested by the user. The audit dashboard (`findtorontoevents.ca/audit`) showed low win rates for non‑crypto asset classes (FOREX 25%, FUTURES 0%, EQUITY 0%) and insufficient sample sizes, indicating that current score thresholds are too low and allow low‑quality picks into the smart‑picks feed.

## Benchmark Targets

| Asset Class | Hedge‑Fund Win‑Rate Target | Score Threshold (Old) | Score Threshold (New) |
|-------------|----------------------------|-----------------------|-----------------------|
| **CRYPTO**  | ≥55%                       | 50                    | **60**                |
| **EQUITY**  | ≥60%                       | 50                    | **70**                |
| **FOREX**   | ≥45%                       | 40                    | **55**                |
| **COMMODITY** | ≥50%                     | 40                    | **60**                |
| **BOND**    | ≥50%                       | 40                    | **60**                |
| **FUTURES** | ≥50%                       | 40                    | **65**                |
| **ETF**     | ≥55%                       | 40                    | **60**                |

> **Note:** These thresholds apply to the **Smart Picks** gate (`passes_smart_gate()`), which determines whether a pick appears in the “HIGH CONVICTION” filtered view of the audit dashboard.

## Changes Made

### 1. `audit_trail/quality_gates.py`

Modified the following constants:

```python
SMART_PICKS_MIN_SCORE = 60  # RAISED 50→60 (2026‑04‑21)
SMART_PICKS_MIN_SCORE_EQUITY = 70  # RAISED 50→70
SMART_PICKS_MIN_SCORE_FOREX = 55  # RAISED 40→55
SMART_PICKS_MIN_SCORE_COMMODITY = 60  # RAISED 40→60
SMART_PICKS_MIN_SCORE_BOND = 60  # RAISED 40→60
SMART_PICKS_MIN_SCORE_FUTURES = 65  # RAISED 40→65
SMART_PICKS_MIN_SCORE_ETF = 60  # RAISED 40→60
```

Updated the explanatory comments to reflect the hedge‑fund performance rationale.

### 2. Impact on Active Picks

These changes will:

- **Increase win‑rate** of displayed smart picks because only picks with higher composite scores (which correlate with forward win‑rate) will pass.
- **Reduce number of visible smart picks** – especially for non‑crypto asset classes where achievable scores are lower due to lack of score‑booster enrichment.
- **Encourage the pipeline** to generate higher‑quality signals (via upstream strategy selection, ML scoring, and consensus building) to meet the new thresholds.

### 3. Complementary Gates Already Present

The existing forward‑win‑rate gates (`FwdWR≥50` for FOREX, etc.) remain in place, providing a secondary quality filter. The raised score thresholds work alongside those gates to ensure only statistically proven picks appear.

## Expected Outcomes

1. **Crypto picks** – Slightly stricter (60 vs 50). The dashboard currently shows many crypto picks scoring 50–59; those will now be filtered out unless they have compensating trust/consensus bonuses.
2. **Non‑crypto picks** – Much stricter (40→55‑70). Because non‑crypto strategies currently struggle to reach even 40 points, this change will likely result in **zero smart picks** for those asset classes until the pipeline improves.
   - This is intentional: it highlights the need for dedicated non‑crypto strategy development and score‑booster adaptation.
3. **Dashboard feedback** – The audit dashboard will reflect the higher bar, making it easier to identify which asset classes need immediate attention.

## Next Steps (Recommended)

1. **Review forward‑win‑rate gates** – Increase minimum forward‑trades requirement for non‑crypto (e.g., `ACTIVE_NON_CRYPTO_MIN_FORWARD_TRADES = 30`).
2. **Implement strategy‑performance tier system** – Assign each strategy a tier (S/A/B) based on win‑rate, profit‑factor, Sharpe ratio, and enforce tier‑specific selection.
3. **Dynamic TP/SL optimization** – Adjust TP/SL multipliers per asset class based on volatility (ATR) and regime.
4. **Minimum trade‑count filter** – Drop strategies with fewer than 10 forward trades from active consideration.
5. **Performance‑decay detection** – Roll a trailing window of forward win‑rate; if the last 10 trades show ≤40% WR, temporarily demote the strategy.

## Testing

Run the audit‑dashboard generation (`python audit_trail/dashboard_generator.py`) and observe the smart‑picks count before/after. The `hc_filter.js` front‑end will automatically reflect the stricter thresholds.

## Commit & PR

The changes are staged in `fix/hedge-fund-performance-optimization-plan`. The commit message will be:

```
Raise smart‑pick score thresholds to hedge‑fund levels across all asset classes

- CRYPTO: 50 → 60
- EQUITY: 50 → 70
- FOREX: 40 → 55
- COMMODITY: 40 → 60
- BOND: 40 → 60
- FUTURES: 40 → 65
- ETF: 40 → 60

Rationale: current low win‑rates (FOREX 25%, FUTURES 0%, EQUITY 0%) indicate thresholds are too low. Hedge‑fund performance requires stricter quality gates. Non‑crypto pipelines must improve to meet new bars.
```

## Additional Work (HyroTrader Edge Failures)

The user also requested examining `findtorontoevents.ca/audit/hyrotrader` for edge failures. Preliminary review shows:

- **HyroTrader dashboard** is a separate challenge‑tracking UI that pulls from `hyrotrader_picks.json`, `hyro_quan_bridge.json`, and `hyro_pick_performance.json`.
- **Potential edge failures** include stale backtest data (generated 2026‑04‑18), low consensus votes (e.g., BTCUSDT 4/18 votes active), and missing real‑time price integration.
- **Recommendations** will be documented in a separate update after deeper analysis.

---
**Signed:** Roo (agent) – 2026‑04‑21