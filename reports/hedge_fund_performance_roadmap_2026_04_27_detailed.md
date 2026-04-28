# Hedge-Fund Performance Roadmap — DETAILED — 2026-04-27

Companion doc to `reports/hedge_fund_performance_roadmap_2026_04_27.md`. This file contains the per-class strategy roster, symbol-level performance, exact config changes, and the copy-trader / passive-replication fallback playbook for any class we can't get to Tier 3 within 60 days.

**Data source:** `audit_trail/data/dashboard_payload.json`, `picks.recent_closed`, n=3500. Payload age 2.0h at audit start. Cross-checked against `audit_dashboard/data/dashboard_data.json` — 0.00% divergence.

---

## CRYPTO — n=1598, WR 42.2%, PF 1.140, MaxDD 137%, Tier 3

### What's working (keep / promote)

| Strategy | n | WR% | PF | Sum PnL% | Notes |
|---|---:|---:|---:|---:|---|
| `luxalgo_confluence` | 181 | 50.8 | 1.47 | +63.08 | Top contributor by total PnL. **But** flagged paper-only in `strategy_blocklist.py` line 174 — it's still emitting live? Investigate. |
| `claude_ml_moderate_mut` | 41 | 63.4 | 2.65 | +40.00 | Strong WR, strong PF — promote in HC gate weight. |
| `st_fear_greed_contrarian` | 256 | 47.7 | 1.24 | +36.62 | **Already retired** (line 36 of blocklist) yet has 256 closed in this 3,500 window. Retirement post-dates these trades — verify no new emissions since 2026-04-20. |
| `MeanReversionBB` | 18 | 55.6 | 1.82 | +12.12 | Small n, decent edge. Watch. |
| `atr_percentile_gate` | 25 | 84.0 | 3.51 | +7.16 | High WR but small n; treat as filter not standalone. |

### What's bleeding (retire / paper-flag)

| Strategy | n | WR% | PF | Sum PnL% | Action |
|---|---:|---:|---:|---:|---|
| `macd_rsi_confluence` | 172 | 37.2 | 0.79 | **−49.38** | RETIRE — add to `_RETIRED_STRATEGIES` |
| `quan_engine` | 314 | 30.3 | 0.66 | −24.02 | RETIRE — sibling of already-retired `quan_engine_scalp` |
| `rsi_bounce` | 32 | 40.6 | 0.64 | −21.37 | RETIRE |
| `ensemble` | 37 | 27.0 | 0.52 | −18.74 | RETIRE — generic name, likely zombie |
| `unknown` | 42 | 26.2 | 0.68 | −17.83 | INVESTIGATE — picks with no `strategy` field; trace emitter |

### Poison symbols (n≥10, WR<30%)

| Symbol | n | WR% | Sum PnL% |
|---|---:|---:|---:|
| TONUSDT | 11 | 9.1 | −18.03 |
| ONDOUSDT | 24 | 12.5 | −16.32 |
| OPUSDT | 22 | 27.3 | −12.51 |
| HYPEUSDT | 46 | 26.1 | −8.50 |
| TIAUSDT | 16 | 25.0 | −7.71 |
| LTCUSDT | 81 | 27.2 | −0.88 |

**Action:** drop all six from the CRYPTO universe in `alpha_engine/config.py` `CRYPTO_UNIVERSE`. Combined drag ≈ −63% cumulative.

### Direction asymmetry

- LONG: n=1146, WR 44.4%, sum **+156.10%**
- SHORT: n=452, WR 36.5%, sum **+2.64%**

Effectively **all** crypto edge is LONG. SHORTs add risk for ~zero edge. **Action:** disable SHORT emission until LONG-only PF > 1.4 holds for 30 days.

### Concrete config changes

```python
# alpha_engine/strategy_blocklist.py — add to _RETIRED_STRATEGIES
"macd_rsi_confluence",   # n=172 WR 37.2% sum -49.38
"quan_engine",           # n=314 WR 30.3% sum -24.02
"rsi_bounce",            # n=32  WR 40.6% sum -21.37
"ensemble",              # n=37  WR 27.0% sum -18.74

# alpha_engine/config.py — remove from CRYPTO_UNIVERSE
# TONUSDT, ONDOUSDT, OPUSDT, HYPEUSDT, TIAUSDT, LTCUSDT

# alpha_engine/scanner.py — add direction guard
# if pick.asset_class == "CRYPTO" and pick.direction in ("SHORT","SELL"):
#     return None  # paper-only until LONG PF > 1.4 for 30d
```

### Path to Tier 2 (PF ≥ 1.30, DD ≤ 25%)

