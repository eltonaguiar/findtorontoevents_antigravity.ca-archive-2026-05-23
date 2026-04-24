# Continuous Improvement Report

Generated: 2026-04-24T22:59:58.486269+00:00

## Topline
- Open positions: 192
- Price coverage: 86.98%
- Open average PnL: 19.0475%
- Directional correctness: 52.69%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (42405.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (133.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (70699.0m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is a rehabilitation candidate (WR 14.29%, PF 99.99, Sharpe 6.481)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 4, 'LONG': 7})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_ZKUSDT_4h_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_BNBUSDT_15m_B_lightgbm. Bias new risk toward proven survivors.