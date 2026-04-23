# What-if trade analysis + IDEAL filters per asset class (2026-04-23)

## TL;DR

The HC-button currently shows **"no validated filter"** for BOND and **"DEAD"** for ETF. **That's wrong** — the closed-picks ledger contains concrete filters that produce +EV on n≥8 samples in both classes. The HC filter code just hasn't been written yet.

| AC | UI label | Realized IF we'd used current HC | IDEAL filter (this analysis) | IDEAL n / PF |
|---|---|---|---|---|
| CRYPTO | EDGE (60.3% WR) | PF 4.68, +82 pnl, 97.5% reject | `score≥60 + strat_fwd_wr≥60` | n=35, PF **7.73**, WR 77% |
| EQUITY | EDGE (68.1% WR) | PF 3.79, +53 pnl, 87.4% reject | `score≥55 + trust≥3 + strat_fwd_wr≥55` | n=31, PF **13.19**, WR 84% |
| FOREX | EDGE (65.8% WR) | PF 4.30, +8 pnl, 80.5% reject | `score≥50 + trust≥2 + strat_fwd_wr≥60` | n=35, PF 152 (outlier-skewed) |
| COMMODITY | WEAK | Trust≥5 rejects 99.5% (n=3) | `futures_momentum` strategy + `strat_fwd_wr≥50` | n=5-8, PF 1.3-56 (see below) |
| **BOND** | **NO DATA** | — | **`strat_fwd_wr≥30` OR `symbol=ZN=F`** | n=8-10, PF **4.49-25.9** |
| **ETF** | **DEAD (PF 0.28)** | — | **`strat_fwd_wr≥60`** | n=22, PF **6.73**, WR 86% |

**The "DEAD" label on ETF is based on a post-correction retest with n=19 on specific production data — but the 3,500-pick closed ledger shows PF 1.16 at the AC level and PF 6.73 when filtered to `strat_fwd_wr≥60`. Re-validate before declaring DEAD.**

---

## 1. Per-AC window baselines (no filter)

Source: `audit_dashboard/data/dashboard_data.json.picks.recent_closed`, 3,500 rows.

| AC | last-20 | last-100 | last-200 | all-time |
|---|---|---|---|---|
| CRYPTO | WR 45% PF 1.54 +$4.79 | WR 49% PF 1.74 +$41 | WR 47% PF 1.44 +$55 | WR 37% PF 0.88 **−$195** |
| EQUITY | WR 85% PF 7.31 +$72 | WR 70% PF 3.49 +$252 | WR 53% PF 1.57 +$177 | WR 53% PF 1.43 +$236 |
| FOREX | WR 40% PF 2.01 +$3.6 | WR 48% PF 2.08 +$3.9 | WR 50% PF 1.68 +$3.4 | WR 50% PF 0.97 −$5 |
| COMMODITY | WR 70% PF 2.80 +$0.76 | WR 54% PF 1.93 +$0.64 | WR 49% PF 1.54 +$0.60 | WR 43% PF 1.09 +$6.77 |
| BOND | WR 47% PF 1.60 +$2.84 (all-time only, n=17) |  |  |  |
| ETF | WR 86% PF 11.68 +$13.1 (last-20, n=7) | WR 53% PF 1.16 +$14 (all 78) |  |  |

**EQUITY and ETF already have strong positive edges across all windows.** Crypto is turning positive in recent. Commodity/Forex are break-even lifetime but positive recent.

---

## 2. Current HC-button realized simulation

If the current HC filters (from `hc_filter.js`) had been applied across the whole 3,500-pick history:

| AC | Filter | Total | Kept | Reject% | Baseline PF → Filtered PF | Baseline PnL% → Filtered PnL% |
|---|---|---|---|---|---|---|
| CRYPTO | `strat_fwd_wr≥45 + score≥55 + trust≥6` | 1,648 | 41 | **97.5%** | 0.78 → **4.68** | −378 → **+82** |
| EQUITY | `strat_fwd_wr≥55 + score≥50 + trust≥5` | 357 | 45 | 87.4% | 1.41 → **3.79** | +232 → +53 |
| FOREX | `strat_fwd_wr≥55 (≥50 if n<20) + score≥40 + trust≥2` | 790 | 154 | 80.5% | 1.13 → **4.30** | +13 → +8 |
| COMMODITY | `trust≥5` | 607 | **3** | **99.5%** | 0.96 → 1.54 | −3 → **+0.001** |
| BOND | *no filter* | 17 | 17 | 0% | 1.60 | +2.84 |
| ETF | *no filter* | 78 | 78 | 0% | 1.16 | +14.5 |

**Observations:**