1. Apply retirements + universe drops + SHORT-disable above (→ expected PF ≈ 1.30, DD ≈ 60%).
2. Add per-trade vol-scaling: position size = target_vol / realized_30d_vol (caps Kelly fraction at 0.25). MaxDD should halve.
3. Run 30 days. If PF holds ≥ 1.30, expand position sizing; else retain only `claude_ml_moderate_mut` + `luxalgo_confluence` (after paper-only review) and drop everything else.

### CRYPTO fallback if Tier 3 not achieved by 2026-06-27

| Replicator | Type | Why |
|---|---|---|
| **Hyperliquid HLP vault** | On-chain market-maker vault | Long-running ~Sharpe 1.8 net of fees |
| **ByBit Copy Trading** | Filter Sharpe ≥ 1.5, age ≥ 12mo, DD ≤ 20%, AUM ≥ $500K | Mirrors top-decile alpha |
| **3Commas** | Top SmartTrade signal providers | Curated, audited track records |
| **GMX GLP / GM pools** | Passive LP exposure | Uncorrelated yield ~15% APY |

---

## EQUITY — n=381, WR 52.0%, PF 1.385, MaxDD 101%, Tier 2 candidate

### What's working

| Strategy | n | WR% | PF | Sum PnL% |
|---|---:|---:|---:|---:|
| `rs-breakout-scout` | 17 | 76.5 | 6.19 | +42.30 |
| `Breakout Momentum` | 37 | 59.5 | 1.72 | +37.63 |
| `Bollinger MR` | 56 | 46.4 | 1.35 | +27.41 |
| `stocks_rsi2_pullback` | 20 | 75.0 | 5.08 | +12.91 |
| `quality-minus-junk` | 18 | 61.1 | 1.44 | +8.70 |

`rs-breakout-scout` is our single best strategy across all classes by PF; small n=17 keeps it tentative but it's a clear "promote in HC gate weight" candidate. `quality-minus-junk` is essentially AQR's QMNT factor — confirms our equity research is replicating known institutional alpha.

### What's bleeding

| Strategy | n | WR% | Sum PnL% | Action |
|---|---:|---:|---:|---|
| `Classic Momentum` | 41 | 36.6 | −15.38 | Re-tune lookback (currently likely 20d; try 60–120d which is the Jegadeesh-Titman canonical window) before retiring |

### Poison symbols

- `JNJ` n=23, WR 13.0%, sum **−44.21**

Single symbol responsible for ~30% of EQUITY drawdown. **Action:** remove `JNJ` from EQUITY universe immediately. EQUITY PF projected to lift from 1.385 → ~1.55 (Tier 1 territory).

### Direction

LONG n=377 WR 52.5% sum +235.76 / SHORT n=4 WR 0% sum −3.64. SHORTs are statistically zero — already effectively long-only. Keep it that way.

### Path to Tier 1 (Sharpe ≥ 2.0 annualized, DD ≤ 15%)

1. Drop JNJ from universe.
2. Vol-target the book: scale each position to 1% portfolio vol contribution. MaxDD 101% → expected ~30%.
3. Add a 200-day SMA market-regime filter: skip new longs when SPY < SPY200d. Cuts drawdown periods historically by 40–60%.
4. Promote `rs-breakout-scout` and `stocks_rsi2_pullback` weighting in HC gate (subject to n≥30 confirmation).

### EQUITY fallback (already at Tier-2 candidate; only needed if regime breaks)

| Replicator | Ticker | Strategy mirrored |
|---|---|---|
| AQR Quality-Minus-Junk | QMNT | quality factor |
| Alpha Architect Quantitative Momentum | QMOM (US) / IMOM (intl) | momentum factor |
| Composer.trade | RIEF-style symphonies | Renaissance public-13F replication |
| WisdomTree US Quality Dividend Growth | DGRW | quality + dividend |

---

## FOREX — n=794, WR 50.4% (UNRELIABLE), PF 1.349, NoiseWin 63.2%

### Why the headline is suspended

63.2% of WIN trades have `|pnl_pct| < 0.05%` — the resolver at `audit_trail/outcome_resolver.py:384-405` is mis-marking flat closes (live-close-bug; see `feedback_noncrypto_resolver_live_close_bug.md`). Every aggregate FOREX number is contaminated. Specific evidence:

| Strategy | n | WR% | PF | Sum | Noise% |
|---|---:|---:|---:|---:|---:|
| `forex_rsi2_mean_reversion` | 555 | 49.0 | 3.62 | +34.39 | **63%** |
| `fx_smart_carry_trade_momentum` | 15 | 60.0 | 118.58 | +2.40 | 44% |
| `non_crypto_consensus` | 101 | 53.5 | 1.34 | +0.01 | **100%** |
| `cta_cross_asset_tsmom` | 28 | 35.7 | 0.56 | −0.70 | 70% |

