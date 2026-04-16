# Continuous Improvement Report

Generated: 2026-04-16T07:07:45.450794+00:00

## Topline
- Open positions: 108
- Price coverage: 97.22%
- Open average PnL: 39.2095%
- Directional correctness: 60.95%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (29933.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (80.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (58226.8m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)