# Continuous Improvement Report

Generated: 2026-04-25T01:13:13.466299+00:00

## Topline
- Open positions: 141
- Price coverage: 82.98%
- Open average PnL: 26.475%
- Directional correctness: 65.81%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (42539.2m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (141.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (70832.3m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 4, 'LONG': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)