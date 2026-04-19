# Quantitative Trading Signal Engine — Multi-Asset Methodology Framework (v2)

**Date:** 2026-04-19  
**Scope:** Stocks, cryptocurrencies, forex, bonds, ETFs, commodities  
**Purpose:** Implementation-ready methodology for systematic entry signals with dynamic TP/SL, aligned with rigorous backtesting and risk practice.  
**Related:** [QUANT_SIGNAL_ENGINE_FRAMEWORK_V1.md](QUANT_SIGNAL_ENGINE_FRAMEWORK_V1.md) (repo-specific JSON + defaults), [TESTING_PROTOCOL.MD](../TESTING_PROTOCOL.MD), [baby_strategies/](../baby_strategies/) harnesses.

---

## 1. Signal Generation Architecture

### 1.1 End-to-end pipeline

```
Market data (OHLCV + class-specific fields)
    → Clean / align timestamps (UTC) / corporate actions (equities, ETFs)
    → Indicator layer (momentum, MR, vol, volume)
    → Regime layer (trend/chop/vol/liquidity/event)
    → Signal scoring & aggregation (weighted components → composite score)
    → Entry validation (thresholds, gates, deduplication)
    → Dynamic TP/SL (ATR / vol / hybrid + microstructure floors)
    → Position sizing (risk budget ÷ stop distance; vol scaling; caps)
    → Portfolio checks (correlation, concentration, max DD, notional)
    → Order intent → execution adapter (next-bar-open assumption for backtest parity)
```

### 1.2 Asset class groupings (microstructure similarity)

| Group | Members | Shared modeling choices |
|-------|---------|-------------------------|
| **A — Continuous equity beta** | Stocks, broad equity ETFs | Session gaps, earnings, tick/lot size, borrow for shorts |
| **B — 24/7 high-beta** | Crypto spot/perps | No close, funding (perps), exchange spread tiers |
| **C — OTC FX** | Forex majors/crosses | Pip definition, session liquidity, carry (swap) |
| **D — Rate-sensitive funds** | Bond ETFs (gov/credit/HY) | Duration, yield shocks, lower bar range vs equities |
| **E — Roll-priced physical** | Commodity futures/ETFs | Roll yield, seasonality, gap on weekly opens |

Same *indicator family* (e.g. RSI) uses **different** thresholds, horizons, and confirmation rules in groups A–E.

---

## 2. Signal Methodology by Type

Below: statistical foundation, entry rules, and **asset-specific adaptations**. Use at least two families in production; four are specified for compositing.

### 2.1 Momentum (trend following)

**Foundation:** Positive autocorrelation of returns over intermediate horizons (Jegadeesh & Titman, 1993; Moskowitz, Ooi, Pedersen, 2012 on time-series momentum).

**Core definitions (daily bars, log return \(r_t = \ln(C_t/C_{t-1})\)):**

- **Realized volatility (20d):** \(\sigma_{20} = \sqrt{\frac{1}{19}\sum_{i=0}^{19}(r_{t-i}-\bar r)^2}\) (sample stdev); annualize if needed: \(\sigma_{\text{ann}} = \sigma_{20}\sqrt{252}\).
- **Momentum return (12–1 style):** \(M_{t} = \frac{C_{t-21}}{C_{t-252}} - 1\) (approx. 11 months ending 1 month ago, skip recent month).

**Entry (LONG) template:**

1. \(C_t > \text{SMA}_{200}(C)_t\) (structural uptrend).
2. \(\text{MACD\_hist}_t > 0\) and \(\text{MACD\_hist}_t > \text{MACD\_hist}_{t-3}\) (acceleration).
3. Optional: \(\text{ADX}_{14}(t) \ge 20\) (trend strength).

**MACD (standard):**  
\(\text{EMA}_s = 12\), \(\text{EMA}_l = 26\), \(\text{DIF} = \text{EMA}_s(C) - \text{EMA}_l(C)\), \(\text{DEA} = \text{EMA}_9(\text{DIF})\), \(\text{hist} = \text{DIF} - \text{DEA}\).

