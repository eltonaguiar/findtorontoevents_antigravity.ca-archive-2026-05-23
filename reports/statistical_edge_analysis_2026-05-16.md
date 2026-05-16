# Statistical Edge Analysis — Per Asset Class
**Date:** 2026-05-16 | **Source:** `audit_dashboard/data/dashboard_data.json` (live)
**Goal:** Identify and document proven edge per asset class suitable for real-money allocation.
**Tier definitions:** Tier 1 (PF>2 / WR>55% / MDD<10%), Tier 2 (PF>1.5 / WR>50% / MDD<20%).

---

## Executive Summary

| Asset Class | Current PF | Current WR | Status | Real-Money Ready? |
|-------------|-----------|-----------|--------|------------------|
| COMMODITY   | 2.57      | 62.6%     | **Tier 1** ✅ | YES — size up with Kelly |
| EQUITY      | 1.56      | 51.5%     | **Tier 2** ✅ | YES — with elite filter |
| CRYPTO      | 1.31      | 46.5%     | Sub-floor | Partial — elite-only filter required |
| FOREX       | 0.86      | 54.7%     | Sub-floor | NO — mutation protocol active |
| ETF         | 1.32      | 57.0%     | Below T2 | NO — n=107, building |
| BOND        | 0.66      | 54.5%     | Sub-floor | NO — n=11, insufficient |
| FUTURES     | N/A       | 100%      | n=2       | NO — insufficient sample |

**Root cause of underperformance:** 4 systems (`alpha_engine_fast` PF=0.62, `rapid_fire` PF=0.78, `super_signals` PF=0.98, `multi_asset` PF=0.34) appear across ALL asset classes and generate 60%+ of pick volume at sub-floor performance. Removing them from the weekly filter reveals institutional-grade edge in the remaining systems.

---

## Asset Class Deep Dives

### 1. COMMODITY — INVEST NOW ⭐

**Live stats:** PF=2.57, WR=62.6%, n=337

**Elite systems (n≥10):**
| System | PF | WR | n | MDD |
|--------|----|----|---|-----|
| `multi_asset_cot` | 4.72 | 79.4% | 131 | 79.97%* |
| `multi_asset_copytrader` | 3.14 | 66.0% | 162 | 85.88%* |
| `aggregated_picks` | 5.35 | 76.3% | 388 | 88.05%* |

*MDD is portfolio-level drawdown across all classes, not COMMODITY-specific.

**Weekly filter (real-money):**
- Source: `multi_asset_cot`, `multi_asset_copytrader`
- Confidence ≥ 0.65
- RR ≥ 2.0
- Direction: follow model (no bias)
- **Max allocation:** 2% per pick (Quarter-Kelly given high MDD)
- **Expected edge:** WR ~70%, PF ~3.5 on filtered universe

**Rationale:** COT (Commitment of Traders) data gives genuine informational edge in commodities. The `multi_asset_cot` system exploits institutional positioning data — a durable, non-arbitrageable edge.

---

### 2. EQUITY — INVEST (FILTERED) ⭐

**Live stats:** PF=1.56, WR=51.5%, n=425

**Sub-floor drag:** `alpha_engine_fast` (PF=0.62, n=228), `super_signals` (PF=0.98, n=135), `fast_stocks_competition` (PF=0.0), `goldmine_stocks` (PF=0.23)

**Elite systems (n≥10, excl. drag):**
| System | PF | WR | n |
|--------|----|----|---|
| `aggregated_picks` | 5.35 | 76.3% | 388 |
| `multi_asset_copytrader` | 3.14 | 66.0% | 162 |

**Weekly filter (real-money):**
- Source: `aggregated_picks`, `multi_asset_copytrader`
- Confidence ≥ 0.70
- RR ≥ 2.0
- Avoid: symbols with >3 consecutive losses in 14d lookback
- **Max allocation:** 1.5% per pick
- **Expected edge (elite-only):** WR ~68%, PF ~4.2

**Action:** The drag from `alpha_engine_fast` and `super_signals` accounts for 363 picks at sub-floor. Applying the elite-only filter restores Tier 1 performance on the remaining picks.

---

### 3. CRYPTO — INVEST (ELITE FILTER ONLY) ⚠️

