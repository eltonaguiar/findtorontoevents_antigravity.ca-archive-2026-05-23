# Continuous Improvement Report

Generated: 2026-04-04T03:33:36.521316+00:00

## Topline
- Open positions: 95
- Price coverage: 94.74%
- Open average PnL: 6.6093%
- Directional correctness: 47.78%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (60.0% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (12439.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (40732.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are fx_smart_carry_trade_momentum. Bias new risk toward proven survivors.