| Asset class | Parameter adaptation | Rationale |
|-------------|----------------------|-----------|
| Stocks | MACD on **daily**; ADX ≥ 22; avoid entry day −1..+3 earnings window for single names | Event vol dominates idiosyncratic trend |
| ETFs | Same as stocks; for sector ETFs use ADX ≥ 20 | Slightly smoother than single names |
| Crypto | MACD on **4h or 1d**; ADX ≥ 18; confirm volume \(V_t > 1.2 \times \text{SMA}_{20}(V)\) | 24/7 noise; volume confirms |
| Forex | Trend on **daily** or **4h**; ADX ≥ 22 on **H1** for intraweek; avoid 22:00–01:00 UTC if spread > 1.5× median | Session microstructure |
| Bonds (ETFs) | Momentum on **weekly** or **daily** with slower MACD (13/34/9); ADX ≥ 15 | Lower baseline vol; trends slower |
| Commodities | MACD daily + seasonal filter optional (e.g. energy vs harvest) | Contango/backwardation shifts risk |

### 2.2 Mean reversion

**Foundation:** Short-horizon reversal after overreaction (short-term reversal literature; Connors-style short RSI on equities).

**RSI (Wilder, 14):**  
Let \(U_t = \max(C_t-C_{t-1},0)\), \(D_t = \max(C_{t-1}-C_t,0)\), smoothed averages \(\text{RS} = \text{EMA}_{14}(U)/\text{EMA}_{14}(D)\), \(\text{RSI} = 100 - 100/(1+\text{RS})\).

**Entry (LONG) template:** \(\text{RSI}_{n}(t) < s_{\text{low}}\) and bounce: \(\text{RSI}(t) > \text{RSI}(t-1)\), with \(C_t > \text{SMA}_{200}(t)\) (uptrend MR dip).

| Asset class | \(n\) | \(s_{\text{low}}\) | Extra filter |
|-------------|------|-------------------|--------------|
| Stocks | 2–5 | 25–35 | Skip if VIX > 35 (MR fails in crash) |
| ETFs | 3–7 | 28–35 | Ok on index ETFs; cautious on leveraged |
| Crypto | 3–14 | 25–40 | Volume spike on reclaim bar |
| Forex | 2–7 | 22–32 | ADX < 25 (range regime) |
| Bonds | 5–14 | 30–40 | Yield shock filter (e.g. skip if \(\Delta y\) 10d > 2σ) |
| Commodities | 5–14 | 28–38 | Avoid front-week roll window for futures |

### 2.3 Volatility (regime + breakout)

**Foundation:** Volatility clustering (Engle); squeeze → expansion (Bollinger).

**Bollinger:** Mid \(M_t = \text{SMA}_{20}(C)\), \(\sigma_{20} = \text{stdev}_{20}(C)\), upper \(U_t = M_t + 2\sigma_{20}\), lower \(L_t = M_t - 2\sigma_{20}\).  
**Bandwidth:** \(BW_t = (U_t - L_t) / M_t\).

**Signals:**  
- **Squeeze:** \(BW_t\) below its 120-day 20th percentile → prepare breakout.  
- **Expansion entry:** Close breaks \(U_t\) (long) with \(C_t > \text{SMA}_{50}(t)\).

| Asset class | Squeeze lookback | Notes |
|-------------|------------------|--------|
| Stocks / ETFs | 120d on daily | Earnings week: widen bands or skip |
| Crypto | 60–120d | Altcoins: use log-price bands |
| Forex | 60–90d | Session-uniform bars |
| Bonds | 252d | Low BW baseline |
| Commodities | 60–120d | Add roll calendar blackout |

### 2.4 Volume (confirmation)

**Foundation:** Volume correlates with information (Karpoff, 1987).

**Rule:** Entry bar volume \(V_t > \kappa \times \text{SMA}_{20}(V)_t\) with \(\kappa \in [1.2, 1.8]\) by liquidity tier.

| Asset class | \(\kappa\) | Caveat |
|-------------|-----------|--------|
| Stocks (large-cap) | 1.2–1.5 | Dollar volume > \$50M/day |
| Crypto | 1.3–1.6 | Fake volume exchanges: use trusted venues |
| Forex | Often omit | Use tick volume proxy only as filter |
| Bonds/ETFs | 1.1–1.3 | Lower turnover normal |
| Commodities | 1.2–1.5 | Open interest for futures if available |

---

## 3. Dynamic TP/SL Calculation System

### 3.A Primary volatility metrics

**ATR (14) (Wilder):**  
\(\text{TR}_t = \max(H_t-L_t, |H_t-C_{t-1}|, |L_t-C_{t-1}|)\), \(\text{ATR}_{14} = \text{EMA}_{14}(\text{TR})\).  
*Rationale:* ~2 trading weeks on dailies; industry default for stop spacing (Wilder; López de Prado practice).

