# Continuous Improvement Report

Generated: 2026-04-21T17:05:02.323441+00:00

## Topline
- Open positions: 189
- Price coverage: 93.12%
- Open average PnL: 15.497%
- Directional correctness: 51.7%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (44.9% vs 90.9%)
- [HIGH] PEER_STALE: alpha_engine data is stale (37731.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (66024.1m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_TRXUSDT_1d_B_lightgbm is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -78.123)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on RENDERUSDT ({'LONG': 7, 'SHORT': 6})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_ml_enhanced_TRXUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_TRXUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_JTOUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_JTOUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_HBARUSDT_1d_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_HBARUSDT_1d_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_INJUSDT_1d_B_lightgbm, ml_enhanced_STRKUSDT_15m_D_ensemble_stack, futures_momentum. Bias new risk toward proven survivors.