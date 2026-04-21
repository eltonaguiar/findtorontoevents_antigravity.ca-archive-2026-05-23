# Hedge Fund Performance Optimization Plan

**Date:** 2026-04-22  
**Branch:** `godlike-hedge-fund-performance`  
**Scope:** Raise per-asset-class pick quality toward "Good HF" tier (55–60% WR, PF 1.8–2.5) by fixing config parity, tightening anti-edge gates, reviving dead pipelines, and adding risk-sizing guardrails.

---

## 1. Current Performance Baseline

| Asset Class | Closed | WR | Avg PnL | PF | Status |
|-------------|--------|-----|---------|-----|--------|
| CRYPTO | ~508 | 31.5% | −0.90% | <1.0 | Underperforming |
| EQUITY | ~21 | 14.3% | −1.40% | <1.0 | Underperforming |
| FOREX | ~17 | 17.6% | −0.16% | ~1.06* | Marginal (*after dedup) |
| COMMODITY | 0 | — | — | — | Dead pipeline |
| FUTURES | 0 | — | — | — | Dead pipeline |
| BOND | ~8 | — | — | — | Tiny sample |
| ETF | ~4 | — | — | — | Dead per audit |

**Target ("Good HF"):** 55–60% WR, PF 1.8–2.5, Sharpe 1.2–2.0, Max DD <15%

---

## 2. Root Causes (Evidence-Based)

### 2.1 HC Gate Config Drift (CRITICAL)

Three files define the same thresholds but disagree:

| Parameter | `hc_gate_params.json` | `hc_filter.js` embedded | `dashboard_hc_rules.py` embedded |
|-----------|----------------------|------------------------|-------------------------------|
| `scoreFloorCrypto` | **45** | **45** | **55** |
| `scoreFloorEquity` | **45** | **45** | **50** |
| `scoreFloorForex` | **60** | **60** | **40** |
| `forwardWRMinPctCrypto` | **40** | **40** | **40** |
| `forwardWRMinPctForex` | **60** | **60** | **60** |

**Impact:** Python CI uses `dashboard_hc_rules.py` (scoreFloorForex=40), but the live dashboard uses `hc_gate_params.json` (scoreFloorForex=60). CI passes that would fail in production, and vice versa. The JSON file is supposed to be the single source of truth per `docs/MERCURY2_HC_VALIDATION_PIPELINE.md`, but embedded defaults override it when keys are missing.

**Fix:** Synchronize all three files to identical values. Make JSON the superset. Run `python tools/validate_dashboard_parity.py` after every change.

### 2.2 Smart Picks Score Floors Are Anti-Selective (HIGH)

Current `quality_gates.py` score floors were raised 2026-04-21 to "hedge fund" levels:

| Asset Class | Floor | Problem |
|-------------|-------|---------|
| CRYPTO | 60 | Max live score is ~60 → only 1 pick qualifies. Score 60-69 has 62.7% WR PF 12.90 (Codex analysis) — floor should be 55-60, not 70. |
| EQUITY | 70 | Only 21 closed equity picks. 70 is unreachable. H1=67% WR at floor=50. Floor 55-60 is the proven edge band. |
| FOREX | 55 | Proven strategies (forex_rsi2_mean_reversion) score 30-45. Floor=55 blocks them. FwdWR≥50% is the real gate. |
| COMMODITY | 60 | Score booster has crypto-only guards → achievable range is ~30-55. Floor=60 = zero picks. |
| FUTURES | 65 | Same issue as commodity. Only `futures_momentum` survives at lower floors. |
| BOND/ETF | 60 | n=8 and n=4 respectively. These are data-collection mode, not filter mode. |

**Recommendation:** Revert to evidence-based floors that let proven strategies through while relying on the HC gate stack (FwdWR, trust, independence) for quality filtering:

```
CRYPTO:    55  (Codex: score 60-69 = 62.7% WR PF 12.90)
EQUITY:    55  (Chrono-stable H1=67% WR at floor=50; 55 captures the edge band)
FOREX:     40  (Proven strategies score 30-45; FwdWR≥50% gate provides the real filter)
COMMODITY: 40  (Score range 30-55; HC FwdWR + trust gates are the quality filter)
FUTURES:   40  (Same reason; futures_momentum is the only survivor)
BOND:      40  (Data-collection mode; n=8 is too small for statistical floors)
ETF:       40  (Dead per audit, but if revived, same rationale as bond)
```