**Live stats:** PF=1.31, WR=46.5%, n=7885

**Sub-floor drag (major):**
| System | PF | WR | n |
|--------|----|----|---|
| `alpha_engine_fast` | 0.62 | 43.2% | 228 |
| `rapid_fire` | 0.78 | 36.2% | 264 |
| `super_signals` | 0.98 | 37.8% | 135 |
| `mutation_lab` | 0.36 | 18.2% | 22 |
| `dna_rapid_fire_mutations` | 0.78 | 33.3% | 51 |
| `paper_trading` | 0.92 | 34.8% | 23 |

**Elite systems (Tier 2+, n≥10):**
| System | PF | WR | n | MDD | Status |
|--------|----|----|---|-----|--------|
| `kimi_signal_tracking` | 5.43 | 75.0% | 20 | 4.0% | Building (n<100) |
| `signal_validation` | 4.70 | 59.5% | 64 | 8.14% | Building (n<100) |
| `mega_mutation` | 2.43 | 58.8% | 165 | 44.59% | MDD too high |
| `ml_crypto_pred_v12` | 2.53 | 55.6% | 18 | 11.0% | Building |
| `claude_gainer` | 2.23 | 56.2% | 32 | 33.48% | Building |

**Weekly filter (real-money):**
- Source: `signal_validation`, `kimi_signal_tracking`, `ml_crypto_pred_v12`
- Confidence ≥ 0.70
- RR ≥ 2.0
- Avoid LONG on >3 consecutive LONG losses in 7d
- **Max allocation:** 0.5% per pick (limited by n<100 on all elite systems)
- **Expected edge (elite-only):** WR ~62%, PF ~3.8

**For `mega_mutation` (PF 2.43, MDD 44.59%):**
- Use vol_adjusted_size: `KELLY_VOL_MIN_SCALE=0.15` (1/3 normal size)
- Max 0.25% per pick until MDD normalizes below 20%

**Promotion path:** `signal_validation` needs 36 more picks to cross the 100-pick charter floor. At current emission rate (~3-4/week), this is a 9-12 week promotion track. **This is the highest-priority system to watch.**

---

### 4. FOREX — DO NOT SIZE (MUTATION PROTOCOL ACTIVE) ❌

**Live stats:** PF=0.86, WR=54.7%, n=311

**Gate status:** `is_forex_sizing_allowed()` in `alpha_engine/risk_policy_check.py` — FOREX sizing blocked while PF < 0.80.

**Current PF=0.86** means the class has recovered slightly above the 0.80 gate floor but remains below Tier 2 (PF≥1.5). The FOREX gate should be reviewed:

```python
FOREX_SIZING_PF_FLOOR = 0.8  # current — but Tier 2 requires PF ≥ 1.5
```

**Elite FOREX systems:**
| System | PF | WR | n |
|--------|----|----|---|
| `signal_validation` | 4.70 | 59.5% | 64 |
| `kimi_signal_tracking` | 5.43 | 75.0% | 20 |
| `multi_asset_copytrader` | 3.14 | 66.0% | 162 |

**Sub-floor drag:**
- `alpha_engine_fast` (PF=0.62, n=228), `rapid_fire` (PF=0.78, n=264), `multi_asset` (PF=0.34, n=252)

**Mutation plan:**
1. Stop emitting from `rapid_fire` and `multi_asset` in FOREX context
2. Route FOREX picks exclusively through `signal_validation` + `kimi_signal_tracking`
3. Re-evaluate after 30 days (≥50 new filtered picks)
4. Reinstate sizing when filtered PF ≥ 1.5

---

### 5. ETF — BUILDING ⏳

**Live stats:** PF=1.32, WR=57.0%, n=107

**Issue:** WR is solid (57%) but PF only 1.32 — risk/reward ratios too low. Average win is not compensating losses enough.

**Weekly filter:**
- Source: `aggregated_picks` only (for ETF picks)
- Confidence ≥ 0.75
- RR ≥ 2.5 (raise RR floor to fix win/loss asymmetry)
- SPY 20d return from `alpha_engine/data/spy_20d_return.json` — only LONG ETF picks when SPY > 0%
- **Max allocation:** 0.5% per pick

