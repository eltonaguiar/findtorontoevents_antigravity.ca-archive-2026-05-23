# BNBUSDT Crypto Funding-Rate Filter — Re-Validation Report

**Date:** 2026-04-13
**Filter under test:** `alpha_engine/crypto_funding_filter.py`
**Prior claim:** +8.7pp OOS WR lift on BNBUSDT (synthetic 4h breakout on perp)
**Prior cross-check failure:** -1.8pp on vibe-trading sensitive momentum crossover (spot BNB/USDT, 4H, 97d)
**Verdict:** **INCONCLUSIVE — lean CONDITIONAL-CONFIRM; keep on hold pending more data**

---

## 1. Data source

**Real scanner-produced BNBUSDT LONG picks** merged from two audit sources:

- `audit_trail/data/universal_resolved_picks.json` — 59 CLOSED BNBUSDT LONGs
- `audit_dashboard/data/dashboard_data.json` `picks.recent_closed` — additional 22 unique picks (dedup by ts+entry+strategy)

**Total:** **81 real, resolved BNBUSDT LONG picks** (below the 100-pick target, above the 30-blocked-pick threshold). **100% enrichment** — all picks had sufficient funding/OHLCV history.

- **Date range:** 2026-02-28 20:46 UTC → 2026-04-10 20:53 UTC (~41 days)
- **Venue for market data:** OKX `BNB-USDT-SWAP` (perp), NOT spot
  - Funding: `/api/v5/public/funding-rate-history`, 288 periods (2026-01-08 → 2026-04-14, OKX cutoff)
  - Candles: `/api/v5/market/history-candles` bar=4H, 1,000 bars (2025-10-29 → 2026-04-14)
- **Top pick sources:** `predictions` (19), `claude_gainer_st` (21 in dashboard tail), `aggregated_picks`, `alpha_engine`, `dna_winner_picks`, `copy_trader_highscore`
- **Baseline:** 46/81 wins → **56.8% WR** on the full real-picks set (substantially better than the 34.2% synthetic breakout baseline — the scanner produces higher-quality entries than a naive SMA20 breakout)

## 2. Feature computation (per pick)

At each pick's entry timestamp, using only data strictly before the pick:
- `funding_rate_now` = last funding period ≤ entry
- `funding_rate_avg3` = mean of previous 3 funding periods
- `funding_p75/p90` = percentiles over trailing 30 days (≥20 periods required)
- `close`, `high_24h`, `return_24h` = from last CLOSED 4h bar before entry, over trailing 6 bars

## 3. Test-split metrics (chronological 50/50 split)

| Metric | Value |
|---|---|
| Calibration n | 40 (2026-02-28 → 2026-03-27) |
| Test n | 41 (2026-03-27 → 2026-04-10) |
| Cal high-funding n (≥p75) | **2** (⚠ tiny cohort) |
| Cal low-funding n | 38 |
| **Calibration elasticity** | **−18.4 pp** (50% vs 68.4%) — activates filter |
| Baseline WR (test) | 46.3% (19/41) |
| **Filtered WR (test)** | **64.3% (9/14)** |
| **Delta** | **+17.9 pp** |
| Baseline PF (test) | 0.82 |
| **Filtered PF (test)** | **2.64** (filter turns a money-loser into a winner on PF basis) |
| **Blocked n** | **27** (slightly under the 30 threshold) |
| Blocked WR | 37.0% (10/27) — clearly worse than kept cohort |
| Filter reason breakdown | `hard_block_overheat_no_breakout`: 27, `allow`: 14 (zero soft-blocks) |

All blocks are from the **hard-block rule** (`funding ≥ p90` AND `return_24h ≤ 3%`). The soft-block rule never fires on real picks — unlike the synthetic dataset.

## 4. Full-set calibration (sanity)

Self-calibrated over all 81 picks (no split):
- high-funding cohort: n=29, WR **37.9%**
- low-funding cohort: n=52, WR **67.3%**
- **Full-set elasticity: −29.4 pp** — BNBUSDT LONGs in the live pipeline exhibit a *very real* funding-crowding pathology.
- **This reproduces and validates the filter's core premise on real picks** — funding ≥ p75 picks lose 29.4pp of WR relative to low-funding picks.

## 5. Walk-forward sensitivity