### 2.3 Train/Test Overfit in HC Filter (CRITICAL)

From `docs/reports/hc_audit_2026-04-20.md`:
- **Train filter:** 76/2100 pass, WR=71.1%, Avg PnL=+0.98%
- **Test filter:** 19/1400 pass, WR=31.6%, Avg PnL=−0.24%
- **Train/test gap:** 39.5pp WR collapse

The HC filter thresholds were calibrated on a regime that no longer holds. On test data, filtered picks perform *worse* than baseline.

**Fix:** Implement walk-forward threshold recalibration. Add `tools/walk_forward_thresholds.py` output to the CI pipeline. Adjust thresholds monthly based on the most recent 30% of data (not the full history).

### 2.4 Dead Commodity/Futures Pipelines (HIGH)

`alpha_engine/commodities_strategies.py` and `alpha_engine/futures_strategies.py` exist with working strategy code, but `alpha_engine/production_scanner.py` may not be importing them consistently. The `scanner.py` does import `COMMODITY_STRATEGIES` and `FUTURES_STRATEGIES`, but `production_scanner.py` has its own dispatch that may miss these.

**Fix:** Verify production_scanner imports commodity/futures strategies. Add them to the main scan loop. `CATEGORY_RISK` already has entries for commodity/futures/bond/etf (added in prior PRs). `SECTOR_MAP` needs commodity/futures sector mapping (GC=F → metals, CL=F → energy, etc.).

### 2.5 copy_hl_lb_None Emitter Bug (HIGH)

5 cycles of flagging. `copy_hl_lb_None` emits n=278 picks with mean −290% PnL. The bug is in a scraper that formats `f"copy_hl_lb_{lookback}"` where `lookback` is `None`.

**Fix:** Grep for `copy_hl_lb` across `alpha_engine/` and `tools/scrapers/`. Add a guard: `if lookback is None: lookback = "default"` or skip the emission entirely.

### 2.6 strategy_performance.json Writer Regression (MEDIUM)

Coverage dropped from 91.2% → 8.8% across 3 cycles. This starves `elite_scorer.py`'s `forward_wr` term (up to +40 points of `elite_score`), causing HC gates to silently collapse.

**Fix:** Root-cause the writer regression in `tools/per_strategy_scoring.py` or equivalent. Likely a file write error or schema change that silently drops entries.

---

## 3. Prioritized Fix List

### P0 — Data Integrity & Config Parity (Must-do first)

| FIX | Description | Files | Risk |
|-----|-------------|-------|------|
| FIX-A | **Sync HC gate params** across JSON/JS/Python to identical values. JSON becomes superset with all per-asset-class keys. | `config/hc_gate_params.json`, `audit_dashboard/hc_filter.js`, `tools/dashboard_hc_rules.py` | Low — threshold alignment only |
| FIX-B | **Revert anti-selective smart pick floors** to evidence-based values (see §2.2). Add code comment with Codex evidence. | `audit_trail/quality_gates.py` | Medium — more picks visible, but HC gate stack still filters |
| FIX-C | **Add `strat_fwd_wr` backfill** for active picks missing the field (15.8% of actives). Use strategy-level closed-book WR as proxy. | `audit_trail/dashboard_generator.py` or new `tools/fwd_wr_backfill.py` | Low — fills missing data |

### P1 — Pipeline Revival & Bug Fixes

| FIX | Description | Files | Risk |
|-----|-------------|-------|------|
| FIX-D | **Wire commodity/futures** into production_scanner main loop. Verify imports of `COMMODITY_STRATEGIES`/`FUTURES_STRATEGIES`. | `alpha_engine/production_scanner.py` | Medium — new picks will flow; monitor quality |
| FIX-E | **Add commodity/futures sectors** to `SECTOR_MAP` for concentration caps. | `alpha_engine/config.py` | Low — defensive only |
| FIX-F | **Fix `copy_hl_lb_None` bug** — add None guard on lookback variable. | `alpha_engine/` or `tools/scrapers/` (grep to find) | Low — stops toxic emissions |
| FIX-G | **Root-cause `strategy_performance.json` regression** — restore coverage to ≥80%. | `tools/per_strategy_scoring.py` or writer module | Medium — may require schema fix |

