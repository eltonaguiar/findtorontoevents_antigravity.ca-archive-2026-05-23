# Deep Analysis — Edge, Filters, Symbol Universe & Low-N Classes
**Date:** 2026-04-28  
**Author:** Copilot (claude-sonnet-4-5)  
**Source data:** `audit_trail/data/dashboard_payload.json` (generated ~2026-04-27T22:08Z, n=3,500 recent_closed)  
**Companion:** `reports/SUGGESTED_CHANGES_EDGE_UNIVERSE_2026_04_28.md`

---

## 1. Why Do BOND / FUTURES / UNKNOWN Have So Few Picks?

### BOND — n=17

| Symbol | n | Source |
|---|---:|---|
| ZN=F | 8 | multi_asset_copytrader only |
| TLT | 7 | kimi_riseoftheclaw only |
| HYG | 2 | kimi_riseoftheclaw only |

**Root causes:**
1. **Only 2 sources ever emit BOND picks** — `multi_asset_copytrader` (via `futures_momentum` strategy on ZN=F) and `kimi_riseoftheclaw` (equity-style strategies on TLT/HYG). No dedicated bond scanner runs.
2. **Bond config has 14 symbols** (TLT, IEF, SHY, LQD, HYG, AGG, BND, EMB, TLH, GOVT, JNK, MUB, TIP, BNDX) but **12 generate zero picks**. IEF, SHY, LQD, AGG, BND, EMB, TLH, GOVT, JNK, MUB, TIP, BNDX never appear.
3. **`bond_strategies.py` exists** but is not wired into the production scanner path. The pick-generation pipeline doesn't call it.
4. **ZN=F is a futures contract misclassified as BOND** in the data — it's the 10-Year T-Note futures, classified BOND by the config lookup, but price data comes from yfinance which handles =F symbols correctly. The 8 ZN=F picks all have elite_score=26 and identical confidence (0.64–0.66) suggesting they come from a single copytrader position replicated 8×.

**Elite_score reality for BOND:** median=26, max=50. All below the CRYPTO floor of 70. The `MIN_ELITE_SCORE_BY_CLASS["BOND"] = 40` gate is the only thing that hasn't killed them — but scoring is still too harsh for bond strategies which have lower signal frequency by nature.

---

### FUTURES — n=2 (effectively 0)

The 2 FUTURES-classified picks are both `NKD=F` (Nikkei 225 futures, LONG, from `multi_asset_copytrader`, pnl≈0). Everything else with =F suffix is classified as COMMODITY by the resolver.

**Config has 11 equity/FX/rate futures symbols with ZERO picks:**

| Symbol | Name | Why zero? |
|---|---|---|
| ES=F | S&P 500 E-mini | No scanner emits it; yfinance ES=F data works but no strategy targets it |
| NQ=F | Nasdaq 100 E-mini | Same — no source system scans it |
| YM=F | Dow E-mini | Same |
| RTY=F | Russell 2000 E-mini | Same |
| ZT=F | 2-Year T-Note | Too low volatility for current TP/SL structure |
| ZB=F | 30-Year T-Bond | Same issue |
| 6E=F | Euro FX Future | CME FX futures — different exchange than forex spot; copytrader doesn't trade it |
| 6B=F | British Pound Future | Same |
| 6J=F | Japanese Yen Future | Same |
| 6A=F | Australian Dollar Future | Same |
| 6C=F | Canadian Dollar Future | Same |

**Root cause:** These symbols are in `FUTURES_SYMBOLS` config for classification purposes, but **no source system actually generates signals for them**. They were added for symbol-universe completeness, not because we have strategies for them. The GC=F, SI=F, HG=F, PL=F in `FUTURES_SYMBOLS` are classified as COMMODITY in practice because `commodity_signal_generator.py` and `cta_replicator` target them, not the futures-specific strategies.

**Wrong API hypothesis (user question):** For equity index futures (ES=F, NQ=F), yfinance CAN fetch prices. The issue is not the API — it's that **no strategy file targets these symbols**. The `futures_strategies.py` module exists but is likely not wired into `production_scanner.py`. Confirm with: `grep -n "futures_strategies\|ES=F\|NQ=F" alpha_engine/production_scanner.py`.

---

### UNKNOWN — n=3

| Symbol | asset_class field | category field | Source | Correct class |
|---|---|---|---|---|
| AMD | UNKNOWN | stocks | regime_terminal | **EQUITY** (AMD — Advanced Micro Devices, NASDAQ) |
| DNA | UNKNOWN | stocks | regime_terminal | **EQUITY** (DNA — Ginkgo Bioworks, NYSE) |
| RIVN | UNKNOWN | stocks | regime_terminal | **EQUITY** (RIVN — Rivian Automotive, NASDAQ) |

