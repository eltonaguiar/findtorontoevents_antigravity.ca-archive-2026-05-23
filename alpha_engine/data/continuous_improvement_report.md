# Continuous Improvement Report

Generated: 2026-04-03T18:20:54.529276+00:00

## Topline
- Open positions: 83
- Price coverage: 62.65%
- Open average PnL: 27.0356%
- Directional correctness: 65.38%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (11886.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1731.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (40179.9m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 62.6%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on SOLUSDT ({'LONG': 1, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)