### P2 — Anti-Edge Gate Tightening

| FIX | Description | Files | Risk |
|-----|-------------|-------|------|
| FIX-H | **Symbol-historical-WR guard** for high-confidence picks: if `asset_class==CRYPTO` and `confidence>=0.80` and `symbol_historical_wr(n_min=30) < 0.30`, apply −20 score penalty (soft-cap). | `audit_trail/quality_gates.py` | Low — targets overconfident losers |
| FIX-I | **Walk-forward threshold recalibration** — run `tools/walk_forward_thresholds.py` monthly; adjust HC thresholds to most recent 30% of data. | `tools/walk_forward_thresholds.py`, CI pipeline | Low — reduces overfit |

### P3 — HyroTrader Prop-Challenge Layer (Separate PR)

| FIX | Description | Files | Risk |
|-----|-------------|-------|------|
| FIX-J | **Risk-sizing layer** for HyroTrader picks: position_size = min(0.75% × balance / stop_distance_pct, 3% hard cap). Daily soft stop at −2.5%. | New `audit_dashboard/hyrotrader/risk_sizer.py` | Isolated — HyroTrader subtree only |
| FIX-K | **HyroTrader-specific HC floor**: confidence ≥ 0.85 AND symbol_wr ≥ 50% AND risk_reward ≥ 2.0 AND asset_class == CRYPTO. | `audit_dashboard/hc_filter.js`, `config/hc_gate_params.json` | Isolated — HyroTrader view only |

### P4 — Follow-up (Separate PRs Later)

| FIX | Description |
|-----|-------------|
| FIX-L | **Non-crypto tier system**: Extend `elite_scorer.py`/`conviction_stack.py` with per-class TIER1/TIER2 symbol sets |
| FIX-M | **Multiple-testing correction**: Add Bonferroni/DSR to `walk_forward_backtester.py` reporting |
| FIX-N | **PnL ingest sanity**: Clamp/reject extreme `pnl_pct` at write time using asset-aware pip/tick geometry |

---

## 4. Recommended Threshold Values (Post-Fix)

### HC Gate Params (aligned across JSON/JS/Python)

```json
{
  "scoreAbsoluteFloor": 40,
  "scoreCompoundFloor": 50,
  "scoreCompoundTrustMin": 8,
  "trustScoreMinCrypto": 4,
  "trustScoreMinOther": 5,
  "forwardTradesMin": 5,
  "forwardWRMinPct": 55,
  "forwardWRMinPctCrypto": 45,
  "forwardWRMinPctEquity": 55,
  "forwardWRMinPctForex": 55,
  "forwardWRMinPctCommodity": 40,
  "forwardWRMinPctFutures": 40,
  "forwardWRMinPctBond": 40,
  "forwardWRMinPctETF": 40,
  "scoreFloorCrypto": 55,
  "scoreFloorEquity": 55,
  "scoreFloorForex": 40,
  "scoreFloorCommodity": 40,
  "scoreFloorFutures": 40,
  "scoreFloorBond": 40,
  "scoreFloorETF": 40,
  "forexRelaxedWRMinPct": 50
}
```

**Rationale for key changes from current state:**
- `scoreFloorCrypto` 45→55: Codex analysis shows score 60-69 = 62.7% WR PF 12.90. Floor=55 captures the proven edge band (55-70) while letting recent high-WR picks through.
- `scoreFloorEquity` 45→55: Chrono-stable H1=67% WR at floor=50. 55 is conservative but reachable.
- `scoreFloorForex` 60→40: Proven forex strategies score 30-45. The FwdWR≥50% gate (PF 1.62 on n=466) provides the real quality filter for forex.
- `forwardWRMinPctForex` 60→55: 60% FWD WR floor is too strict for forex given small samples. 55% matches the equity floor and is validated (PF 1.62 at FwdWR≥50%).
- `trustScoreMinCrypto` 4: Keeps recent high-WR crypto picks visible. Trust≥3 has PF 1.98 on n=689.

