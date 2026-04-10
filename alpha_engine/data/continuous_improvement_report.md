# Continuous Improvement Report

Generated: 2026-04-10T18:57:34.709197+00:00

## Topline
- Open positions: 69
- Price coverage: 97.1%
- Open average PnL: 29.4641%
- Directional correctness: 50.75%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (22003.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (158.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (50296.6m old)
- [HIGH] STRATEGY_DECAY: quan_engine_scalp is a rehabilitation candidate (WR 28.48%, PF 0.375, Sharpe -6.241)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on SOLUSDT ({'LONG': 1, 'SHORT': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_quan_engine_scalp_to_mutation_or_inverse: quan_engine_scalp is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_quan_engine_swing_to_mutation_or_inverse: quan_engine_swing is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)