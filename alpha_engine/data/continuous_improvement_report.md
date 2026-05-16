# Continuous Improvement Report

Generated: 2026-05-16T20:59:23.407878+00:00

## Topline
- Open positions: 91
- Price coverage: 78.02%
- Open average PnL: 155.936%
- Directional correctness: 69.01%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (58.3% vs 77.3%)
- [HIGH] PEER_STALE: alpha_engine data is stale (73965.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1357.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (102258.4m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 78.0%
- [HIGH] STRATEGY_DECAY: ml_enhanced_AAVEUSDT is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on DOTUSDT ({'SHORT': 3, 'LONG': 1})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_ml_enhanced_AAVEUSDT_to_mutation_or_inverse: ml_enhanced_AAVEUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_cta_commodity_momentum_term_to_mutation_or_inverse: cta_commodity_momentum_term is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)