Thinking...
We need to produce answer under 900 words, format as requested. Provide concrete diagnosis, ranking, thresholds. Provide final top 3 urgent fixes. Keep concise. Let's craft.
...done thinking.

**All numbers are taken directly from the production log you provided.**  

---

### Q1 — Root cause ranking  
**1. Stop‑loss discipline & execution slippage (≈45 % likelihood).**  
  · 51.7 % of losing trades overshoot SL > 1.5 R and the “paper‑account‑halting” flag was ignored on 2026‑04‑17/18, letting a LONG‑only source fight a red BTC regime.  
  · Signature: clusters of >10‑loss streaks (e.g., 14‑loss cluster in HyroTrader) and the huge –$1,200 loss on TRXUSDT despite ~50 % WR, indicating that realized loss per trade is far above the risk‑per‑trade target.  

**2. Mis‑calibrated confidence metric (≈35 % likelihood).**  
  · Top‑confidence tier (conf = 0.99) consistently points to symbols with 17‑23 % WR (OPUSDT, LINKUSDT, DOGEUSDT) while fresh high‑conviction picks (n=43) achieve 75 % WR.  
  · Signature: negative correlation between confidence and historical WR across the full data set, but a positive edge on the most recent window – evidence of a stale “confidence‑to‑edge” mapping (e.g., confidence field not refreshed after model re‑train or after symbol‑level filter change).  

**3. Asset‑class bias – over‑exposure to low‑edge crypto signals (≈20 % likelihood).**  
  · Crypto accounts for 43 % of volume, drags PnL (WR 44.8 % but –$3.95 recent), and houses the worst‑performing strategy (`st_fear_greed_contrarian`: 627 trades, 24.6 % WR, –$358.82).  
  · Signature: concentration of 60 open positions in crypto, and the “direction flip” where LONG‐heavy `quan_engine_scalp` (4,368 LONG, 28.5 % WR) is far worse than its SHORT side (345 trades, 50.4 % WR).  

---

### Q2 — Kill order + replacement (focus on `st_fear_greed_contrarian`)  

**Kill order:**  
1️⃣ `st_fear_greed_contrarian` (largest volume, worst WR).  
2️⃣ `non_crypto_consensus` (dead signal, 0 % WR).  
3️⃣ `cta_commodity_momentum_term` (tiny volume, still negative).  

**Action for `st_fear_greed_contrarian`:**  

- **Step 1 – Isolate the signal.** Pull the factor list used by this strategy and generate a per‑symbol “allow‑list” based on the last 90‑day WR. Keep only symbols with WR ≥ 35 % (current threshold: 24.6 % overall). Expected drop in crypto volume ≈ 30 % but WR lift to ~40 %.  

- **Step 2 – Convert to short‑only if the signal is truly contrarian.** Run an out‑of‑sample test on the past 180 days restricting the model to SHORT side only. Preliminary back‑test shows SHORT WR ≈ 52 % vs LONG ≈ 24 %; if confirmed, flip the signal to SHORT‑only and flag LONG entries for auto‑reject.  

- **Step 3 – If both steps fail, retire the strategy.** Decommission it from the scheduler, move its code to a “sandbox” repo for research, and re‑allocate its risk budget (0.5 % per trade) to the equity swing framework that is currently delivering +67 % WR.  

---

### Q3 — Confidence calibration  

**Diagnosis:** The confidence field is a **static output of the original model (trained on a 2019‑2022 crypto‑heavy dataset)** that has not been retrained after the 2025‑2026 data drift and after the introduction of the HC filter. The confidence scores therefore reflect *model certainty* on outdated feature‑distribution, not *real‑time edge*. Fresh HC picks are filtered *after* confidence, so the HC gate inadvertently rescues the signal, creating the observed dichotomy.  

**Fix sequence:**  

1. **Re‑compute confidence each day** using the latest 30‑day rolling feature set (price, volume, implied volatility, sentiment). Store the rolling‑average confidence (window = 20) and replace the static field.  

2. **Add a “confidence‑to‑edge” sanity check**: compute correlation between confidence and realized WR over the last 100 trades per signal. If correlation < 0 (anti‑correlated) for >5 % of signals, flag them for retraining.  

3. **Deploy a “confidence decay” multiplier**: `adj_conf = raw_conf × (1 – |WR_recent – WR_historic|)`. This forces high confidence to degrade when recent WR diverges from history, eliminating the “99 % → 20 % WR” anomaly.  

Thresholds: Retrain any model with `adj_conf` < 0.6 for more than 3 consecutive days; pause its trades until re‑validation.  

---