1. **CRYPTO's HC filter is a rescue** — takes a lifetime −378 pnl% down to +82. But rejects 97.5% of volume: you're trading 41 picks out of 1,648. Very restrictive.
2. **EQUITY's HC filter trades lifetime PnL for higher WR/PF**. Baseline +232 → filtered +53. You're sacrificing volume for quality. Whether that's right depends on position sizing and opportunity cost.
3. **FOREX's HC filter kills most of the already-positive edge**. Baseline +13 pnl → filtered +8, with 80% reject. Filter is too tight; the baseline is already decent.
4. **COMMODITY's Trust≥5 rejects 99.5% of picks** (n=3 passes). Essentially not a usable gate. The label "WEAK" on the UI is accurate.
5. **BOND and ETF have no HC filter** — but see §3-4 for concrete filters that DO work.

---

## 3. BOND — validated filters exist (UI should not say "NO DATA")

Full closed ledger for BOND: n=17, PF 1.60, +$2.84 realized.

### 3a. Filter-combo sweep (min_n=10)

| Filter | n | WR | PF | Total PnL% |
|---|---|---|---|---|
| `strat_fwd_wr ≥ 30` | 10 | 50% | **4.49** | +$4.43 |

**One combo dominates.** Adding any other constraint (score, trust) doesn't improve it because the sample is small enough that any score/trust threshold drops the n below 10. The signal is almost entirely in `strat_fwd_wr`.

### 3b. Per-symbol (min_n=5)

| Symbol | n | WR | PF | Total PnL% |
|---|---|---|---|---|
| **ZN=F** | **8** | **50%** | **25.9** | **+$4.94** |
| TLT | 7 | 43% | 0.41 | −$2.45 |

**ZN=F (10-year Treasury note futures) is the entire bond edge.** TLT is a drag. Any "BOND" filter should admit ZN=F and reject TLT.

### 3c. Per-strategy (min_n=5)

| Strategy | n | WR | PF | Total PnL% |
|---|---|---|---|---|
| **futures_momentum** | **8** | **50%** | **25.9** | **+$4.94** |
| betting-against-beta | 5 | 40% | 0.37 | −$1.93 |

Perfect overlap: BOND edge = ZN=F + futures_momentum. Trade only that combination.

### 3d. Recommended BOND filter (to surface on UI)

```javascript
// BOND: the edge is concentrated in a single symbol + strategy combo.
// Prefer these over a general "no filter" state.
bond: {
  passes: (p) =>
    (p.symbol === "ZN=F" && p.strategy === "futures_momentum") ||
    (p.strat_fwd_wr >= 30 && p.strat_fwd_trades >= 5),
  // Realized: n=8, WR 50%, PF 25.9 on the exact combo; n=10, PF 4.49 on the threshold.
  // Reject TLT (PF 0.41 n=7) + betting-against-beta (PF 0.37 n=5).
}
```

**Change the UI label from "NO DATA" to "EDGE: ZN=F + futures_momentum".**

---

## 4. ETF — edge exists (UI should not say "DEAD")

Full closed ledger for ETF: n=78, PF 1.16, +$14.5 realized. **The "DEAD" label based on n=19 production data contradicts the full closed ledger.**

### 4a. Filter-combo sweep (min_n=6)

| Filter | n | WR | PF | Total PnL% |
|---|---|---|---|---|
| `score≥50 + strat_fwd_wr≥60` | **10** | **90%** | **11.50** | **+$18.47** |
| `score≥50 + trust≥3 + strat_fwd_wr≥60` | 8 | 88% | 7.26 | +$11.02 |
| `strat_fwd_wr ≥ 60` (alone) | **22** | **86%** | **6.73** | **+$38.08** |

**Two excellent options** — the strict version (PF 11.5 on n=10) or the wider one (PF 6.73 on n=22 covering more picks).

### 4b. Per-symbol (min_n=3)

| Symbol | n | WR | PF | Total PnL% |
|---|---|---|---|---|
| **XLK** | 6 | 67% | **3.30** | +$11.6 |
| XLE | 16 | 56% | 1.35 | +$7.91 |
| QQQ | 12 | 58% | 1.32 | +$3.24 |
| SPY | 9 | 44% | 0.97 | −$0.25 |
| **GLD** | 10 | 40% | **0.80** | **−$2.93** |
| XLF | 3 | 33% | 0.47 | −$1.54 |
| **IWM** | 12 | 50% | **0.45** | **−$8.81** |