**Realized vol (20d):** \(\sigma_{20}\) of log returns; annualize \(\sigma_{\text{ann}} = \sigma_{20}\sqrt{252}\).

**Parkinson (optional, range-based):** Uses high/low; efficient when close-only noise is large.

**Garman–Klass (optional):** Uses OHLC; lower error for \(\sigma\) when intrabar range is informative.

**Recommendation:** **ATR for SL width**; **realized vol or Garman–Klass** for regime scaling multipliers.

### 3.B Asset-specific TP/SL formulas (LONG; mirror for SHORT)

Let \(E\) = entry, \(A = \text{ATR}_{14}\), \(k_{\text{sl}}, k_{\text{tp}} > 0\). Let **floor** stops with minimum distance as % of \(E\) to absorb spread/slippage.

**Generic asymmetric template:**

\[
\text{SL} = E - \max(k_{\text{sl}} A,\ \delta_{\text{sl}} E),\qquad
\text{TP} = E + k_{\text{tp}} \cdot (E - \text{SL})
\]

**Stocks (example):** \(E=\$150\), \(A=\$2.50\), \(k_{\text{sl}}=1.5\), \(\delta_{\text{sl}}=0.008\).  
\(\max(3.75,\ 1.20)=3.75 \Rightarrow \text{SL}=146.25\). If \(k_{\text{tp}}=2\), risk \(=3.75\), \(\text{TP}=150+2\times 3.75=157.50\).

**Forex (pip-aware):** Express \(A\) in **price units**; for EURUSD, 1 pip = 0.0001. If \(E=1.0850\), \(A=0.0070\) (70 pips), \(k_{\text{sl}}=1.5 \Rightarrow 105\) pips \(\Rightarrow \text{SL}=1.0745\). Add **spread**: require stop distance \(\ge 2\times\) typical spread.

**Crypto:** \(E=75{,}000\), \(A=450\) USDT, \(k_{\text{sl}}=1.2 \Rightarrow 540\); \(\delta_{\text{sl}}=0.006 \Rightarrow \max(540,450)=540 \Rightarrow \text{SL}=74{,}460\). Perp: subtract **expected funding** from carry over hold (planning only).

**Bond ETF (e.g. TLT):** \(E=\$95\), \(A=\$1.20\), \(k_{\text{sl}}=1.0 \Rightarrow \text{SL}=93.80\). Duration overlay (optional): if mod duration \(D=18\) yrs, 10 bp yield shock \(\Rightarrow \approx 1.8\%\) price move — compare to \(k_{\text{sl}} A / E\).

**ETF (broad index):** Same as stocks; for **leveraged** (e.g. 3×), multiply \(A\) and \(\delta_{\text{sl}}\) by ~1.3–1.5 vs single-stock defaults (decay risk).

**Commodity ETF / future:** Add **roll window** blackout; \(\delta_{\text{sl}}\) often 0.010–0.015 for energy/ag.

### 3.C Risk-adjusted multipliers (regime)

Let \(m_{\text{vol}} \in [0.5, 1.5]\) scale stop distance.

| Condition | \(m_{\text{vol}}\) | Effect on SL |
|-----------|---------------------|--------------|
| “Normal” vol | 1.0 | Base |
| Asset vol percentile > 75% (252d) | 1.25 | Wider SL |
| VIX > 30 (equity book) | 1.25 | Wider SL / reduce size |
| VIX > 40 | 1.5 or **no new trades** | Crisis protocol |
| ADX < 15 and MR strategy | 0.85 | Tighter SL (mean reversion) |

**Combined SL distance:**  
\(D_{\text{sl}} = m_{\text{vol}} \cdot \max(k_{\text{sl}} A,\ \delta_{\text{sl}} E)\).

---

## 4. Signal Weighting & Aggregation

### 4.1 Normalized sub-scores

Map each component to \([0,1]\):

- **Momentum:** \(s_{\text{mom}} = \sigma\left(\frac{\text{MACD\_hist}_t - \mu_h}{\sigma_h}\right)\) (logistic) or piecewise linear clip.
- **Mean reversion:** \(s_{\text{mr}} = \sigma\left(\frac{s_{\text{low}} - \text{RSI}}{\sigma_{\text{RSI}}}\right)\) when RSI < threshold.
- **Volatility breakout:** \(s_{\text{vol}} = \mathbf{1}_{\text{squeeze}} \cdot \mathbf{1}_{\text{break}}\).
- **Volume:** \(s_{V} = \min(1,\frac{V_t}{\kappa \text{SMA}_{20}(V)} - 1)\) clipped.