The PF 118 on `fx_smart_carry_trade_momentum` and PF 3.62 on `forex_rsi2_mean_reversion` are mathematical artifacts: 1-bp wins divided by tiny losses. `non_crypto_consensus` is **already in `_RETIRED_STRATEGIES`** (blocklist line 40, 59) yet has 101 emissions in this window — verify retirement is enforced.

### Action sequence

1. **Fix resolver bug first.** Until done, no further FOREX strategy decisions.
2. Re-resolve historical FOREX picks (~1700 affected per the feedback doc).
3. Re-run this analysis on clean data.
4. If clean PF ≥ 1.30 with NoiseWin% ≤ 15%, promote to Tier 3 candidate. If not, fall back.

### FOREX fallback (likely path)

| Replicator | How |
|---|---|
| **MyFXBook AutoTrade** | Filter: Sharpe ≥ 1.0, age ≥ 12mo, DD ≤ 15%, AUM ≥ $250K, win-rate ≥ 50% |
| **eToro CopyPortfolio "Forex Master"** | Curated FX signal copy |
| **Dukascopy Strategy Contest top-3** | Live-tracked, audited |
| **DBV / UUP / FXE** | Macro FX ETF replication (carry / dollar / euro) |

---

## COMMODITY — n=622, WR 42.6% (UNRELIABLE), PF 0.896, NoiseWin 66.8%

### Why the headline is suspended

Same resolver bug. Worse contamination than FOREX:

| Strategy | n | WR% | PF | Sum | Noise% |
|---|---:|---:|---:|---:|---:|
| `futures_momentum` | 488 | 44.7 | 1.29 | +16.11 | 61% |
| `cta_cross_asset_tsmom` | 32 | 40.6 | 1.60 | +1.90 | **92%** |
| `cta_golden_cross_200` | 26 | 42.3 | 0.64 | −0.02 | **100%** |
| `cta_commodity_momentum_term` | 46 | 37.0 | 0.02 | −4.29 | **100%** |

`cta_*` strategies are functionally **emitting flat trades only** — every "win" is sub-5bp. Either the strategies have no edge or the resolver bug masks all real outcomes. Cannot tell until resolver is fixed.

### Poison symbols

| Symbol | n | WR% | Sum |
|---|---:|---:|---:|
| CT=F (Cotton) | 12 | 8.3 | −8.41 |
| KC=F (Coffee) | 12 | 8.3 | −6.02 |

Drop both from universe. Soft commodities are notoriously hard for trend strategies (low liquidity, weather-shock noise).

### Direction

LONG n=333 WR 45.0% sum −4.59 / SHORT n=289 WR 39.8% sum −5.23. **Both directions losing.** Either there's no commodity edge or it's hidden by the resolver bug.

### Action sequence

1. Fix resolver bug (P0).
2. Drop CT=F, KC=F from universe.
3. If clean PF still < 1.10, replicate institutional managed-futures instead of running our own.

### COMMODITY fallback (high-confidence path)

| Replicator | Type | Strategy mirrored |
|---|---|---|
| **DBMF** (iMGP DBi Managed Futures) | ETF | Reverse-engineered top 20 CTA trend funds |
| **KMLM** (KFA Mount Lucas) | ETF | Mount Lucas trend index |
| **CTA** (Simplify Managed Futures) | ETF | Multi-strategy CTA replication |
| **WTMF** (WisdomTree Managed Futures) | ETF | Diversified trend |

These ETFs deliver Sharpe ≈ 0.7–1.0 net of fees with DD ≤ 15% — Tier-3 institutional baseline. Worth replicating directly until our CTA strategies prove out on clean data.

---

## ETF — n=83, WR 54.2%, PF 1.220, MaxDD 45%, Tier 3 (small n)

### Strategy detail

Sample is too small for individual strategy breakdown (no strategy has n≥15). Aggregate-only:

- LONG only (n=83), WR 54.2%, sum +20.25%.
- Monthly trend: 2026-02 n=9 WR 55.6% / 2026-03 n=43 WR 37.2% sum −32.58 / **2026-04 n=31 WR 77.4% sum +51.17**. Sharp improvement in April.
- NoiseWin% 6.7% — clean data, the resolver bug doesn't affect ETF as severely.

### Action sequence

1. Continue running. Aim for n ≥ 150 closed picks within 30 days.
2. Expand universe to sector-rotation (XLK/XLF/XLE/XLV pairs) and risk-on/off (SPY vs TLT, IWM vs QQQ).
3. Once n ≥ 150, re-evaluate per-strategy and promote/retire.

