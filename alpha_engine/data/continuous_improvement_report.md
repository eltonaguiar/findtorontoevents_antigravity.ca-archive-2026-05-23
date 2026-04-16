# Continuous Improvement Report

Generated: 2026-04-16T10:26:34.247251+00:00

## Topline
- Open positions: 106
- Price coverage: 93.4%
- Open average PnL: 20.9007%
- Directional correctness: 60.61%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (55.2% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (30132.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (56.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (58425.6m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)