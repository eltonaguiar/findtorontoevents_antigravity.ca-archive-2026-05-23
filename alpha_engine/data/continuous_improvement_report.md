# Continuous Improvement Report

Generated: 2026-04-21T08:03:34.565376+00:00

## Topline
- Open positions: 79
- Price coverage: 98.73%
- Open average PnL: 39.804%
- Directional correctness: 69.23%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (37189.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (166.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (65482.6m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)