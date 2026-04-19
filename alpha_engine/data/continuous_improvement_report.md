# Continuous Improvement Report

Generated: 2026-04-19T17:02:48.753151+00:00

## Topline
- Open positions: 244
- Price coverage: 89.34%
- Open average PnL: -2.96%
- Directional correctness: 39.45%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (34848.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (76.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (63141.9m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_TRXUSDT_1d_B_lightgbm is a rehabilitation candidate (WR 8.33%, PF 0.003, Sharpe -50.882)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 12, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_TRXUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_TRXUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_JTOUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_JTOUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_APEUSDT_1d_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_APEUSDT_1d_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_INJUSDT_1d_B_lightgbm, ml_enhanced_BNBUSDT_15m_B_lightgbm. Bias new risk toward proven survivors.