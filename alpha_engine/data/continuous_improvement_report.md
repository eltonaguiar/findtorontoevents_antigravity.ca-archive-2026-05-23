# Continuous Improvement Report

Generated: 2026-04-24T21:01:28.688913+00:00

## Topline
- Open positions: 153
- Price coverage: 83.66%
- Open average PnL: 36.4755%
- Directional correctness: 63.28%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (71.0% vs 83.3%)
- [HIGH] PEER_STALE: alpha_engine data is stale (42287.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (99.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (70580.5m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 4, 'LONG': 6})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)