# Continuous Improvement Report

Generated: 2026-03-26T07:24:12.023680+00:00

## Topline
- Open positions: 60
- Price coverage: 96.67%
- Open average PnL: -12.0748%
- Directional correctness: 50.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (129.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (2469.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (28003.2m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 4, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)