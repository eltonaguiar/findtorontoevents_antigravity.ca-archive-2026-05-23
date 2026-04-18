# Continuous Improvement Report

Generated: 2026-04-18T09:17:58.779517+00:00

## Topline
- Open positions: 88
- Price coverage: 98.86%
- Open average PnL: -9.3023%
- Directional correctness: 28.74%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (32943.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (169.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (61237.0m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on SOLUSDT ({'LONG': 2, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)