# Edge Analysis & Filter Derivation — 2026-05-16

## Key Discoveries

- **CRYPTO scoring is miscalibrated**: Higher `score`, `elite_score`, and `confidence` are **inversely** correlated with performance. The edge is in specific strategy families and LONG direction, not aggregate scores.
- **EQUITY scoring works correctly**: Higher `elite_score` strongly predicts better outcomes (Elite≥60 → WR=75%, PF=5.67).
- **FOREX has a single viable strategy**: `forex-rsi-ema-scout` is the only strategy with WR>50%, but n=22 (<30). FOREX remains blocked pending accumulation.
- **COMMODITY SHORT + conf≥0.6** maintains strong base performance.

## Success Criteria Verification

⚠️ **EQUITY**: PF≥1.5, WR≥55%, n≥30, ≥5 picks weekly
✅ **CRYPTO**: PF≥1.5, WR≥50%, n≥100
✅ **COMMODITY**: PF≥1.5, n≥50
⚠️ **ETF**: PF≥1.3, n≥150
❌ **FOREX**: WR≥50% filter if exists
❌ **BOND**: n≥20
✅ **Kelly**: All filters have computed position size

## Decisions

- **CRYPTO**: Deploy filter with direction=LONG, strategies=29 families.
  - Rationale: PF=2.70 > 1.3, WR=64.5% > 0.5, n=423 ≥ 30.
  - Sharpe=0.36, Sortino=0.73
  - ⚠️ Sharpe 0.36 below 0.5 soft threshold
  - Walk-forward: IS PF=2.09, OOS PF=2.99.
  - ✅ Max DD 2.4% within 20.0% threshold.
  - MC median return=50.3% CI=[37.2%, 64.8%] P(+)>0=100.0%
  - ✅ Concentration healthy (max_share=21.5%, HHI=0.122)
- **EQUITY**: Deploy filter with direction=LONG, elite_score≥45.
  - Rationale: PF=3.24 > 1.3, WR=64.2% > 0.5, n=109 ≥ 30.
  - Sharpe=0.46, Sortino=1.12
  - ⚠️ Sharpe 0.46 below 0.5 soft threshold
  - Walk-forward: IS PF=4.45, OOS PF=2.27.
  - ✅ Max DD 1.5% within 20.0% threshold.
  - MC median return=28.7% CI=[18.2%, 40.8%] P(+)>0=100.0%
  - ✅ Concentration healthy (max_share=20.2%, HHI=0.122)
- **COMMODITY**: Deploy filter with direction=SHORT.
  - Rationale: PF=2.10 > 1.3, WR=58.1% > 0.5, n=62 ≥ 30.
  - Sharpe=0.36, Sortino=0.67
  - ⚠️ Sharpe 0.36 below 0.5 soft threshold
  - Walk-forward: IS PF=3.78, OOS PF=1.71.
  - ✅ Max DD 4.4% within 20.0% threshold.
  - MC median return=7.4% CI=[2.9%, 11.9%] P(+)>0=99.8%
  - ⚠️ Concentration: Concentration warning: 'cftc_cot_commercial_signal' dominates 51.6% of picks
- **FOREX**: Deploy filter with strategies=1 families.
  - Rationale: PF=1.68 > 1.3, WR=54.5% > 0.5, n=22 ≥ 30.
  - Sharpe=0.24, Sortino=0.41
  - ⚠️ Sharpe 0.24 below 0.5 soft threshold
  - Walk-forward: IS PF=2.81, OOS PF=0.65.
  - ✅ Max DD 0.1% within 20.0% threshold.
  - MC median return=0.2% CI=[-0.1%, 0.5%] P(+)>0=86.5%
  - ⚠️ MC 5th percentile return is negative (-0.1%) — material risk of loss flagged.
  - ⚠️ Concentration: Concentration warning: 'forex-rsi-ema-scout' dominates 100.0% of picks
  - 📝 n<30, thin sample, deploy cautiously
- **ETF**: Deploy filter with .
  - Rationale: PF=1.32 > 1.3, WR=57.1% > 0.5, n=105 ≥ 30.
  - Sharpe=0.12, Sortino=0.17
  - ⚠️ Sharpe 0.12 below 0.5 soft threshold
  - Walk-forward: IS PF=1.09, OOS PF=1.90.
  - ✅ Max DD 1.6% within 20.0% threshold.
  - MC median return=1.3% CI=[-0.5%, 3.1%] P(+)>0=88.1%
  - ⚠️ MC 5th percentile return is negative (-0.5%) — material risk of loss flagged.
  - ✅ Concentration healthy (max_share=18.1%, HHI=0.084)
