# Continuous Improvement Report

Generated: 2026-03-25T19:07:37.207298+00:00

## Topline
- Open positions: 69
- Price coverage: 97.1%
- Open average PnL: 54.3534%
- Directional correctness: 73.13%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (65.2% vs 80.0%)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1733.1m old)
- [HIGH] PEER_STALE: paper_trading data is stale (27266.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 4, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_BNBUSDT_15m_B_lightgbm. Bias new risk toward proven survivors.