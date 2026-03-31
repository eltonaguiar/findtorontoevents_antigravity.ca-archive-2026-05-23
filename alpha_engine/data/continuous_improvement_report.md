# Continuous Improvement Report

Generated: 2026-03-31T10:29:58.126672+00:00

## Topline
- Open positions: 75
- Price coverage: 76.0%
- Open average PnL: -349.5258%
- Directional correctness: 40.68%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (7095.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1143.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (35389.0m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 76.0%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)