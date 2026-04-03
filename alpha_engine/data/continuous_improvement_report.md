# Continuous Improvement Report

Generated: 2026-04-03T04:53:29.499985+00:00

## Topline
- Open positions: 70
- Price coverage: 74.29%
- Open average PnL: 18.0998%
- Directional correctness: 50.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (11079.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (924.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (39372.5m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 74.3%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)