# Continuous Improvement Report

Generated: 2026-04-11T16:55:01.394586+00:00

## Topline
- Open positions: 87
- Price coverage: 73.56%
- Open average PnL: 21.9976%
- Directional correctness: 45.31%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (23321.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (342.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (51614.1m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 73.6%
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 0.0%, PF 99.99, Sharpe 0.0)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)