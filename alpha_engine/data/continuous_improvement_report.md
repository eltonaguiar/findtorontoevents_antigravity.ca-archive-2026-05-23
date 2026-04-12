# Continuous Improvement Report

Generated: 2026-04-12T12:49:38.112823+00:00

## Topline
- Open positions: 50
- Price coverage: 100.0%
- Open average PnL: 40.7857%
- Directional correctness: 58.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (24515.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (212.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (52808.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 2, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)