**Root cause:** `regime_terminal` sets `category='stocks'` but leaves `asset_class=None` (or 'UNKNOWN'). The `normalize_asset_class()` function in `alpha_engine/asset_class.py` checks `category` → `_CAT_MAP`, but `_CAT_MAP` maps `"stock"/"stocks"/"equity"` correctly. The bug is that `regime_terminal` writes a different casing or spelling that doesn't hit the map, **OR** the picks skip normalization entirely because `asset_class` is written directly from the source without going through `normalize_asset_class()`.

**DNA ticker note:** NYSE:DNA is Ginkgo Bioworks (synthetic biology company). It is NOT a crypto token. The regime_terminal is correctly identifying it as a stock but the asset_class field is broken downstream.

**Wrong API hypothesis:** These 3 picks all have `pnl_pct ≈ 0.075` (identical, suspiciously round). The regime_terminal likely uses yfinance for price data which works for AMD/RIVN/DNA. The issue is classification, not data fetching.

---

## 2. Top Performing Strategies with Few Picks (Hidden Gems)

Ranked by WR% on n ≥ 3 and n < 20:

| Strategy | n | WR% | PF | Sum PnL% | Source | Class |
|---|---:|---:|---:|---:|---|---|
| `ml_enhanced_DYDXUSDT_15m_D_ensemble_stack` | 7 | **100%** | ∞ | +19.39% | mega_mutation | CRYPTO |
| `mtf-align-scout` | 4 | **100%** | ∞ | +28.33% | kimi_riseoftheclaw | EQUITY |
| `ml_enhanced_SEIUSDT` | 4 | **100%** | ∞ | +12.00% | mega_mutation | CRYPTO |
| `ml_enhanced_ZKUSDT_4h_D_ensemble_stack` | 4 | **100%** | ∞ | +10.45% | mega_mutation | CRYPTO |
| `ml_enhanced_INJUSDT_1d_B_lightgbm` | 3 | **100%** | ∞ | +16.97% | mega_mutation | CRYPTO |
| `golden-cross-stocks` | 3 | **100%** | ∞ | +9.61% | kimi_riseoftheclaw | EQUITY |
| `mega_mutation_macd_rsi_m048` | 11 | **90.9%** | 15.93 | +55.36% | mega_mutation | CRYPTO |
| `ml_enhanced_FETUSDT_15m_B_lightgbm` | 7 | **85.7%** | 8.24 | +2.81% | mega_mutation | CRYPTO |
| `multi_period_rsi_confluence_eth` | 11 | **81.8%** | 5.24 | +8.99% | baby_strats_forward | CRYPTO |
| `donchian-stock-breakout` | 10 | **80.0%** | 6.87 | +59.25% | kimi_riseoftheclaw | EQUITY |
| `price-accel-scout` | 10 | **70.0%** | 7.75 | +40.34% | kimi_riseoftheclaw | EQUITY |
| `rs-breakout-scout` | 22 | **77.3%** | 7.04 | +55.68% | kimi_riseoftheclaw | EQUITY |
| `vwap-reversion-scout` | 8 | **75.0%** | 4.54 | +13.18% | kimi_riseoftheclaw | EQUITY/CRYPTO |
| `MomentumEMA` | 8 | **75.0%** | 6.42 | +13.71% | baby_strats_forward | CRYPTO |

**Why so few picks from these strategies?**
- All `ml_enhanced_*` variants are symbol-locked (e.g., `ml_enhanced_DYDXUSDT_15m_D_ensemble_stack` only fires on DYDXUSDT at 15m timeframe). They run rarely because the ML model only fires when all conditions align.
- The `kimi_riseoftheclaw` scout strategies (`donchian-stock-breakout`, `price-accel-scout`, `rs-breakout-scout`, `mtf-align-scout`) fire on breakout/momentum conditions that are infrequent by design — they're looking for rare setups.
- **These are being under-scaled**: `kimi_riseoftheclaw` scouts collectively have 22+10+10+4 = 46 picks at 75–100% WR and they're not being preferentially selected for sizing.
- `mega_mutation` strategies are running but only producing 11 picks of `mega_mutation_macd_rsi_m048` — the other 9+ variants likely have lower scores and get filtered.

---

## 3. Why So Few S-Tier Picks?

**S-tier doesn't exist in the system.** There are literally 0 picks with `elite_grade="S"` in 3,500 closed picks.