### 4.2 Composite score (example)

\[
S = w_1 s_{\text{mom}} + w_2 s_{\text{mr}} + w_3 s_{\text{vol}} + w_4 s_{V},\quad \sum w_i = 1
\]

**Default exploratory weights:** \(w = (0.30, 0.25, 0.25, 0.20)\). **Tune only via walk-forward** (below), not in-sample grid search without purging.

**Entry rule:** Long if \(S \ge \tau\) (e.g. \(\tau = 0.65\)) and regime gates pass.

### 4.3 Numeric walk-through

Suppose \(s_{\text{mom}}=0.8\), \(s_{\text{mr}}=0.2\), \(s_{\text{vol}}=0.7\), \(s_V=0.6\).  
\(S = 0.3(0.8)+0.25(0.2)+0.25(0.7)+0.2(0.6) = 0.24+0.05+0.175+0.12 = 0.585\) → **no entry** if \(\tau=0.65\).

---

## 5. Position Sizing & Portfolio Risk Management

### 5.1 Fixed fractional risk

Risk per trade \(R = f \cdot W\) (e.g. \(f=0.02\) for 2% of equity \(W\)).  
Long shares:  
\[
Q = \left\lfloor \frac{R}{E - \text{SL}} \right\rfloor
\]
(Adjust for contract size / lot size on FX/crypto.)

### 5.2 Volatility targeting (scale notional)

Target annual vol \(\sigma^\*\). Position scale \(w_t \propto \min(\sigma^\*/\hat\sigma_t, w_{\max})\) where \(\hat\sigma_t\) is ex-ante vol forecast.

### 5.3 Kelly (fractional)

Win rate \(p\), avg win \(b\) (R multiple), avg loss 1:  
\[
f^\* = \frac{p b - (1-p)}{b}
\]
Use **quarter-Kelly** \(f = 0.25 f^\*\) capped at 2% risk/trade.

### 5.4 Portfolio constraints (examples)

- Max gross exposure: \(\sum |w_i| \le G_{\max}\) (e.g. 3× equity for diversified book; lower for retail).
- Sector cap: \(\sum_{i \in \text{sector}} |w_i| \le 0.30\).
- Correlation block: if \(\rho_{ij} > 0.7\), notional \(\le 1.5\times\) single-name limit combined.
- **Drawdown stop:** pause new entries if current DD > 15%; reduce to flat if DD > 25% (policy choice).

---

## 6. Backtesting & Parameter Optimization Framework

### 6.1 Walk-forward (concrete)

- **Train:** 252–504 trading days (1–2 years).  
- **Test:** 63–126 days (1–2 quarters).  
- **Roll:** advance by test length (expanding or rolling train).  
- **Embargo:** **≥ 5–10 days** between train and test to reduce leakage on overlapping indicators (López de Prado purging principle).

**Multi-asset default (daily):** see **§10** (504d train / 126d test / 126d step / 10d embargo, per-class then pooled aggregation).

### 6.2 Metrics (define on first use)

- **Sharpe:** \(\frac{\mathbb{E}[r_p - r_f]}{\sigma_p}\sqrt{252}\) on **daily** portfolio returns (preferred) or trade-level with care.  
- **Sortino:** uses downside deviation instead of \(\sigma_p\).  
- **Max drawdown:** \(\max_t (\text{peak}_t - \text{nav}_t)/\text{peak}_t\).  
- **Calmar:** annualized return / |max drawdown|.  
- **Information ratio:** \(\mathbb{E}[r_p - r_b] / \text{TE}\) vs benchmark \(b\), \(\text{TE} = \text{stdev}(r_p-r_b)\sqrt{252}\).  
- **Profit factor:** gross gains / gross losses.  
- **Win rate:** winning trades / all trades.

### 6.3 Acceptance gates (illustrative)

| Metric | Minimum (illustrative OOS) |
|--------|----------------------------|
| OOS Sharpe | > 0.5 (daily) |
| Max DD | < 25% |
| Profit factor | > 1.2 |
| Trades (OOS) | > 30 |

Subject to **multiple-testing correction** across strategies (Benjamini–Hochberg; deflated Sharpe).

### 6.4 Sensitivity