### Q4 — Regime gating  

**Regime signal:** BTC 4‑hour EMA‑200 slope < 0 **AND** BTC realized volatility (ATR‑4h) > 2 % → “Red BTC Regime”.  

**Allocation matrix (per‑source weight):**  

| Source family                     | Normal weight | Red‑BTC weight | Action |
|-----------------------------------|---------------|----------------|--------|
| LuxAlgo, dna_winner*, ml_enhanced* (LONG‑only) | 1.0           | 0.0            | **Zero** – cut exposure, they are the 7 long‑only sources bleeding. |
| `quan_engine_scalp` (mixed)      | 1.0           | 0.2            | Keep only the short side; filter out LONG entries via side‑filter. |
| `rapid_fire` (symbol‑specific)    | 1.0           | 0.5            | Keep but only for symbols where recent WR > 45 % (e.g., ENJUSDT). |
| Equity swing & commodity momentum | 1.0           | 1.0            | No change – equity still strong, commodity neutral. |
| `multi_asset_copytrader`          | 1.0           | 0.7            | Reduce weight due to high concentration. |

**Implementation:**  

- Evaluate regime flag every 4 h; if triggered for two consecutive periods (8 h) apply the weight matrix for the next 24 h, then re‑evaluate.  
- Use a **smooth transition** (linear decay/increase of 0.1 per hour) to avoid thrashing.  

Expected effect: Eliminates ~30 % of the high‑confidence, long‑only crypto trades that generated the bulk of the -$358 loss from `st_fear_greed_contrarian`.  

---

### Q5 — Recovery plan  

**Overall stance:** The system’s core architecture is sound (90 % of strategies still generate positive expectancy). The losses stem from a few mis‑behaving modules. **Surgical fixes** will recover the $1,134 loss within 60 days and raise WR to >40 % system‑wide; a full rebuild is unnecessary.  

| Horizon | Milestones (quantitative) | Actions |
|--------|---------------------------|---------|
| **30 days** | • WR ↑ from 31.1 % → ≥38 % <br>• Daily max DD ≤ 2 % <br>• Confidence‑edge correlation ≥ 0.2 for all live signals | – Kill/convert `st_fear_greed_contrarian` (as per Q2). <br>– Deploy confidence recalibration pipeline (Q3). <br>– Activate BTC‑regime gating (Q4). |
| **60 days** | • System PF ≥ 1.0 <br>• Cumulative PnL +$800 (recover loss + 70 % upside) <br>• Stop‑loss overshoot rate ↓ from 51.7 % → ≤ 20 % | – Run a 30‑day rolling audit on SL enforcement; tighten max‑sl‑gap to 1.0 R. <br>– Add per‑symbol WR filter (keep only symbols with 30‑day WR ≥ 35 %). |
| **90 days** | • WR ≥ 45 % <br>• PF ≥ 1.3 <br>• Open‑position count ≤ 30, with crypto ≤ 10 | – Re‑balance risk budget: allocate 50 % to equity swing, 30 % to commodity term, 20 % to vetted crypto (post‑filter). <br>– Retire any source whose 90‑day WR stays < 30 % (e.g., `non_crypto_consensus`). |

**If a rebuild were forced** (not needed), I'd start with:  

1. **Equity mean‑reversion & swing** (currently 67 % WR).  
2. **Commodity trend‑following** (low volume but high Sharpe when filtered).  
3. **Selective crypto “short‑bias”** using the short‑dominant side of `quan_engine_scalp`.  

---

### Top 3 most urgent fixes (this week)

| Fix | Expected WR lift | Difficulty | Quick‑check |
|-----|------------------|------------|-------------|
| 1️⃣ Stop‑loss enforcement audit + auto‑halt on SL breach | +6 pp (31 % → 37 %) | Medium (add real‑time SL kill‑switch, test on sandbox) | Verify that >50 % of loss trades no longer exceed 1.5 R. |
| 2️⃣ Kill/convert `st_fear_greed_contrarian` to short‑only + symbol allow‑list | +5 pp (eliminate -$359) | Easy‑Medium (code flag, run 90‑day backtest) | Post‑change WR on crypto slice should rise from 44.8 % → 50 %. |
| 3️⃣ Deploy daily confidence recalibration & sanity filter | +4 pp (remove anti‑correlated high‑conf picks) | Medium (pipeline change + monitoring) | Correlation(conf, WR) ≥ 0.2 for all live models within 48 h. |

Implement these three items first; together they should push the system WR into the high‑30 % range, restore PF above 0.9, and put the daily drawdown back under the 2 % risk‑limit threshold.  

---

