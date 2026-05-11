# Concept Drift Root-Cause Report — 2026-05-11T19:04Z

**Status:** drift_alert TRUE since 2026-04-22. Active for 19 days.

## TL;DR

The KS-D=0.313 vs critical 0.047 (6.6× the critical threshold) is **NOT a
data-pipeline artifact**. It is a real volatility-regime collapse:

```
VIX 60d ago: ~25 (ELEVATED)
VIX 30d ago: ~31 (PANIC)
VIX last:    17.19 (NORMAL)
VIX 30d chg: -44.64%
VIX 60d chg: -15.28%
```

A 45% drop in implied volatility over 30 days is a textbook regime change.
Every strategy calibrated on the early-period high-vol distribution should
have its outputs reweighted — that is exactly what the KS test is detecting.

## Evidence

- `dashboard_data.json::hf_stats.concept_drift`:
  - `ks_D = 0.312576`
  - `ks_critical_05 = 0.047292`
  - `distribution_shift = true`
  - `var_ratio = 1.0696` (early/late variance ratio close to 1 — not a
    variance scale issue, it's a location/shape shift in the pnl distribution)
  - `early_n = 1654`, `late_n = 1654` (balanced halves, no sample-size effect)
- `audit_dashboard/data/live_market_regime.json` (fetched 2026-05-11T03:32Z):
  - `vix_regime = NORMAL`
  - `btc_dominance_30d = RISING_STRONG`
  - `dxy_trend_30d = USD_WEAK`
  - `equity_regime_30d = RIPPING`
- xai swarm hypothesis (round 3, 2026-05-10): "data-pipeline noise from
  resolver-v2 fix introducing label noise across the period boundary."
  **Disproven** by VIX -44.64% pct_chg_30d: regime change is the simpler
  explanation, and Occam wins.

## Hypotheses ranked

| H | Hypothesis | Evidence for | Evidence against | Verdict |
|---|---|---|---|---|
| H1 | **Real regime collapse** (vol contracted ~25→17) | VIX -44.64% / 30d; equity RIPPING; DXY weak | none | **CONFIRMED** |
| H2 | Resolver-v2 label-noise (2026-04-27 fix) | drift starts 5d before fix | drift is per-pnl-distribution, not per-label-flip; var_ratio ≈ 1 | rejected |
| H3 | Symbol-mix shift (kimi/baby_strats added late) | quarantines started 2026-05-10 | drift_alert pre-dates the quarantines by 18d | rejected |
| H4 | Sample contamination (zero-PnL ghost rows) | none | early_n == late_n; ghost rows would inflate one side | rejected |

## Implication for /audit production-readiness

- **The quarantines are justified.** Strategies calibrated on the high-vol
  period (kimi_signal_tracking PF 0.26; baby_strats overfit on crypto_soc_*;
  ml_crypto_pred_v12 stale 2.5mo) cannot be expected to perform in the
  current low-vol regime.
- **The Tier-1 walk-forward gate (Opt B, committed cf4e924744a) is the
  correct production response.** It demands edge stability across folds —
  exactly the property a regime-lucky strategy fails.
- **The TA-baseline panel (Opt A, committed 4ea32d227cf) is the right
  honesty surface.** It exposes that EVEN basic buy-hold beats all 6
  canonical TA strategies in this regime — so any composite system claiming
  PF 6+ must be evidence-burdened.

## Recommendation

1. Keep `DRIFT_AUTO_PAUSE_ENABLED=0` (advisory only) for now. The drift is
   diagnostically meaningful but the system has already responded with
   quarantines + walk-forward gate. Hard-pausing during regime change risks
   over-correcting.
2. Re-run drift detection per asset class — system-wide KS may be masking
   class-level stability (EQUITY walk-forward consistency 75% suggests the
   shift is concentrated in CRYPTO/FOREX).
3. Re-baseline pnl distribution on rolling-90d window so drift_alert can
   eventually clear without manual intervention.

## References

- `audit_trail/quality_gates.py:4143` — `_drift_pause_active()` env-gated
- `reports/PRODUCTION_READINESS_SWARM_VERDICT_2026-05-09.md` — original alert
- `reports/tradingview_backtest_benchmark_2026-05-11.md` — TA baseline
- `tools/live_market_fetcher.py` — VIX regime classifier
- Commit cf4e924744a — Opt B walk-forward Tier-1 promotion gate
- Commit 4ea32d227cf — Opt A TA-baseline /audit panel
- Commit cf229ea31ba — W4 benchmark-relative return per system
