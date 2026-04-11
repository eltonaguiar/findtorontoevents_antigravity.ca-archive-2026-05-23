# Continuous Improvement Report

Generated: 2026-04-11T05:16:19.398625+00:00

## Topline
- Open positions: 131
- Price coverage: 81.68%
- Open average PnL: 10.5894%
- Directional correctness: 44.86%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (22622.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (79.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (50915.4m old)
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 0.0%, PF 99.99, Sharpe 0.0)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 4, 'LONG': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)