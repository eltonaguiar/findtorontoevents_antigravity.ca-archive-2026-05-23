# Continuous Improvement Report

Generated: 2026-04-14T21:00:45.143462+00:00

## Topline
- Open positions: 115
- Price coverage: 67.83%
- Open average PnL: 6.4716%
- Directional correctness: 58.97%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (74.1% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (27886.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (690.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (56179.8m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 67.8%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 4, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)