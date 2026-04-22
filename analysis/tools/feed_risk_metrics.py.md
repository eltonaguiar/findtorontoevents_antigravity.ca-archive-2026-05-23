# Analysis: tools/feed_risk_metrics.py

## Summary of Changes
- **Banner gate logic overhauled** based on methodology sign-off (2026-04-22)
- **Net BCa** now drives the profitability gate instead of gross BCa
- **DSR p-value threshold relaxed** from ≤0.05 to ≤0.5 and reclassified as a soft/advisory signal
- **PBO gate made fail-closed** - fails when PBO is unavailable rather than silently passing
- **Regime decomposition gated** behind flag until Phase 1 stamping populates required fields
- **Gate formula clarified** in output to show exact logic being used

## Potential Impact
1. **More realistic performance filtering** - Using net BCa accounts for fees, showing what traders would actually experience
2. **Reduced false negatives** - Relaxed DSR threshold prevents valid strategies from being filtered out due to statistical noise
3. **Stronger statistical rigor** - Fail-closed PBO prevents banner rendering on insufficient evidence
4. **Cleaner UI presentation** - Regime decomposition hidden until data is available prevents misleading displays

## Recommendations
1. Verify all downstream systems consuming the banner_gate output understand the new structure
2. Monitor banner eligibility rates post-deployment to ensure reasonable filter thresholds
3. Ensure Phase 1 stamping process reliably populates fear_greed/btc_trend fields to enable regime decomposition
4. Consider adding monitoring for the regime_decomposition_gated_off flag to track data completeness