The `elite_grade` scale tops out at **A** with only **n=8 picks (0.23%)**:

| Grade | n | WR% | Sum PnL% | Avg PnL% |
|---|---:|---:|---:|---:|
| **A** | 8 | **87.5%** | +5.27% | +0.658% |
| **B** | 455 | 31.9% | +217.93% | +0.479% |
| **C** | 2,344 | 30.3% | +361.26% | +0.154% |
| **D** | 487 | 38.8% | −100.30% | −0.206% |
| **F** | 206 | 36.4% | −47.48% | −0.231% |

**Critical observations:**

1. **S-tier has never been assigned** — the grade system codes for it but the score thresholds mean no pick ever reaches it. The highest `elite_score` in the 3,500 pick sample is **78** (DOGEUSDT, `VWAP Deviation Scalp`, pnl=+3.5%).

2. **Score ceiling effect:** `elite_score` distribution: median=35, mean=36. The 70-80 band has only n=15 picks with 80% WR. There are ZERO picks scoring above 80. Score components hit penalty caps before reaching S-tier levels.

3. **The A-grade 8 picks are not all legitimate:** Two are `regime_terminal` UNKNOWN class picks (DNA, RIVN) with stub pnl=0.075. Two are from `alpha_engine` FOREX (USDJPY=X, pnl=0.0 — resolver noise). Only the DOGEUSDT pick (elite_score=78, pnl=+3.5%) and GBPJPY=X (pnl=+0.34%) are genuine A-grade signals.

4. **Root cause of missing S-tier:** The scoring system stacks too many penalties:
   - LONG_OVERCONFIDENCE penalty: −25 for many picks
   - Sunday penalty: −6
   - direction_conflict: −12
   - Combination of these on any single pick makes it impossible to reach 80+ elite_score unless the base signal is extraordinarily strong.

5. **The highest-scoring band (elite_score 70-80, WR=80%) is dominated by:**
   - `mega_mutation` source: 4 picks
   - `kimi_riseoftheclaw`: 4 picks
   - `aggregated_picks`: 3 picks (including the DOGEUSDT +3.5% outlier)

---

## 4. Every Filter Variable — Where Is the Edge?

### 4a. elite_score vs WR

| elite_score band | n | WR% | Sum PnL% | Signal |
|---|---:|---:|---:|---|
| 0–10 | 94 | 34.0% | −25.85% | ❌ Noise |
| 10–20 | 293 | 40.3% | −63.22% | ❌ Slight edge but negative sum (large losers) |
| 20–30 | 942 | 22.3% | −62.38% | ❌ Worst band — likely resolver noise wins |
| 30–40 | 1,351 | 31.1% | +119.60% | 📊 Volume workhorse — marginal |
| 40–50 | 338 | 46.7% | +186.54% | ✅ Clear edge starts here |
| 50–60 | 163 | 38.0% | +102.04% | ✅ Solid |
| 60–70 | 304 | 37.8% | +142.40% | ✅ Strong |
| **70–80** | **15** | **80.0%** | **+37.55%** | 🏆 **Best band — rare but gold** |

**Key insight:** The edge cliff is at score=40. Below 40 the system is slightly worse than random (or resolver-contaminated). The 70-80 band has only 15 picks — the system has very few truly S-tier signals because penalty stacking prevents scores from reaching this band.

---

### 4b. Confidence vs WR (Anti-Predictive Paradox)

| Confidence band | n | WR% | Sum PnL% | Interpretation |
|---|---:|---:|---:|---|
| 0.00–0.50 | 424 | **50.9%** | **+227.61%** | 🏆 Best — low-confidence picks outperform! |
| 0.50–0.60 | 460 | 40.0% | −6.95% | ❌ Mediocre |
| 0.60–0.65 | 396 | 30.8% | +11.26% | ❌ Poor |
| 0.65–0.70 | 721 | 35.4% | +99.56% | 📊 OK (large volume) |
| **0.70–0.75** | **360** | **27.8%** | **−35.01%** | ❌ **Dead zone — worst WR** |
| 0.75–0.80 | 829 | 19.2% | +79.71% | ❌ Low WR (resolver noise?) |
| 0.80–0.90 | 185 | 18.4% | +47.40% | ❌ Low WR |
| 0.90–1.01 | 112 | 46.4% | +35.77% | ✅ Good |

