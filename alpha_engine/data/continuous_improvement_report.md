# Continuous Improvement Report

Generated: 2026-04-02T10:32:59.589495+00:00

## Topline
- Open positions: 229
- Price coverage: 78.17%
- Open average PnL: 8.7276%
- Directional correctness: 41.34%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (9979.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (183.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (38272.0m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 78.2%
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 20.0%, PF 99.99, Sharpe 7.937)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 11, 'SHORT': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)