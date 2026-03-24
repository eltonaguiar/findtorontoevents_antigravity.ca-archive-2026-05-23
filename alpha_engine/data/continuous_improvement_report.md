# Continuous Improvement Report

Generated: 2026-03-24T07:05:52.520913+00:00

## Topline
- Open positions: 77
- Price coverage: 90.91%
- Open average PnL: 25.4124%
- Directional correctness: 58.57%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (59.2% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (112.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (217.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (25104.9m old)
- [HIGH] REALIZED_WIN_RATE_BREACH: Alpha engine realized win rate is 42.0%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 4, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are binance_smart_money. Bias new risk toward proven survivors.