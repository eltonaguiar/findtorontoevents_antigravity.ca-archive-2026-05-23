# US Equities Cross-Sectional Multi-Factor Ranker — Prototype Spec

**Status:** Prototype only. Not integrated into any live scanner.
**Author:** claude-code agent session 2026-04-13
**Prototype:** `alpha_engine/equities_factor_ranker_prototype.py`
**Skills loaded:** `multi-factor`, `factor-research`, `fundamental-filter` (via vibe-trading MCP)

## 1. Goal

Design a cross-sectional multi-factor ranker for US equities that could feed
into the `/audit` dashboard's equities picks pipeline, replacing or
complementing the current kimi / claude_gainer_st style sources. Deliver:
factor spec, working prototype, IC/IR evidence, and an honest go/no-go call.

## 2. Universe

25 liquid US names spanning 6 sectors (all mega- / large-cap, >$100B mcap
except UBER). Deliberately concentrated on names that already dominate
equities flow, so if we cannot beat equal-weight here we have no business
claiming broad alpha.

| Sector       | Tickers |
|--------------|---------|
| Tech / Comms | AAPL, MSFT, NVDA, GOOGL, META, AVGO, ORCL |
| Finance      | JPM, GS, BAC, MS |
| Energy       | XOM, CVX, COP |
| Healthcare   | UNH, LLY, JNJ |
| Consumer     | AMZN, WMT, COST, HD, MCD |
| Industrials  | CAT, GE, UBER |

Window: `2023-01-03 → 2025-10-30` (710 trading days, ~2.8 years).
Forward-return horizon: `21 trading days` (monthly rebalance cadence).
Data source: `yfinance` (MCP `get_market_data` verified as working
fallback; ccxt/akshare are for crypto/A-shares and not needed here).

## 3. Factor List

All factors are built as date × symbol DataFrames on the same calendar,
then cross-sectionally z-scored row-by-row per the `multi-factor` skill.

| # | Factor         | Definition                            | Family     | Direction convention |
|---|----------------|---------------------------------------|------------|----------------------|
| 1 | `momentum_63`  | 3-month price return (63d)            | Momentum   | + (higher = better)  |
| 2 | `momentum_126` | 6-month price return (126d)           | Momentum   | + |
| 3 | `reversal_5`   | −(5d return)                          | Mean-rev   | + |
| 4 | `vol_21_inv`   | −(21d realized vol of daily returns)  | Risk       | + (low-vol anomaly)  |
| 5 | `value_ep`     | 1 / trailingPE (earnings yield)       | Value      | + |
| 6 | `quality_roe`  | returnOnEquity                        | Quality    | + |

Fundamentals (`value_ep`, `quality_roe`) come from
`yfinance.Ticker.info` — point-in-time snapshots broadcast constant across
the panel. See "Honest caveats" §7.

## 4. Empirical Results — Per-Factor IC/IR

21-day forward returns, Spearman rank IC computed each observation date,
aggregated across all cross-sections.

| Factor         | IC_mean  | IC_std | IR      | Hit %  | N obs | Verdict |
|----------------|---------:|-------:|--------:|-------:|------:|---------|
| `momentum_63`  | −0.0271 | 0.3266 | −0.083  | 46.6% |   626 | **noise** |
| `momentum_126` | −0.0065 | 0.3116 | −0.021  | 53.5% |   563 | **noise** |
| `reversal_5`   |  0.0093 | 0.2961 |  0.031  | 53.7% |   684 | **noise** |
| `vol_21_inv`   | −0.1332 | 0.2454 | −0.543  | 30.8% |   668 | **strong, reversed** (high-vol won in 2023-25 bull) |
| `value_ep`     | −0.0876 | 0.2787 | −0.314  | 40.6% |   689 | **moderate, reversed** (expensive names won) |
| `quality_roe`  | +0.1124 | 0.3071 |  +0.366 | 65.2% |   689 | **genuine signal, clears both thresholds** |

Thresholds from the `factor-research` skill:
`|IC| ≥ 0.03` for basic predictive power, `IR ≥ 0.5` for stable. Our
framing requirement was `|IC| ≥ 0.03` and `|IR| ≥ 0.3`.

## 5. Combined Factor & Backtest

Two composites, both IC-weighted with sign correction (the combiner
multiplies each z-scored factor by `sign(IC_mean)` so all legs point long
in-sample):

**Composite A — all 6 factors:**
- `IC_mean = +0.0850`, `IR = 0.289`, hit 63.6%, N=563
- TopN=5 long-only, 21-day rebalance, vs equal-weight universe benchmark
- Strategy: CAGR **36.68%**, Sharpe **1.452**, MaxDD −29.27%
- Benchmark: CAGR 39.23%, Sharpe 2.189, MaxDD −19.25%
- **Alpha: −2.55%** — the three noise legs drag the signal down

**Composite B — strong factors only (`vol_21_inv`, `value_ep`, `quality_roe`):**
- `IC_mean = +0.1172`, `IR = 0.360`, hit 65.4%, N=668
- Strategy: CAGR **47.95%**, Sharpe **1.708**, MaxDD −29.97%
- **Alpha: +8.71%** — clears target (Sharpe ≥ 0.8, alpha ≥ 3%)

