# Continuous Improvement Report

Generated: 2026-04-24T19:04:49.830517+00:00

## Topline
- Open positions: 242
- Price coverage: 88.84%
- Open average PnL: 34.4286%
- Directional correctness: 62.33%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (64.5% vs 75.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (42170.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (102.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (70463.9m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is a rehabilitation candidate (WR 14.29%, PF 99.99, Sharpe 6.481)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 5, 'LONG': 11})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_ml_enhanced_ZKUSDT_4h_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_BNBUSDT_15m_B_lightgbm. Bias new risk toward proven survivors.