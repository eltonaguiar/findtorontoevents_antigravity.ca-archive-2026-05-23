# Continuous Improvement Report

Generated: 2026-04-14T18:37:58.055520+00:00

## Topline
- Open positions: 50
- Price coverage: 96.0%
- Open average PnL: 53.2194%
- Directional correctness: 72.92%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (70.4% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (27743.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (547.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (56037.0m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 2, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)