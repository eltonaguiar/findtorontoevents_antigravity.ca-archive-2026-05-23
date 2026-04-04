# Continuous Improvement Report

Generated: 2026-04-04T00:16:19.020092+00:00

## Topline
- Open positions: 138
- Price coverage: 75.36%
- Open average PnL: -7.9962%
- Directional correctness: 51.92%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (12242.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (2086.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (40535.4m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 75.4%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)