One-at-a-time ±20% on \(k_{\text{sl}}, k_{\text{tp}}, \tau\); require performance stable in **neighborhood** (not sharp peak).

---

## 7. Implementation Checklist

| Item | Specification |
|------|----------------|
| **Data** | Daily OHLCV min 252 days before live signal; intraday 5–60m if pattern-based |
| **Indicators** | Document exact periods (14 ATR, 20 BB, etc.) |
| **Execution assumption** | Signal on bar \(t\) close → fill bar \(t+1\) open for backtest realism |
| **Costs** | Build per-class bps table (stocks 5–15 bps; crypto 3–30 bps; FX spread in pips) |
| **Latency** | Signal generation < 1 bar; execution within next session |
| **Monitoring** | Alert if live slippage > 2× backtest assumption or DD breach |

---

## 8. Key Steps Summary

1. **One-sentence overview:** Ingest clean OHLCV, compute regime-aware indicators, aggregate weighted scores, validate gates, set ATR/vol-based TP/SL with microstructure floors, size positions to risk budget, enforce portfolio caps, then validate OOS with walk-forward and multiple-testing-aware stats.

2. **Three critical parameter decisions:** (i) Train/test window and embargo, (ii) \(k_{\text{sl}}, k_{\text{tp}}\) and \(\delta_{\text{sl}}\) by asset class, (iii) composite threshold \(\tau\) and regime multipliers.

3. **First risk safeguard:** **Next-bar-open execution + explicit spread/slippage floors in SL distance** before trusting any Sharpe improvement.

---

## 9. Risk & Validation Checklist (mandatory deliverables)

These items are **mandatory artifacts** for any strategy promoted beyond research. They complement [TESTING_PROTOCOL.MD](../TESTING_PROTOCOL.MD).

| Area | Deliverable | Pass criteria (examples) |
|------|-------------|---------------------------|
| **Data integrity** | Data Quality Report (template: Appendix C) | Missingness < 0.1% on core fields; UTC alignment; corporate actions / rolls validated |
| **Features** | Correlation heatmap (raw OHLCV vs indicators); redundancy check | No redundant pair with abs(ρ) > 0.95 in final feature set without explicit role |
| **Optional ML layer** | Permutation or SHAP sanity on ranked features | Top features stable across OOS folds; not dominated by one noisy series |
| **Regime robustness** | ≥2 independent regime views + **consensus** rule | e.g. vol percentile + HMM state + macro filter; min dwell 10–20 sessions before flip |
| **Over-fitting** | Purged walk-forward **or** purged K-fold; parameter tornado / ±20% sensitivity | OOS Sharpe drop vs IS ≤ policy (e.g. 15 pp); ±20% params → Sharpe change ≤ 10% (tunable) |
| **Costs** | Explicit fee + spread + slippage model; **cost-adjusted Sharpe** | Net Sharpe reported alongside gross; net PF > 1.0 on liquid universe |
| **Capacity** | Max size vs ADV; participation rate cap | e.g. ≤5% ADV/day; scale-down sim shows <X bps impact |
| **Sizing & tails** | DD-aware sizing; optional stress (2σ gap, vol shock) | Document max DD path under stress |
| **Compliance** | Compliance matrix (Appendix D) | Jurisdiction-specific rows filled or “N/A + rationale” |
| **Execution** | Execution Model Spec: order type, latency, partial fills | Limit vs market documented; latency bound; partial-fill rule |
| **Live ops** | Governance plan: KPIs, alerts, retrain cadence, drift tests | See §9.1 |
| **Reproducibility** | Reproducibility package (Appendix E): versioned code, env lockfile, seeds, run-book | New analyst can reproduce IS numbers within tolerance |
| **Edge cases** | Holiday / halt / flash-crash handling; **default flat** if data bad | Tests for known calendar gaps |

### 9.1 Governance & monitoring (minimum)

| KPI | Example alert |
|-----|----------------|
| Rolling 60d Sharpe (live) | Alert if < 0 vs backtest median − 0.5 |
| Realized vs model slippage | Alert if > 2× assumed |
| Turnover / day | Alert if > 2× backtest p95 |
| Max DD | Halt new risk at policy threshold |

**Retrain / recalibrate:** Quarterly review of parameters; immediate review if drift test (e.g. population stability of signal scores) fails.

### 9.2 Execution model specification (minimum fields)

- Order types allowed (market / limit / stop).  
- Max latency (signal time → order ack).  
- Slippage model: fixed bps + f(ADV participation).  
- Partial fills: cancel/replace vs accept policy.