### ETF fallback

| Replicator | Type |
|---|---|
| **RPAR / NTSX / SWAN** | Bridgewater All-Weather replication |
| **Alpha Architect VMOT** | Value + momentum + trend |
| **Cambria Global Asset Allocation (GAA)** | Meb Faber 13-asset allocation |

---

## BOND — n=17, WR 47.1%, PF 1.601, MaxDD 3.1%, statistically void

### Why we can't conclude

n=17 is too small to call any number meaningful. PF 1.6 looks great but a single trade flip moves it 0.3+. NoiseWin% on the wins is 12.5% which is borderline.

### Action sequence

1. Either expand emission rate to reach n ≥ 100 within 30 days, or retire the class entirely and replicate.
2. Direction split: LONG n=9 WR 44.4% sum −2.10 / SHORT n=8 WR 50.0% sum +4.94. Marginal SHORT edge but n is meaningless.

### BOND fallback (recommended unless we hit n ≥ 100)

| Replicator | Type |
|---|---|
| **PIMCO BOND** (BOND ETF) | Active core bond, Bill Gross/Dan Ivascyn lineage |
| **JPST** (JPMorgan Ultra-Short) | 1-yr duration, low DD |
| **TLT / IEF / SHY ladder** | Passive duration exposure |
| **Brevan Howard Master replication** | Macro bond via fund-of-fund ETFs |

Honestly, bonds are the one class where passive replication likely beats us. Recommend dropping live emission and using BOND/JPST/TLT as a strategic allocation overlay.

---

## ML Retraining — three confirmed P0 bugs

From section 4 of the audit (`reports/asset_class_independent_recompute_2026_04_27_run2.md`):

| Bug | Evidence | Fix |
|---|---|---|
| `ml_gatekeeper/models/gatekeeper_model.joblib` is **293.9h stale** | Last commit `8b2cb61c37` 2026-04-15. Workflow `audit-dashboard.yml` runs gatekeeper hourly at line 321–324 but commit step never includes `ml_gatekeeper/models/`. | Add `git add ml_gatekeeper/models/` to the workflow's commit step. |
| `ml_crypto_predictor/results/` directory **does not exist** | `self_improvement.py` reads `ml_crypto_predictor/results/v4_training_summary.json`. | Either `mkdir -p ml_crypto_predictor/results/` and seed the JSON, or rewrite the path to `ml_crypto_predictor/enhanced_models/`. |
| `alpha_engine/models/ml_ranker.joblib` and `meta_labeler.joblib` **not in tree** | Imports exist in `alpha_engine/scanner.py` but artifacts missing. | Verify training pipeline produces them, or remove the dead import paths. |

### Fresh / OK

- `mercury2/models/top_gainer.joblib` — 1.2h fresh ✅
- `claude_gainer_ml/models/training_meta.json` — `trained_at=2026-04-27T05:31:07Z` ✅
- `ml_battleground/retrain_trigger.json` — `trained_at=2026-04-27T22:56:03Z` ✅

---

## Concrete sequence of PRs (one-week sprint)

1. **PR-A: Resolver bug fix** (`outcome_resolver.py`). Re-resolve ~1700 historical non-crypto picks. **Blocks PR-D and PR-E.**
2. **PR-B: ML artifact commit fixes** (`audit-dashboard.yml`, `ml_crypto_predictor/results/` seed). Independent.
3. **PR-C: CRYPTO retirements + universe + SHORT-disable** (`strategy_blocklist.py`, `config.py`, `scanner.py`). Independent.
4. **PR-D: EQUITY JNJ drop + vol-target + SPY200d regime filter**. Builds on PR-C.
5. **PR-E: FOREX/COMMODITY clean-data re-evaluation**. Requires PR-A merged + 24h of fresh resolved data.
6. **PR-F: HC gate relaxation** (lower WR floor or `strat_fwd_wr` by ~5pp). Independent. Lifts pass rate from 0.75% toward 2%.

After 30 days running these, re-score against the Tier table. If FOREX or COMMODITY can't reach Tier 3, replicate via DBMF/KMLM (commodities) and MyFXBook AutoTrade top-decile (FX) — that's the institutional-grade fallback.

---

## Appendix: tooling used

- `tools/_recompute_2026_04_27.js` — per-class aggregation (committed).
- `tools/_root_cause_2026_04_27.js` — strategy/symbol/direction breakdown.
- `tools/_per_class_deep_2026_04_27.js` — this report's input generator.
- `tools/audit_what_if_entry_day.js` — HC filter what-if (Apr 25–27).
- `audit_dashboard/hc_filter.js` — gate logic reference (`evaluateHcGates1to9`).
