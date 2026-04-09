# Continuous Improvement Report

Generated: 2026-04-09T11:01:41.138174+00:00

## Topline
- Open positions: 64
- Price coverage: 100.0%
- Open average PnL: 25.1625%
- Directional correctness: 50.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (20087.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (93.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (48380.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on SOLUSDT ({'LONG': 2, 'SHORT': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)