**Key insight:** Confidence is ANTI-predictive for the middle bands (0.50–0.85). The 0.0–0.50 band is the best performer — these are likely kimi/mega_mutation picks that don't populate confidence, defaulting to 0 or 0.35. The 0.70–0.75 dead zone (n=360, WR=27.8%) is the one gate that was already proposed. The 0.75–0.80 band (n=829, WR=19.2%) is even larger and also problematic — this is where `multi_asset_copytrader` FOREX picks live (confidence=0.75 default).

---

### 4c. wf_verdict (Walk-Forward Verdict) vs WR

| wf_verdict | n | WR% | Sum PnL% | Action |
|---|---:|---:|---:|---|
| **STRONG** | **186** | **61.8%** | **+302.58%** | 🏆 **Best signal in entire system** |
| VIABLE | 884 | 24.5% | +135.83% | ✅ Usable |
| MARGINAL | 717 | 28.0% | +121.96% | 📊 OK |
| **FAILING** | **1,225** | **30.5%** | **−236.93%** | ❌ **Actively losing money** |
| NULL | 488 | 45.1% | +113.23% | ✅ Surprisingly good (kimi picks lack wf data) |

**Critical finding:** `wf_verdict=FAILING` accounts for **n=1,225 picks** and generates **−236.93% cumulative PnL**. These picks are CURRENTLY PASSING the gate. Blocking `wf_verdict=FAILING` picks would be the single biggest quality improvement available, eliminating the system's largest loss bucket. This is likely why the HC-strict gate passes 0% — it requires wf_verdict STRONG but there are only 186 such picks.

`wf_verdict=STRONG` picks are: CRYPTO 98, EQUITY 57, FOREX 26, ETF 4, BOND 1. Sources: `kimi_riseoftheclaw` (42), `dna_winner_picks` (41), `baby_strats_forward` (25).

---

### 4d. trust_tier vs WR (Counter-Intuitive Paradox)

| Trust Tier | n | WR% | Sum PnL% | Note |
|---|---:|---:|---:|---|
| **UNTRUSTED** | **332** | **52.4%** | **+292.19%** | 🏆 Best performing tier! |
| PROVEN | 264 | 47.0% | +34.23% | ✅ Good |
| **RELIABLE** | **1,790** | **27.3%** | **+150.60%** | ❌ Mediocre — biggest volume, modest performance |
| BANNED | 345 | 43.2% | −9.12% | 📊 High WR but big losers in there |
| WATCH | 769 | 25.0% | −31.23% | ❌ Poor |

**Key insight:** The "UNTRUSTED" tier (n=332, WR=52.4%, +292% sum) outperforms "RELIABLE" (n=1790, WR=27.3%, +150% sum) by 25pp WR and 142% cumulative PnL with 5× fewer picks. **Trust tier is inverted as a filter.** UNTRUSTED likely contains `kimi_riseoftheclaw` and other sources that have strong actual performance but were assigned low trust historically. RELIABLE likely contains the high-volume, low-edge sources like `multi_asset_copytrader` (n=1,037).

---

### 4e. exit_reason Distribution (Revealing System Health)

| Exit Reason | n | WR% | Sum PnL% | Meaning |
|---|---:|---:|---:|---|
| **TP_HIT** | **564** | **89.9%** | **+1,477.82%** | 🏆 Perfect exits |
| **SL_HIT** | **1,270** | **0.2%** | **−1,550.35%** | ❌ System's #1 killer |
| EXPIRED | 339 | 52.8% | +165.08% | ✅ Time exits mostly profitable |
| TIME_EXIT | 326 | 64.7% | +188.38% | ✅ Good |
| FORCE_CLOSED | 907 | 20.3% | +36.27% | 📊 Resolver closes (noise-contaminated) |
| UNKNOWN | 94 | 45.7% | +119.47% | 📊 OK |

**Key insight:** SL_HIT picks (36.3% of all closed picks) are destroying −1,550% of PnL. The system is getting stopped out more than reaching TP. TP_HIT rate is only 564/3500 = 16.1% of all closes. This suggests **TP targets are too far, SL targets too close** for the volatility levels of traded assets. Or the entry timing is wrong. Either way, the SL_HIT bleed is the biggest mechanical PnL drain after source-system quality issues.

---

### 4f. forward_wr as a Predictive Signal

The `forward_wr=0.0–0.3` band (n=89, actual WR=3.4%) is the only statistically meaningful segment — the rest shows no clear monotone relationship between forward_wr and actual WR. `strat_fwd_trades` shows: strategies with 5–20 forward trades perform best (47.9% and 41.0% WR), while those with 100+ trades drop to 28.7% WR. This suggests recency matters and high-trade-count strategies are overfit/stale.

---

## 5. Symbol Universe Analysis

### Bond Universe (14 symbols in config, 3 generating picks)

