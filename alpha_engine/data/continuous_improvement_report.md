# Continuous Improvement Report

Generated: 2026-04-04T20:39:24.811377+00:00

## Topline
- Open positions: 79
- Price coverage: 96.2%
- Open average PnL: 8.7646%
- Directional correctness: 50.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (66.7% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (13465.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (51.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (41758.5m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)