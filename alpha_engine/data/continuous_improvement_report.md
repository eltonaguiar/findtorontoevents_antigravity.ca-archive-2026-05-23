# Continuous Improvement Report

Generated: 2026-04-02T04:53:23.785917+00:00

## Topline
- Open positions: 99
- Price coverage: 54.55%
- Open average PnL: 18.0982%
- Directional correctness: 50.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (9639.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (400.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (37932.4m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 54.5%
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 20.0%, PF 99.99, Sharpe 7.937)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 3, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)