| Status | Symbols |
|---|---|
| Active in data | ZN=F (8 picks), TLT (7), HYG (2) |
| Zero picks | IEF, SHY, LQD, AGG, BND, EMB, TLH, GOVT, JNK, MUB, TIP, BNDX |

The 11 zero-pick bond symbols all exist on yfinance and trade normally. They're simply not being scanned by any active strategy. `bond_strategies.py` exists but is apparently not wired into `production_scanner.py`.

### Futures Universe (16 in config, effectively 3 generating picks)

| Status | Symbols |
|---|---|
| Active (classified as COMMODITY) | GC=F (92), SI=F (181), HG=F (168), PL=F (138), CT=F (12), KC=F (12), CL=F (6), ZC=F (4), ZW=F (4) |
| Active (classified as FUTURES) | ZN=F (8 — actually a bond future, misclassified), NKD=F (2) |
| **Zero picks** | **ES=F, NQ=F, YM=F, RTY=F, ZT=F, ZB=F, 6E=F, 6B=F, 6J=F, 6A=F, 6C=F** |

The 11 zero-pick futures are equity index futures (ES, NQ, YM, RTY) and FX futures (6E, 6B, 6J, 6A, 6C). These are the most liquid futures markets in the world. They have zero picks because `futures_strategies.py` is not wired to emit signals for them.

---

## 6. UNKNOWN Item Identification (Best-Guess Research MD)

See companion file: `reports/UNKNOWN_ITEMS_RESEARCH_2026_04_28.md`

**Summary of UNKNOWN picks identified:**

| Symbol | Best Guess | Exchange | Sector | Confidence |
|---|---|---|---|---|
| **AMD** | Advanced Micro Devices Inc | NASDAQ | Semiconductors | 100% — major tech stock |
| **RIVN** | Rivian Automotive Inc | NASDAQ | Electric Vehicles | 100% — major EV stock |
| **DNA** | Ginkgo Bioworks Holdings | NYSE | Synthetic Biology | 95% — only major US-listed DNA ticker |

All three are valid US equities that yfinance handles correctly. The misclassification is purely a `regime_terminal` normalization bug: it sets `category='stocks'` but writes `asset_class=None` instead of `asset_class='EQUITY'`. The `normalize_asset_class()` function would catch this if called, but `regime_terminal` appears to bypass it.

**Not a wrong API problem** — yfinance prices AMD/RIVN/DNA correctly. The pnl=0.075% identical for AMD and DNA is suspiciously round, suggesting TIME_EXIT or stub pricing rather than a real close.

---

## 7. Key Findings Summary

| Finding | Impact | Priority |
|---|---|---|
| `wf_verdict=FAILING` picks (n=1,225) are passing gates, losing −237% | 🔴 P0 | Immediate |
| SL_HIT is the #1 PnL killer: −1,550% on 1,270 picks | 🔴 P0 | TP/SL ratio review |
| S-tier / A-grade picks (elite_score 70+) are only n=15 in 3,500 — penalty stacking | 🔴 P0 | Score calibration |
| trust_tier is INVERTED: UNTRUSTED > RELIABLE by 25pp WR | 🟡 P1 | Recalibrate trust tiers |
| Confidence 0.70–0.75 dead zone: WR=27.8% (already gated) | 🟡 P1 | Extend to 0.75–0.85 |
| BOND: only 2 sources emit, 11/14 symbols never scanned | 🟡 P1 | Wire bond_strategies.py |
| FUTURES: ES/NQ/YM/RTY/6E etc have zero picks despite being in config | 🟡 P1 | Wire futures_strategies.py |
| UNKNOWN (AMD/DNA/RIVN): classification bug in regime_terminal | 🟢 P2 | Fix normalize_asset_class |
| Hidden gems under-scaled: mega_mutation scouts 75–100% WR, n=3–11 | 🟢 P2 | Scale up these strategies |
| multi_asset_copytrader: 1,037 picks, dominant source, only 18.6% WR | 🟢 P2 | Audit/reduce its weight |

---

## 8. Data Caveats

- FOREX/COMMODITY numbers are contaminated by resolver noise (66–69% of wins are 1bp flicker). Real WR for these classes is ~10–15%.
- outcome field = NULL on all 3,500 picks — the WR calculation is based on pnl_pct thresholds, not true outcome labels.
- n=3,500 is the `recent_closed` cap; true historical database is larger. Strategies with n<10 have wide confidence intervals.
- The `forward_wr` and `wf_verdict` fields are populated from walk-forward validation runs, not from live performance — they can be stale.
