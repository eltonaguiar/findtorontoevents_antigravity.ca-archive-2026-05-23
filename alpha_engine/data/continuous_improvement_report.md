# Continuous Improvement Report

Generated: 2026-04-21T13:05:04.511294+00:00

## Topline
- Open positions: 183
- Price coverage: 87.98%
- Open average PnL: 22.7567%
- Directional correctness: 54.04%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (37491.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (97.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (65784.1m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_FETUSDT_1d_B_lightgbm is a rehabilitation candidate (WR 23.08%, PF 0.235, Sharpe -9.053)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_FETUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_FETUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)