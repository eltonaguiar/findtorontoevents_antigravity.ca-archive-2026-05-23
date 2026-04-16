# Continuous Improvement Report

Generated: 2026-04-16T15:21:32.892978+00:00

## Topline
- Open positions: 248
- Price coverage: 84.27%
- Open average PnL: 42.6167%
- Directional correctness: 63.64%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (50.0% vs 79.2%)
- [HIGH] PEER_STALE: alpha_engine data is stale (30427.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (46.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (58720.6m old)
- [HIGH] STRATEGY_DECAY: quan_engine_scalp is a rehabilitation candidate (WR 28.78%, PF 0.39, Sharpe -6.015)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on RENDERUSDT ({'LONG': 7, 'SHORT': 8})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_quan_engine_scalp_to_mutation_or_inverse: quan_engine_scalp is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)