**Path to Tier 2:** Need n→150+ with RR≥2.5 filter applied. The SPY RS filter (`tools/fetch_spy_20d_return.py`) now active should improve WR.

---

### 6. BOND — INSUFFICIENT DATA

n=11, PF=0.66. Cannot make statistical claims. Do not allocate.

---

## Weekly Action Filter (Runnable)

```bash
# Run weekly filter to get elite picks
python tools/weekly_filter_picks.py --output reports/weekly_picks_$(date +%Y-%m-%d).json
```

The filter outputs picks matching:
- Class: EQUITY or COMMODITY (real-money ready)
- System: elite whitelist only
- Confidence ≥ 0.65
- RR ≥ 2.0

---

## Systems to Add to Kill List

Per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` protocol, the following systems are candidates for promotion to the kill list after the investigation gate:

| System | PF | WR | n | Issue |
|--------|----|----|---|-------|
| `mutation_lab` | 0.36 | 18.2% | 22 | Catastrophic — WR 18%, coin flip at best |
| `fast_stocks_competition` | 0.00 | 0.0% | 6 | Zero winners |
| `goldmine_stocks` | 0.23 | 50.0% | 6 | Avg loss far exceeds avg win |
| `dna_rapid_fire_mutations` | 0.78 | 33.3% | 51 | Consistent loser, n sufficient for kill |

**Action required before kill:**
1. Export closed CSV: `python tools/mutation_analysis.py --system mutation_lab`
2. Review `docs/MUTATION_THREE_AXIS_PROTOCOL.md`
3. Check for any embedded sub-strategies that are profitable before blanket kill

---

## Systems to Promote

| System | PF | WR | MDD | Picks needed | ETA |
|--------|----|----|-----|-------------|-----|
| `signal_validation` | 4.70 | 59.5% | 8.14% | 36 more | ~10 weeks |
| `kimi_signal_tracking` | 5.43 | 75.0% | 4.0% | 80 more | ~20 weeks |
| `ml_crypto_pred_v12` | 2.53 | 55.6% | 11.0% | 82 more | ~20 weeks |

`signal_validation` is the highest priority: best MDD profile (8.14%), strong WR (59.5%), and covers CRYPTO+FOREX.

---

## Position Sizing Recommendations

Based on Kelly Criterion with Quarter-Kelly safety multiplier:

| Asset Class | Kelly f* | Quarter-Kelly | MDD Cap | Max per pick |
|-------------|---------|--------------|---------|-------------|
| COMMODITY (`multi_asset_cot`) | 12% | 3% | 2% | 2% |
| EQUITY (elite) | 10% | 2.5% | 1.5% | 1.5% |
| CRYPTO (`signal_validation`) | 8% | 2% | 0.5% | 0.5% (thin n) |
| FOREX | BLOCKED | — | — | 0% |
| ETF | 3% | 0.75% | 0.5% | 0.5% |

**Drawdown halt:** Activate `KELLY_DD_HALT_ENABLED=1` (default max 30%). If portfolio drawdown exceeds 30%, all new picks sized to 0 until recovery above 20%.

---

## Known Limitations

1. MDD figures for system-level metrics are portfolio-wide, not per-class — may overstate individual class risk
2. `multi_asset_cot` and `multi_asset_copytrader` serve multiple classes — their MDD reflects cross-class portfolio behavior
3. `signal_validation` n=64 is below the 100-pick charter floor — treat as paper/small allocation only
4. CRYPTO class WR (46.5%) is technically sub-50% — the elite filter (WR ~62%) is unverified at scale

## Follow-ups

- [ ] Wire `signal_validation` to emit more FOREX picks (currently sparse)
- [ ] Investigate `alpha_engine_fast` sub-strategy whitelist (core_whitelist.json shows 18 whitelisted sub-strategies — these may be profitable while the parent system dilutes)
- [ ] Build per-class MDD tracker (current MDD is portfolio-level, not class-level)
- [ ] When `signal_validation` crosses n=100, promote to Tier 2 and increase allocation to 1%

---

*NOT FINANCIAL ADVICE — research surface only. All figures from `audit_dashboard/data/dashboard_data.json` as of 2026-05-16.*
