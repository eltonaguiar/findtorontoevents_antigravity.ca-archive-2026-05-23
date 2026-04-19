# Continuous Improvement Report

Generated: 2026-04-19T04:07:36.455689+00:00

## Topline
- Open positions: 237
- Price coverage: 84.39%
- Open average PnL: 12.4717%
- Directional correctness: 50.0%
- Regime: BEARISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (34073.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (158.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (62366.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 8, 'SHORT': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)