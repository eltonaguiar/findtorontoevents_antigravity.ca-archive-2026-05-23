# Continuous Improvement Report

Generated: 2026-04-01T16:29:39.032207+00:00

## Topline
- Open positions: 67
- Price coverage: 100.0%
- Open average PnL: 62.9366%
- Directional correctness: 74.63%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (8895.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1558.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (37188.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 3, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)