---

## 10. Recommended multi-asset walk-forward setup

**Goal:** Comparable OOS periods across stocks, crypto, forex, ETFs, commodities, bonds without calendar leakage.

**Recommended default (daily strategies):**

| Parameter | Value | Rationale |
|-----------|--------|-----------|
| Train window | **504** trading days (~24 months) | Enough for yearly seasonality + parameter stability |
| Test window | **126** days (~6 months) | Statistically meaningful; aligns with quarterly business review |
| Step | **126** days | Non-overlapping OOS blocks |
| Embargo | **10** trading days | Reduces leakage from overlapping indicator windows (see López de Prado purging) |
| Asset grouping | Run **per asset class** first; then **pooled** OOS with class fixed effects | Avoids mixing microstructure regimes in one regression |
| Multi-asset constraint | Same **calendar** (UTC); skip symbols with <252 days in train | Prevents “young alt” bias |

**Process:**

1. Align all series to **UTC** daily bars; apply **same** holiday calendar per venue (crypto: 7d; others: exchange calendar).  
2. For each WF window: **fit** parameters only on train; **freeze**; evaluate on test **with costs**.  
3. **Aggregate** OOS metrics per class (median Sharpe, pooled PF) and **global** (Fisher combined p-value optional).  
4. **Sensitivity:** ±20% on \(k_{\text{sl}}, k_{\text{tp}}, \tau\); require Sharpe degradation ≤ agreed threshold (e.g. 10% relative).

**Alternative (high-frequency or many params):** **Purged K-fold** with embargo (López de Prado) instead of single WF path—use when search space is large to reduce multiple-testing bias.

---

## Appendix A — Pseudocode: ATR stops + entry gate

```text
INPUT: OHLCV, params (k_sl, k_tp, delta_sl, tau)
COMPUTE ATR14, SMA200, RSI14, ADX14, composite score S
IF S < tau: return NO_TRADE
IF regime_vix_high: m_vol <- 1.25 ELSE m_vol <- 1.0
D_sl <- m_vol * max(k_sl * ATR14, delta_sl * Close)
SL <- Close - D_sl
TP <- Close + k_tp * D_sl
IF is_forex: SL <- adjust_for_spread_floor(SL, 2 * typical_spread)
EMIT signal (Entry=Close, SL, TP)
```

---

## Appendix B — Self-check (spec compliance)

- Formulas explicit: ATR, RSI, MACD, SL/TP, composite \(S\), fixed-fractional \(Q\).  
- Metrics defined: realized vol, Sharpe, Sortino, max DD, Calmar, IR, profit factor, win rate.  
- All six asset classes have distinct microstructure + numeric examples.  
- Risk: sizing + portfolio + regime filters + costs/slippage acknowledged.  
- Backtesting: walk-forward windows, OOS metrics, sensitivity, min history 252d.  
- Implementation: pipeline steps + checklist + pseudocode.  
- Risk & validation: §9–10; Data Quality Report (Appendix C); compliance matrix (Appendix D); reproducibility (Appendix E).

---

## Appendix C — Data Quality Report (template)

Use this as a **standalone artifact** per universe / data vendor refresh. Fill every section; attach plots as files or notebook outputs.

### C.1 Metadata

| Field | Value |
|-------|--------|
| Report ID | `DQR-YYYY-MM-DD-<universe>` |
| Data vendor / feed | |
| Instrument universe (count) | |
| Bar frequency | |
| Time zone (storage) | UTC (required) |
| Report author / date | |

### C.2 Coverage & calendar

- **Trading calendar(s):** exchange(s) + holiday file version.  
- **Expected bars per symbol:** vs actual (heatmap: symbol × date missing flag).  
- **First / last valid timestamp** per symbol.  
- **Stitched sessions:** (e.g. 24/7 crypto vs RTH equities) — document rule.

### C.3 Field-level quality

| Field | Missing % | Inf / NaN | Constant flag | Notes |
|-------|-----------|-----------|---------------|--------|
| Open / High / Low / Close / Volume | | | | |
| Adj close / splits / dividends (equities) | | | | |
| Funding (perps) | | | | |

**Acceptance:** missing % on core OHLCV < 0.1% after alignment, or list exceptions with cause.

### C.4 Outliers & jumps