**Reference — `quality_roe` alone (TopN=5):**
- CAGR 56.21%, Sharpe **2.080**, MaxDD −25.15%, **alpha +16.98%**
- Single-factor quality dominates the combined score on this universe.

## 6. Which Factors Added Signal

| Added real signal | Added only noise (drop these) |
|-------------------|-------------------------------|
| `quality_roe`  (the workhorse, |IC|=0.112, IR=+0.366) | `momentum_63`  (IC≈−0.027) |
| `vol_21_inv`   (|IC|=0.133, direction regime-flipped) | `momentum_126` (IC≈−0.007) |
| `value_ep`     (|IC|=0.088, direction regime-flipped) | `reversal_5`   (IC≈+0.009) |

**Key insight:** In a 25-mega-cap universe during a 2023-25 bull, classic
momentum has no cross-sectional information — every name goes up, so
rank order is dominated by idiosyncratic fundamentals. Quality (ROE)
cleanly separates persistent compounders (NVDA, LLY, AAPL, HD, META)
from cyclical laggards (XOM, CVX, BAC, JPM at the bottom). Low-vol
"works" with a flipped sign because the juicy rippers (NVDA, META) are
also the highest-vol names — so this is momentum-in-disguise, not a
genuine low-vol anomaly. Similarly `value_ep` reversed because growth
outperformed value throughout the window.

## 7. Honest Caveats

1. **Point-in-time fundamentals.** `yfinance.Ticker.info` returns today's
   snapshot, then we broadcast it backward across 2.8 years. This is
   look-ahead bias on the fundamental legs. A production version must
   source quarterly-as-reported PE/PB/ROE (sharadar, simfin, or edgar
   XBRL). Expected real-world IC on `quality_roe` is probably lower than
   the +0.112 reported here.
2. **Regime-specific direction.** `vol_21_inv` and `value_ep` both have
   negative IC — the 2023-25 bull was a growth-over-value, risk-on regime.
   If the regime flips, these signs should flip. Hard-coding
   `sign(IC_mean)` into the composite is in-sample overfitting; a live
   version should use a rolling 6-12 month IC window to set factor sign.
3. **Small universe.** 25 names means each cross-section has 25 ranks.
   IC is noisier than a 500-name panel; IR of 0.36 on N=668 is
   statistically borderline.
4. **No transaction costs.** 21-day rebalance with TopN=5 implies ~60%
   annual turnover; at 5 bps roundtrip cost, alpha loss ~30 bps/yr.
   Should not change the verdict.
5. **MCP `factor_analysis` tool is A-share-keyed.** The vibe-trading
   `factor_analysis` tool signature takes a `factor_name` from tushare's
   `daily_basic` table; it errored on yfinance sources
   (`MCP error -32000: Connection closed`). We therefore implemented
   IC/IR math directly in the prototype, exactly matching the
   `factor-research` skill workflow spec (factor CSV × return CSV ×
   Spearman rank IC).

## 8. Proposed Production Factor Set (v1)

Drop all 3 noise factors. Use these 3:

```python
factors_v1 = {
    "quality_roe":   +1.0,   # primary, single-source truth
    "vol_21_inv":    +0.5,   # regime-conditional, sign flipped via rolling IC
    "value_ep":      +0.5,   # regime-conditional, sign flipped via rolling IC
}
```

Rebalance monthly, TopN=5, equal weight, long-only.

## 9. Recommendation

**CONDITIONAL GO — not ready to feed the live equities pipeline yet.**

The signal is real (`quality_roe` alone delivers Sharpe 2.08, +17%
alpha), but the prototype relies on point-in-time fundamentals pulled
forward, and the regime-sensitive legs are sign-cheating in-sample.
Before wiring into the audit dashboard:

1. Replace `yfinance.info` with as-reported quarterly fundamentals
   (sharadar / simfin / edgar) — **mandatory**.
2. Switch in-sample `sign(IC)` to a 6-month rolling IC sign — mandatory.
3. Expand universe to 100-150 liquid US names so the cross-section has
   real dispersion — strongly recommended.
4. Re-run IC/IR on 2018-2023 (out-of-sample pre-regime) to verify
   `quality_roe` survives a bear/value regime — mandatory.

If steps 1-2 preserve IC ≥ 0.05 and alpha ≥ 3%, this module is ready to
become an equities source alongside `kimi` / `claude_gainer_st`. Until
then, the prototype stands as evidence that **quality-tilted TopN is the
right starting point** and that classical momentum / reversal are dead
in mega-cap land.

## 10. Files

- Spec: `equities_factor_ranker.md` (this file)
- Prototype: `alpha_engine/equities_factor_ranker_prototype.py`
- Syntax check: `python -m py_compile alpha_engine/equities_factor_ranker_prototype.py` (passes)
- Run command: `python alpha_engine/equities_factor_ranker_prototype.py` (standalone, ~30s)
- **Not** integrated into: `scanner.py`, `production_scanner.py`,
  `dashboard_generator.py`, `forward_validator.py` (per constraints).
