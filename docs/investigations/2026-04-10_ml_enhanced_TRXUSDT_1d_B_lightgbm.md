# Investigation: ml_enhanced_TRXUSDT_1d_B_lightgbm

**Opened:** 2026-04-10
**Audit source:** 4-agent parallel critique 2026-04-10
**Status:** UNDER_INVESTIGATION (do not add to BLOCKED_SOURCE_SYSTEMS yet)

## Evidence

- Forward WR: 0.0% (n=16)
- Backtest WR: NONE recorded in audit row
- Drift: n/a
- Avg PnL: -78.7%
- Sharpe: n/a (zero winners)
- Currently open picks: 15
- Source system: ml_enhanced (LightGBM trained on TRXUSDT 1d, variant B)
- Asset class: crypto

A single-symbol single-timeframe single-model entry. 0/16 closed is a hard signal the model has inverted label polarity or is picking catastrophic entries.

## Required investigation steps (per STRATEGY_INVESTIGATION_BEFORE_KILL.md)

- [ ] Export closed trades to CSV: `SELECT * FROM trading_picks WHERE strategy='ml_enhanced_TRXUSDT_1d_B_lightgbm' AND status IN ('WON','LOST','CLOSED') ORDER BY closed_at DESC`
- [ ] Run `python tools/mutation_analysis.py --csv closed_picks.csv`
- [ ] Symbol rotation: NOT APPLICABLE — model is hardcoded to TRXUSDT 1d. Instead, compare to variant A / variant C of same ml_enhanced family.
- [ ] Check inverse (0/16 with -78.7% avg is the strongest possible inverse signal in the audit)
- [ ] Check regime conditioning — is the TRXUSDT 1d chart in a regime the model was not trained on?
- [ ] Check source-system split — are other ml_enhanced_*_lightgbm variants also failing, or only variant B on TRX?
- [ ] Retrieve the training backtest report for this exact artifact — if BT WR was >50% and forward is 0%, that's a data-leak / label-leak smoking gun.

## Proposed mitigation (not executed)

- Option A: add to BLOCKED_SOURCE_SYSTEMS — narrow and justified (single artifact, not the family)
- Option B: symbol filter — n/a (single symbol)
- Option C: inverse strategy — very strong candidate given 0/16, but sample is only 16 so validate with walk-forward before promoting
- Option D: regime gate — check if failure concentrates in one market condition

## Open picks audit

15 open picks — nearly equal to the 16 closed. This is a live compounding bleed.

```sql
SELECT symbol, direction, entry_price, opened_at
FROM trading_picks
WHERE strategy='ml_enhanced_TRXUSDT_1d_B_lightgbm' AND status='OPEN'
ORDER BY opened_at DESC;
```

Close proposal: do NOT execute closes pre-investigation, but flag as top-priority open-pick review. Note: 15 open / 16 closed implies the generator is still firing at forward-sample cadence while producing 0% WR.

## Notes

- 0/16 is the canonical "label flipped" signature. A one-line fix in the inference pipeline may recover it.
- Compare to sister ml_enhanced_TRXUSDT_1d_A and _C LightGBM artifacts before blocking the family.
- Check if this artifact's feature vectors contain any null features (see `project_ml_null_features_crisis.md` in memory).
