# Continuous Improvement Report

Generated: 2026-04-17T19:03:21.343767+00:00

## Topline
- Open positions: 180
- Price coverage: 84.44%
- Open average PnL: 5.364%
- Directional correctness: 47.37%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (32089.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (103.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (60382.4m old)
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 22.22%, PF 1.113, Sharpe 0.596)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_TRXUSDT_to_mutation_or_inverse: ml_enhanced_TRXUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_TRXUSDT_4h_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_TRXUSDT_4h_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)