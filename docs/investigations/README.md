# Strategy Investigations Index

This directory holds per-strategy investigation notes opened under
`docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` and
`docs/MUTATION_THREE_AXIS_PROTOCOL.md`.

**Rule:** an entry here is **not** a demotion. No strategy listed below is in
`BLOCKED_SOURCE_SYSTEMS`. Listing here means rehabilitation steps are required
before any hard block decision.

## 2026-04-10 batch (4-agent parallel critique)

| # | Strategy | Status | Headline evidence |
|---|----------|--------|-------------------|
| 1 | [quan_engine_scalp](2026-04-10_quan_engine_scalp.md) | UNDER_INVESTIGATION | 28.5% WR / n=2914 / PF 0.38 / Sharpe -6.24 / -$1.02M paper PnL / 10 open |
| 2 | [ml_enhanced_TRXUSDT_1d_B_lightgbm](2026-04-10_ml_enhanced_TRXUSDT_1d_B_lightgbm.md) | UNDER_INVESTIGATION | 0.0% WR / n=16 / avg -78.7% / 15 open |
| 3 | [drawdown_recovery_rsi](2026-04-10_drawdown_recovery_rsi.md) (base only) | UNDER_INVESTIGATION | BT 100% → Fwd 16.7% (drift -83pp) |
| 4 | [ig_contrarian_sentiment](2026-04-10_ig_contrarian_sentiment.md) (forex) | UNDER_INVESTIGATION | Fwd 0.6% / n=176 at_raw / 2,074 open |
| 5 | [smart_money_consensus](2026-04-10_smart_money_consensus.md) (equity) | UNDER_INVESTIGATION | Fwd 0.0% / n=3,250 |
| 6 | [connors_rsi2](2026-04-10_connors_rsi2.md) (equity/penny) | UNDER_INVESTIGATION | Fwd 0.0% / n=2,095 |
| 7 | [cta_golden_cross_200](2026-04-10_cta_golden_cross_200.md) (equity) | UNDER_INVESTIGATION | Fwd 0.0% / n=99 / 266 open |
| 8 | [kimi_signal_tracking](2026-04-10_kimi_signal_tracking.md) *(source_system, not strategy)* | UNDER_INVESTIGATION | 336 rows/24h with empty strategy field, 3.0% WR, -8.35% avg |

## Next step (all entries)

See `_EXPORT_SQL.md` in this directory for the copy-pasteable SQL needed to
start Step 0 of the three-axis autopsy for each strategy.

## Process recap

1. Export closed-trade CSV per `_EXPORT_SQL.md`.
2. Run `python tools/mutation_analysis.py --csv closed_picks.csv` per
   `docs/MUTATION_THREE_AXIS_PROTOCOL.md`.
3. Update the relevant investigation document with axis findings.
4. Only after rehab failure is documented can `BLOCKED_SOURCE_SYSTEMS` be
   touched (see `audit_trail/quality_gates.py` and
   `audit_dashboard/template.html` sync rule).