- **OHLC consistency:** High ≥ max(O,C), Low ≤ min(O,C) violations count.  
- **Returns:** flag days with |r| > k·σ (k = 6–10) or fixed threshold per asset class.  
- **Volume:** zero-volume days; spike vs 90d median.  
- **Corporate actions:** split/dividend events cross-checked vs vendor B.  
- **Rolls (futures):** roll methodology; artificial gap treatment.

### C.5 Alignment & duplicates

- **Duplicate timestamps:** count = 0 required.  
- **Timezone:** all bars UTC; document DST for FX session labels if used.  
- **Merge keys:** symbol, ts — unique constraint verified.

### C.6 Cleaning applied (document)

- Winsorisation / clipping (limits).  
- Interpolation: **not** used on OHLCV unless justified (prefer forward-fill metadata only).  
- De-meaning / scaling: train-only fit for ML features.  

### C.7 Validation summary

| Check | Result |
|-------|--------|
| Heatmap (missing by symbol × time) | Pass / Fail |
| Outlier log reviewed | Pass / Fail |
| Corporate actions / rolls | Pass / Fail |
| Ready for signal layer | Yes / No |

---

## Appendix D — Compliance matrix (structure)

Map **each v2 component** to obligations. Jurisdiction columns are examples — fill with counsel for your entity.

**Rows (v2 components):** data ingestion; indicator layer; regime layer; signal scoring; entry validation; TP/SL; sizing; portfolio constraints; execution adapter; logging; monitoring.

**Columns (example):**

| Component | Data / privacy | Market abuse / manipulation | Short sale / locate | Leverage / margin | Best execution | Recordkeeping | Retail suitability (if applicable) |
|-----------|----------------|----------------------------|---------------------|-------------------|----------------|---------------|-------------------------------------|
| Data ingestion | License, PII | N/A | N/A | N/A | N/A | Retention policy | N/A |
| Signal + orders | N/A | No layering / spoofing | Locate for shorts | Limits | Policy | Order ID audit trail | Risk disclosure |
| Monitoring | N/A | Surveillance hooks | N/A | Breach alerts | N/A | Log retention | Client reporting |

**Per cell:** “Applicable Y/N”, “Control”, “Owner”, “Evidence link”.

Expand rows to match every pipeline stage in §1.1 (one row per stage is clearer for audit than lumped “Signal + orders”).

---

## Appendix E — Reproducibility package (minimum)

| Artifact | Contents |
|----------|----------|
| **Version control** | Tag or commit hash used for production results |
| **Environment** | `requirements.txt` or lockfile; Python version; OS |
| **Determinism** | Random seeds (numpy, torch, etc.); whether multi-threading is bounded |
| **Config** | Single YAML/JSON with all strategy parameters for the reported run |
| **Data snapshot** | Vendor + universe + as-of date; path or checksum of input bars |
| **Run-book** | Commands to regenerate figures, tables, and OOS metrics (copy-paste order) |
| **Container (optional)** | Dockerfile that installs locked deps and runs the backtest entrypoint |

---

## 11. Top Strategy Research Snapshot (Cross-Asset + Hoffman)

This section consolidates strategy candidates repeatedly observed near the top of internal backtest outputs.
Use this as a starting universe for deeper validation, not as auto-promotion criteria.

### 11.1 Source hierarchy for trust

Use sources in this order when ranking candidates:

1. `multi_asset/data/backtest_results.json` (contains p-values and significance flags).
2. `baby_strategies/quant_validation_results.json` (bootstrap intervals, probabilistic and deflated Sharpe style checks).
3. `alpha_engine/data/monte_carlo_results/batch_validation_summary.json` (fragility/overfit diagnostics).
4. `baby_strategies/new_asset_class_backtest_results.json` and `cross_asset_edge_finder_results.json` (broad scan and discovery).
5. Narrative markdown reports (lowest trust unless reproducible to JSON metrics).

### 11.2 Cross-asset candidate shortlist

The following are strong documentation candidates by class based on observed win rate, profit factor, Sharpe, and trade count where available.

