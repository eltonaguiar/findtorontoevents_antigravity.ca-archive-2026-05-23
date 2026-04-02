# Continuous Improvement Report

Generated: 2026-04-02T06:38:33.660648+00:00

## Topline
- Open positions: 102
- Price coverage: 55.88%
- Open average PnL: 16.9648%
- Directional correctness: 49.12%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (9744.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (505.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (38037.6m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 55.9%
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 20.0%, PF 99.99, Sharpe 7.937)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 3, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)