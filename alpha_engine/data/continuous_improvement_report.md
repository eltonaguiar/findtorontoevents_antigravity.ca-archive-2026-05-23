# Continuous Improvement Report

Generated: 2026-04-16T05:34:48.567033+00:00

## Topline
- Open positions: 213
- Price coverage: 89.2%
- Open average PnL: 21.115%
- Directional correctness: 61.58%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (29840.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (72.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (58133.8m old)
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -16.071)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 5, 'LONG': 10})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)