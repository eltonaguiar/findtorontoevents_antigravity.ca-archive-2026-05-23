# Continuous Improvement Report

Generated: 2026-04-16T09:32:13.337443+00:00

## Topline
- Open positions: 98
- Price coverage: 96.94%
- Open average PnL: 36.097%
- Directional correctness: 60.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (70.0% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (30078.2m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (121.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (58371.3m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)