# Continuous Improvement Report

Generated: 2026-04-03T12:24:48.253350+00:00

## Topline
- Open positions: 67
- Price coverage: 74.63%
- Open average PnL: 23.1797%
- Directional correctness: 62.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (61.9% vs 77.8%)
- [HIGH] PEER_STALE: alpha_engine data is stale (11530.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1375.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (39823.8m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 74.6%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 3, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)