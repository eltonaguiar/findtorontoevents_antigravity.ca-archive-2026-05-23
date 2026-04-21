# Continuous Improvement Report

Generated: 2026-04-21T14:52:05.274666+00:00

## Topline
- Open positions: 117
- Price coverage: 97.44%
- Open average PnL: 28.7044%
- Directional correctness: 54.39%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (37598.1m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (81.1m old)
- [HIGH] PEER_STALE: paper_trading data is stale (65891.1m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)