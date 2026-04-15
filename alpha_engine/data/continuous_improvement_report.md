# Continuous Improvement Report

Generated: 2026-04-15T06:09:16.452229+00:00

## Topline
- Open positions: 56
- Price coverage: 100.0%
- Open average PnL: 49.8771%
- Directional correctness: 55.36%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (28435.2m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (122.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (56728.3m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)