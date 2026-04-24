# Continuous Improvement Report

Generated: 2026-04-24T05:36:54.007937+00:00

## Topline
- Open positions: 211
- Price coverage: 92.89%
- Open average PnL: 30.8553%
- Directional correctness: 60.71%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (53.3% vs 71.8%)
- [HIGH] PEER_STALE: alpha_engine data is stale (41362.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (73.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (69655.9m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is a rehabilitation candidate (WR 14.29%, PF 99.99, Sharpe 6.481)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 5, 'LONG': 10})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_ml_enhanced_ZKUSDT_4h_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_BNBUSDT_15m_B_lightgbm. Bias new risk toward proven survivors.