| Asset class | Candidate strategy | Noted strengths (from repo result files) |
|-------------|--------------------|-------------------------------------------|
| Crypto | `crypto_bb_squeeze_breakout_momentum` | High win rate / profit factor on selected symbols in `baby_strategies/new_asset_class_backtest_results.json` |
| Crypto | `crypto_realized_skew_contrarian` | Diversifies breakout logic with distribution-skew contrarian edge |
| Forex | `forex_trend_breakout_atr_confirm` | Better trade count than many thin FX variants |
| Forex | `F_SHORT_Only_Contrarian` | Strong single-pair metrics in `cross_asset_edge_finder_results.json` |
| Equities | `equity_low_vol_momentum_pullback` | Strong return profile with acceptable trade count on some symbols |
| Equities | `A_SuperTrend_VWMA` | Solid Sharpe/PF in cross-asset scans |
| ETFs/Bonds | `hyperopt_connors_rsi2` (multi-asset suite) | Significant p-value and robust PF in `multi_asset/data/backtest_results.json` |
| Commodities | `commodity_mom12_1_trend_dip` | Strong commodity sleeve returns in asset-class bundle results |
| Commodities | `C_Triple_Confirmation` | Strong GC=F metrics in cross-asset scan |
| Multi-class | `connors_rsi2` family | Persistent baseline performer across multiple historical runs |

### 11.3 Hoffman family research notes

Hoffman-related implementations are broad in this repo (`baby_strategies`, `paper_trading/strategies`, root backtest scripts, and `backtest_results/hoffman_*.json`).
For governance, split the family into three buckets before promotion:

1. **Production candidates:** Hoffman variants with adequate sample size, cost-adjusted PF > 1, and stable OOS folds.
2. **Watchlist candidates:** Good point estimates but limited trades or narrow symbol dependence.
3. **Research-only:** High headline metrics not yet replicated in trusted JSON validation suites.

Minimum Hoffman gate before any live/audit promotion:

1. Trades >= 100 in aggregate OOS windows (or documented low-frequency exception).
2. Cost-adjusted PF >= 1.2.
3. OOS Sharpe >= 0.5 with deflated Sharpe non-failure.
4. No catastrophic fold (for example fold DD > 2x median fold DD).

---

## 12. Quant/Hedge-Fund Anti-Drift Backtesting Standard

Backtest drift is the divergence between historical simulation assumptions and real execution behavior.
This section defines required controls to keep research and live behavior aligned.

### 12.1 Drift taxonomy

1. **Data drift:** distribution changes in returns, spread, volume, or event frequency.
2. **Feature drift:** indicator distributions shift (for example RSI regime occupancy changes).
3. **Execution drift:** slippage/fill assumptions understate reality.
4. **Model drift:** score-to-outcome mapping decays over time.

### 12.2 Required anti-drift controls (mandatory)

1. **Purged walk-forward with embargo:** enforce train/test separation for all parameter searches.
2. **Cost stress layers:** run base, 1.5x cost, and 2.0x cost scenarios; reject if edge disappears at 1.5x.
3. **Parameter neighborhood stability:** +/-20% perturbation on key params; reject sharp-peak solutions.
4. **Regime-sliced attribution:** report performance in trend/chop/high-vol/low-liquidity subsets.
5. **Live-vs-backtest drift monitor:** compare realized slippage, turnover, hold time, and hit rate to expected bands.

### 12.3 Statistical best practices used by institutional workflows

1. **Deflated Sharpe style correction:** adjust Sharpe significance for multiple testing.
2. **False discovery rate control:** Benjamini-Hochberg style filtering when many strategies are screened.
3. **Bootstrap confidence intervals:** report confidence bands for PF, Sharpe, and expectancy.
4. **Probability of backtest overfitting (PBO) proxy:** use combinatorial/purged validation where search breadth is large.

### 12.4 Deployment safeguards for drift

1. **Canary allocation:** deploy with reduced capital until live metrics match expected bands for N trades.
2. **Auto-throttle:** reduce position sizes when slippage or drawdown breaches warning thresholds.
3. **Hard kill switch:** disable new entries when max drift threshold is hit (for example realized slippage > 2x modeled for 20 trades).
4. **Recalibration cadence:** fixed schedule (monthly/quarterly) plus event-triggered review, never ad-hoc overfitting.

### 12.5 Drift KPI pack (minimum)

| KPI | Baseline source | Alert threshold |
|-----|------------------|-----------------|
| Realized slippage bps | Backtest cost model | > 2x model for rolling 20 trades |
| Rolling hit rate | OOS expected hit rate | Outside 95% binomial interval |
| Average hold bars | OOS hold distribution | > 1.5x median OOS hold |
| Rolling Sharpe (live) | OOS Sharpe median | < (median - 0.75) for 2 windows |
| Max drawdown pace | OOS DD trajectory | DD slope above stress envelope |

These controls are required for all asset classes and strategy families, including Hoffman variants.

---

*End of framework v2.*