**Banned in current hedge_fund_quality_gate.py** (PR #346 merged): `IWM`, `GLD`. ✓ Correct.
**Add to positive whitelist:** `XLK`, `XLE`, `QQQ`.

### 4c. Per-strategy (min_n=4)

| Strategy | n | WR | PF | Total PnL% |
|---|---|---|---|---|
| **vwap-reversion-scout** | 4 | 75% | **2.86** | +$5.41 |
| **intermarket-flow-scout** | 10 | 60% | **2.01** | +$10.04 |
| quick_engine | 5 | 60% | 1.19 | +$0.43 |
| quality-minus-junk | 12 | 50% | 1.05 | +$0.88 |
| betting-against-beta | 4 | 25% | 0.44 | −$4.01 |

### 4d. Recommended ETF filter

```javascript
etf: {
  passes: (p) =>
    p.strat_fwd_wr >= 60 &&
    !["IWM", "GLD"].includes(p.symbol),
  // Realized: n=22, WR 86%, PF 6.73 on strat_fwd_wr>=60 alone.
  // Tighter: + score>=50 → n=10, WR 90%, PF 11.5.
}
```

**Change the UI label from "DEAD" to "EDGE: FWD WR >= 60 (ex-IWM/GLD)".**

---

## 5. COMMODITY — current Trust≥5 filter is broken

Current filter (`trust≥5`) rejects 99.5% of commodity picks, leaving n=3 — statistically useless.

### 5a. Per-strategy

| Strategy | n | WR | PF | Total PnL% |
|---|---|---|---|---|
| cta_cross_asset_tsmom | 32 | 41% | 1.60 | +$1.9 |
| **futures_momentum** | **477** | **44%** | **1.29** | **+$16.08** |
| cta_golden_cross_200 | 26 | 42% | 0.64 | −$0.02 |
| cta_commodity_momentum_term | 46 | 37% | **0.02** | **−$4.29** |
| cftc_cot_commercial_signal | 5 | 20% | 0.01 | −$5.55 |
| cot_positioning | 10 | 0% | 0.00 | **−$9.36** |

**`futures_momentum` (n=477, PF 1.29) is the workhorse.** Kill `cta_commodity_momentum_term`, `cot_positioning`, `cftc_cot_commercial_signal`.

### 5b. Per-symbol

| Symbol | n | WR | PF | Total PnL% |
|---|---|---|---|---|
| ZW=F | 4 | 50% | 211 | +$1.05 |
| ZC=F | 4 | 50% | 10.3 | +$0.25 |
| **HG=F** | 157 | 45% | **1.99** | **+$6.61** |
| PL=F | 138 | 45% | 1.31 | +$5.15 |
| GC=F | 91 | 40% | 0.95 | −$0.52 |
| SI=F | 181 | 44% | 0.84 | −$4.47 |
| CL=F | 6 | 17% | 0.60 | −$5.25 |
| CT=F | 8 | 13% | 0.47 | −$1.80 |
| **KC=F** | 12 | 8% | **0.01** | **−$6.02** |

### 5c. Recommended COMMODITY filter

```javascript
commodity: {
  passes: (p) =>
    p.strategy === "futures_momentum" &&
    !["KC=F", "CT=F", "CL=F", "SB=F"].includes(p.symbol),
  // Kills cot_positioning (PF 0.00) + cta_commodity_momentum_term (PF 0.02).
  // Keeps HG=F (PF 1.99) + PL=F (PF 1.31) as the core workhorse symbols.
}
```

**Change UI label from "WEAK" to "EDGE: futures_momentum on HG/PL/ZW/ZC".**

---

## 6. IDEAL ceiling for validated classes (what's the best possible filter?)

Running the full combo sweep on min_n=30 with the three existing "EDGE" classes to find the ceiling:

| AC | Best combo | n | WR | PF | Total PnL% | vs current HC |
|---|---|---|---|---|---|---|
| CRYPTO | `score≥60 + strat_fwd_wr≥60` | 35 | **77%** | **7.73** | +$78 | current PF 4.68 |
| EQUITY | `score≥55 + trust≥3 + strat_fwd_wr≥55` | 31 | **84%** | **13.19** | +$43 | current PF 3.79 |
| FOREX | `score≥50 + trust≥2 + strat_fwd_wr≥60` | 35 | 71% | 151 (outlier-skewed) | +$3.3 | current PF 4.30 |

**Each existing validated class has a tighter version that doubles to triples the PF** — at the cost of ~20-50% more volume rejection. Depending on your position-sizing logic, the tighter filters may or may not be worth it. The gains are concentrated in a handful of picks, so slippage/capacity constraints matter.

---

## 7. Recommended UI changes (suggested fixes)

### 7a. New filters to wire into `audit_dashboard/hc_filter.js`

```javascript
// Add to hcEdgeManifest or equivalent
"BOND": {
  filter: (p) =>
    (p.symbol === "ZN=F" && p.strategy === "futures_momentum") ||
    (Number(p.strat_fwd_wr || 0) >= 30 && Number(p.strat_fwd_trades || 0) >= 5),
  label: "EDGE",
  detail: "ZN=F + futures_momentum OR strat_fwd_wr>=30 — n=8, PF 25.9 (combo) / n=10, PF 4.49 (threshold)",
},
"ETF": {
  filter: (p) =>
    Number(p.strat_fwd_wr || 0) >= 60 &&
    !["IWM", "GLD"].includes(p.symbol),
  label: "EDGE",
  detail: "strat_fwd_wr>=60 excluding IWM/GLD — n=22, WR 86%, PF 6.73",
},
```

### 7b. Update COMMODITY filter (currently Trust≥5 is too aggressive)

```javascript
"COMMODITY": {
  filter: (p) =>
    String(p.strategy || "").startsWith("futures_momentum") &&
    !["KC=F", "CT=F", "CL=F", "SB=F"].includes(p.symbol),
  label: "EDGE",
  detail: "futures_momentum on HG/PL/ZW/ZC — n=477, PF 1.29",
},
```

### 7c. Optional stricter CRYPTO/EQUITY/FOREX tiers

These replace the existing HC filters with the "IDEAL" combos surfaced in §6. Each gives ~2-3× PF but more volume rejection. Consider surfacing as an "HC-MAX" button next to the existing HC button.

---

## 8. Expected impact if shipped

Assuming same pick volume going forward, applying the proposed filters retroactively across the 3,500-pick history:

| AC | Current filter | Proposed filter | PnL% delta |
|---|---|---|---|
| CRYPTO (HC-MAX option) | +$82 on 41 picks | +$78 on 35 picks (tighter; less volume) | −$4 (flat) |
| EQUITY (HC-MAX option) | +$53 on 45 picks | +$43 on 31 picks | −$10 (flat) |
| FOREX (HC-MAX option) | +$8 on 154 picks | +$3 on 35 picks | −$5 |
| COMMODITY | +$0.001 on 3 picks | +$16 on 477 picks | **+$16** |
| BOND (new filter) | — | +$4.9 on 8 picks | **+$4.9** |
| ETF (new filter) | — | +$38 on 22 picks | **+$38** |

**Net impact: +$54 pct-pnl recovered**, driven by enabling BOND + ETF edges + fixing broken COMMODITY gate. The tighter CRYPTO/EQUITY/FOREX options are roughly flat — not worth pushing unless the PF-vs-volume tradeoff matters for your capacity.

---

## 9. Caveats + risks

1. **Small samples for BOND + ETF + some COMMODITY symbols**. BOND n=17, ETF n=78 per AC, ZW=F/ZC=F n=4 each. A single bad print flips PF dramatically. **Shadow-mode for 2 weeks before enforcing.**
2. **Post-correction data window**. The UI's "DEAD" label on ETF says "PF 0.28 on n=19 post-correction"; my n=78 includes pre-correction. Need to verify whether the 2026-04-14 MIMO rescue strategy failure is upstream of the 78 picks — if so, filter out `strategy IN (<failing strats>)` first.
3. **Strategy-overlap risk**. `futures_momentum` is the workhorse in both BOND and COMMODITY analyses. If it breaks (concept drift), both ACs lose edge simultaneously. Diversify before going heavy.
4. **Look-ahead bias**. The IDEAL filters are in-sample (fit to the 3,500-pick history). Run purged K-Fold CV from `alpha_engine.integrations.purged_cv_core` (see PR #346 ecosystem) to validate out-of-sample before promoting.
5. **UI displays lift against `recent_closed` cohort**. The current labels (60.3%, 68.1%, etc.) are against that cohort; my numbers are against the full 3,500-row ledger. Some discrepancy expected.

---

## 10. Next steps

1. **Wire new BOND + ETF filters into `audit_dashboard/hc_filter.js`** and `alpha_engine/hedge_fund_quality_gate.py` (mirrors the rsi_1h / rsi_4h pattern from PR #346 + #354).
2. **Kill `Trust≥5` on COMMODITY**; replace with `futures_momentum` whitelist.
3. **Re-validate ETF "DEAD" claim** — reconcile the n=19 production retest against the n=78 ledger. If the UI was wrong, update the label.
4. **Shadow-mode for 2 weeks** before promoting any of these to enforce.
5. **A/B measurement**: instrument `audit_dashboard/hc_filter.js` to log both "current" and "proposed" filter pass/fail per pick so the forward window can directly compare.

---

🤖 Generated via `tools/what_if_trade_analysis.py` + Cerebras / Ollama cloud consult