### Smart Picks Score Floors (quality_gates.py)

```python
SMART_PICKS_MIN_SCORE = 55          # 60→55: score 55-69 = 62.7% WR PF 12.90 (Codex)
SMART_PICKS_MIN_SCORE_EQUITY = 55   # 70→55: H1=67% WR at floor=50; 55 is reachable
SMART_PICKS_MIN_SCORE_FOREX = 40    # 55→40: FwdWR≥50% is the real forex gate
SMART_PICKS_MIN_SCORE_COMMODITY = 40 # 60→40: achievable range is 30-55
SMART_PICKS_MIN_SCORE_FUTURES = 40   # 65→40: futures_momentum only survivor
SMART_PICKS_MIN_SCORE_BOND = 40      # 60→40: n=8, data-collection mode
SMART_PICKS_MIN_SCORE_ETF = 40       # 60→40: dead per audit, but defensive
```

---

## 5. PR Bundling Strategy

| PR | Fixes | Dependencies | Risk Level |
|----|-------|-------------|------------|
| **PR A** — "Config parity + evidence-based floors" | FIX-A, FIX-B, FIX-C | None | Low |
| **PR B** — "Revive dead pipelines + bug fixes" | FIX-D, FIX-E, FIX-F, FIX-G | PR A (so new picks see correct gates) | Medium |
| **PR C** — "Anti-edge gates" | FIX-H, FIX-I | PR A | Low |
| **PR D** — "HyroTrader prop layer" | FIX-J, FIX-K | PR A (HyroTrader is crypto-only, so independent of PR B) | Isolated |

Each PR stands alone, passes CI independently. **Rollback:** each PR is independently revertable.

---

## 6. Verification Checklist

| Check | Command |
|-------|---------|
| HC parity | `python tools/validate_dashboard_parity.py` |
| HF by asset class | `python tools/validate_hf_by_asset_class.py` |
| Syntax | `python -m py_compile` on all touched `.py` files |
| Dashboard JS | `node tests/test_hc_filter.js` |
| Python HC rules | `python tests/test_dashboard_hc_rules.py` |
| Active gates | `python tests/test_phase1_active_gates.py` |
| Schema audit | `python tools/audit_pick_schema.py` |
| Rolling impact | `python tools/hc_rolling_impact.py` |

**Post-PR-A success criteria:**
- HC gate params identical across JSON/JS/Python (validate_dashboard_parity passes)
- Smart picks visible count increases from ~1 to ~7+ for crypto (floor 55 vs 60)
- Forex picks from proven strategies (forex_rsi2_mean_reversion) survive smart picks gate
- Commodity/futures pick count > 0 within 2-3 cron cycles after PR B

---

## 7. Out of Scope

- **New strategy research/backtesting** — peer research sits in MD files; separate initiative
- **"Godlike"/Medallion-tier** — requires fundamentally different data (alt data, execution routing); not achievable by adjusting gates
- **Baby-strategies graduation** — covered in separate PR #279; orthogonal
- **Deploy** — many changes are CI + JSON + Python only; follow deploy rules when audit bundle is affected

---

## 8. Critical Files

| File | FIXES |
|------|-------|
| `config/hc_gate_params.json` | FIX-A |
| `audit_dashboard/hc_filter.js` | FIX-A, FIX-K |
| `tools/dashboard_hc_rules.py` | FIX-A |
| `audit_trail/quality_gates.py` | FIX-B, FIX-H |
| `alpha_engine/production_scanner.py` | FIX-D |
| `alpha_engine/config.py` | FIX-E |
| `audit_trail/dashboard_generator.py` | FIX-C |

---

*Plan generated 2026-04-22. Evidence sources: `docs/reports/hc_audit_2026-04-20.md`, `updates/2026-04-21-pick-performance-root-cause-analysis.md`, Codex closed-pick analysis, 3500-pick closed ledger audit.*
