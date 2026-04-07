# Continuous Improvement Report

Generated: 2026-04-07T11:02:05.571316+00:00

## Topline
- Open positions: 149
- Price coverage: 83.89%
- Open average PnL: -10.9953%
- Directional correctness: 49.6%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (17208.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (155.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (45501.1m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 7, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)