# Continuous Improvement Report

Generated: 2026-05-20T04:01:44.075591+00:00

## Topline
- Open positions: 145
- Price coverage: 75.17%
- Open average PnL: 95.2191%
- Directional correctness: 66.06%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (65.0% vs 76.6%)
- [HIGH] PEER_STALE: alpha_engine data is stale (78707.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (61.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (107000.8m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 75.2%
- [HIGH] STRATEGY_DECAY: bond_mean_reversion is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'SHORT': 6, 'LONG': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_bond_mean_reversion_to_mutation_or_inverse: bond_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_TRXUSDT_to_mutation_or_inverse: ml_enhanced_TRXUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_ETHUSDT_to_mutation_or_inverse: ml_enhanced_ETHUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)