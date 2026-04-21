## Fix: Asset-class quality hardening + Hyro recovery edge guard

### What was broken
- Non-crypto picks could pass quality checks even when recent 24h asset-class performance was degraded (PF < 1), allowing weak asset-class flow to continue.
- Hyro filtering used static trust/score thresholds, so it did not tighten requirements when recent crypto performance degraded.

### What changed
- Added a dynamic non-crypto asset-class health gate in `multi_asset/scanner.py`:
  - Reads `audit_dashboard/data/hourly_asset_class_24h_report.json` (`by_asset_class_24h`).
  - Rejects non-crypto signals when class sample size is meaningful and:
    - PF < 0.8 and WR < 40% (`asset_class_24h_degraded`), or
    - PF < 1.0 (`asset_class_24h_pf_below_1`).
- Added dynamic Hyro edge thresholds in `tools/hyro_filter_from_dashboard.py`:
  - Derives crypto health from dashboard `performance.by_asset_class.crypto`.
  - Switches to a `recovery` profile when crypto sample is sufficient and PF/WR drops.
  - Recovery profile tightens compound edge gates:
    - LONG: trust >= 4, score >= 60
    - SHORT: trust >= 6, score >= 70

### Verification
- `python3 -m pytest tests/test_multi_asset_signal_quality_gate.py tests/test_hyro_filter_integration.py tests/test_hyrotrader_log_trade.py tests/test_adaptive_tp_sl_asset_class.py -q`
  - Result: `20 passed`
- `python3 -m pytest tests/test_risk_policy_loader.py tests/test_validation_gate.py tests/test_conviction_stack.py -q`
  - Result: `64 passed`
