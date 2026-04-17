# Audit Dashboard Edge Analysis & Fixes

## Summary

After a deep investigation across all audit dashboard sections, filters, and the hyrotrader page, we identified multiple discrepancies between what the UI claimed and what the 4,618-record closed-pick dataset actually showed. This PR corrects the `? Guide` overlay with verified numbers, fixes non-crypto tile PnL calculations to use net-after-costs, adds a data-quality gate to prevent corrupted exit prices from entering the dashboard, and improves the hyrotrader page with pipeline-health warnings.

## Files Changed

### 1. `audit_dashboard/template.html`

**What changed:**
- Updated `getResolvedTradePnl()` to auto-compute **net PnL** (gross minus transaction cost) for non-crypto picks when `net_pnl_pct` is missing. This fixes the Commodities/ETF tile bug where gross PnL was displayed while the modal showed net PnL.
- Replaced the vague `? Guide` button tooltip with: *"How to find edge: the exact filters, definitions, and what to avoid (based on 4,618 closed-pick analysis)"*.
- Overhauled the `? Guide` overlay content with data-driven findings:
  - **Crypto Confidence 0.85–0.90** is the verified sweet spot (82% WR, PF 11.8).
  - **Proven ML strategies** yield 79.4% WR, PF 11.34 (n=199).
  - **R:R 1.5–2.0** is the only profitable band; ≥2.0 and <1.0 are both harmful.
  - **Confidence is NOT global** — FOREX, EQUITY, and COMMODITY each have different optimal buckets.
  - **High-grade A/B is NOT an edge** (49.3% WR, PF 0.66).
  - Corrected the "Best Filter by Asset Class" table to reflect that only crypto has a verified PF > 1.5 edge.
  - Updated the "Maximum Conviction Combo" to the verifiable combo: **PROVEN strategy + confidence ≥ 0.8** (71.3% WR, PF 13.21, n=94). Previous "score ≥ 50 + Trust ≥ 3" claims were unverifiable because the `score` field is missing from most closed-pick records.
- Updated the **Proven Only** button tooltip to honestly describe its behavior: it filters by the manual trust registry (`_TRUST_PROVEN_STRATEGIES` / `_TRUST_PROVEN_SYSTEMS`), not by live empirical closed-pick performance.
- Updated the **Smart Picks** button tooltip to disclose that closed-pick analysis cannot verify it as an edge because confluence/score fields are historically missing.

**Why:** The overlay previously contained inflated or unverifiable statistics that misled users about where the actual edge was. After analyzing 4,618 closed picks, only a handful of filters (ML-proven strategies, confidence 0.8–0.9, R:R 1.5–2.0) showed genuine profitability. The tile/modal mismatch for non-crypto PnL also created false confidence in thin edges.

### 2. `alpha_engine/forward_validator.py`

**What changed:**
- Added a **data-quality gate** that rejects exit prices exceeding 20% beyond the recorded stop loss.
  - If `signal_type == "BUY"` and `exit_price < stop_loss * 0.8` → `exit_reason = "INVALID_EXIT_BEYOND_SL"`.
  - If `signal_type == "SELL"` and `exit_price > stop_loss * 1.2` → `exit_reason = "INVALID_EXIT_BEYOND_SL"`.
- Picks with `INVALID_EXIT_BEYOND_SL` are marked `status = "STALE"` and are **not appended to `newly_closed`**.
- A `DATA_QUALITY_REJECT` log entry is emitted for auditing.

**Why:** We discovered 494 corrupted `ml_enhanced_TRXUSDT_1d_B_lightgbm` trades where `exit_price` was stuck at `0.06697` (a DOGE-like price) instead of TRX's actual ~$0.31 price. This produced phantom −79% losses that dominated the "top losers" view. The new gate prevents any similar price-feed corruption from poisoning the closed-pick book in the future.

### 3. `audit_dashboard/hyrotrader/index.html`

**What changed:**
- Added a **data-quality banner** above the picks table that appears when ≥50% of the `hyrotrader_enhanced_picks.json` rows have missing symbol, direction, or price data.
- If **all** rows are invalid, the table now renders a clear error message instructing the user to inspect the upstream generator or run `python tools/hyro_pick_performance_validator.py --save`.
- Individual invalid rows are rendered with reduced opacity and a "skipped" note instead of producing broken table cells.

**Why:** The hyrotrader page was loading 7 picks where every numeric field (`entry_price`, `stop_loss`, `take_profit`, `pnl_pct`) was `null`. The old UI silently rendered "No numeric prices in JSON yet," which gave no indication that the pipeline itself was broken. The new banner makes the stale-pipeline state immediately obvious.

## Quant Findings (from 4,618 closed picks)

| Filter / Cohort | n | WR | PF | Avg PnL |
|---|---|---|---|---|
| All closed picks | 4,618 | 32.3% | 0.40 | −0.145% |
| Proven ML strategies | 199 | 79.4% | 11.34 | +0.080% |
| Proven + CONF ≥ 0.8 | 94 | 71.3% | 13.21 | +0.113% |
| CONF 0.8–0.9 | 104 | 69.2% | 10.39 | +0.103% |
| R:R 1.5–2.0 | 217 | 55.8% | 3.15 | +0.048% |
| R:R ≥ 2.0 | 4,017 | 29.5% | 0.40 | −0.161% |
| R:R < 1.0 | 127 | 25.2% | 0.03 | −0.278% |
| High-grade A/B | 483 | 49.3% | 0.66 | −0.078% |
| Quan Engine (all) | 3,923 | 29.0% | 0.38 | −0.173% |
| ML-Enhanced (all) | 588 | 55.1% | 1.77 | +0.019% |
| SMART PICKS proxy | ~0 | — | — | — |

**Key takeaways:**
1. The only verified edges are **ML-enhanced proven strategies** and **high-confidence (0.8–0.9) crypto picks**.
2. `quan_engine` scalps are deeply unprofitable overall (29% WR).
3. **High-grade A/B**, **Smart Picks**, and broad **R:R ≥ 1.5** filters are **not edges**.
4. Non-crypto closed-book data does not support a PF > 1.5 edge in any category.

## Verification

- Ran `python tmp_edge_analysis3.py` against `alpha_engine/data/closed_picks.json`.
- Inspected rendered non-crypto panel via Playwright screenshots (`screenshots/non_crypto_panel.png`, `commodity_card.png`, `etf_card.png`).
- Confirmed `forward_validator.py` syntax is valid (`python -c "import py_compile; py_compile.compile('alpha_engine/forward_validator.py', doraise=True)"`).
- Confirmed `audit_dashboard/template.html` and `hyrotrader/index.html` load without syntax errors in local server (`python tools/serve_local.py`).

## Related Issues

- Corrupted TRXUSDT closed picks (494 records) were previously purged from `alpha_engine/data/closed_picks.json` and `ml_crypto_predictor/enhanced_models/live_picks/all_picks_log.json` in a separate data-cleanup step.