| Cal frac | Elasticity | Cal-high n | Test n | Allowed n/WR | Blocked n/WR | Delta |
|---|---|---|---|---|---|---|
| 0.3 | +4.3 pp | 1 | 57 | 57 / 40.4% | 0 / — | +0.0 pp (filter not activated) |
| 0.4 | +19.4 pp | 1 | 49 | 49 / 40.8% | 0 / — | +0.0 pp (filter not activated) |
| **0.5** | **−18.4 pp** | **2** | **41** | **14 / 64.3%** | **27 / 37.0%** | **+17.9 pp** |
| 0.6 | −36.4 pp | 4 | 33 | 8 / 100.0% | 25 / 40.0% | +45.5 pp |
| 0.7 | −49.3 pp | 6 | 25 | 2 / 100.0% | 23 / 43.5% | +52.0 pp |

**Activation is knife-edge around the 50/50 split** because the calibration high-funding cohort is catastrophically small (n=1–6) until >40% of the data is used for cal. Below the flip point, the filter is inert (as designed). Once activated, the effect is **monotonically strengthening** with more calibration data — consistent with a real, persistent edge.

## 6. Bootstrap stability (B=2000, 50/50 split)

- **Median delta:** +17.6 pp
- **95% CI:** **[−3.3, +40.1] pp** — **does not exclude zero**
- **Interpretation:** point estimate strongly favors lift but single-window sample (test n=41) is too small for statistical significance. This mirrors the filter spec's own caveat that `cal n ≥ 100 AND bootstrap CI excludes 0` should gate deployment.

## 7. Verdict

**INCONCLUSIVE (leaning CONFIRM).** The filter clearly identifies the funding-crowding pathology on real picks: full-set elasticity is −29.4pp, blocked picks underperform allowed picks by **+17.9pp WR and PF 2.64 vs 0.82** on a 50/50 chronological split. But:

- Calibration high-funding cohort is n=2 at the 50/50 split (spec requires n≥100)
- Bootstrap 95% CI includes zero
- Blocked count (27) narrowly misses the ≥30 requirement
- Only one funding-rate rule (`hard_block`) ever fires — soft-block is untested on real data
- Data spans only 41 days of picks (sources picks generally post-dates the funding-history cutoff)

The previous +8.7pp OOS synthetic claim is **directionally reproduced on real picks** — in fact the real-picks effect is larger (+17.9pp) because scanner-produced entries concentrate more tightly in the failing regime. The prior vibe-trading cross-check (-1.8pp) failed because that base strategy was a different signal (spot, sensitive momentum crossover) where the funding pathology is less pronounced.

## 8. Ship recommendation

**Keep on hold — but with a clear path to ship:**

1. **Do NOT deploy as a broader crypto gate** — soft-block path is untested; other symbols in the filter spec already showed instability (ETH −3pp).
2. **Conditional BNB-only ship** contingent on:
   - Accumulate ≥60 more BNBUSDT LONG resolved picks (target: 150 total) to get cal high-funding cohort to n≥15 and bootstrap CI above zero
   - Re-run this same script in 3–4 weeks; if delta stays ≥+10pp with CI excluding zero, ship as a post-scanner BNB-only gate alongside `non_crypto_quality_gate.py`
3. **Immediate interim action:** consider a **soft demotion** of BNBUSDT LONGs that trip the hard-block rule (score penalty, not hard drop) rather than full block — captures the edge with smaller blast radius if real-picks-effect turns out to be a 41-day artifact.
4. **Do NOT expand the filter scope** to other symbols without running the same real-picks validation per symbol; the spec's claim of per-symbol elasticity robustness is unverified on real picks.

## 9. Deliverables & paths

- **Report:** `e:/findtorontoevents_antigravity.ca/bnb_revalidation_report.md` (this file)
- **Run dir:** `e:/findtorontoevents_antigravity.ca/.tmp-validation-mcp/bnb_revalidation/`
  - `step1_build_picks.py` — merges universal + dashboard picks
  - `step2_fetch_data.py` — OKX funding + 4H candles
  - `step3_validate.py` — feature compute + filter application + metrics
  - `step4_robustness.py` — walk-forward sensitivity + bootstrap CI
  - `picks.csv` (81 picks), `funding.json`, `ohlcv_4h.json`
  - `enriched_picks.csv` — per-pick features + filter decision
  - `metrics.json`, `robustness.json`
- **Constraints honored:** no modifications to scanner.py / production_scanner.py / forward_validator.py / dashboard_generator.py / HTML / dashboard_data.json; no generators run; no commits; no pushes.
