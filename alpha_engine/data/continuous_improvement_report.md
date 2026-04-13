# Continuous Improvement Report

Generated: 2026-04-13T07:27:42.969486+00:00

## Topline
- Open positions: 211
- Price coverage: 76.3%
- Open average PnL: 4.7045%
- Directional correctness: 43.48%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (25633.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (45.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (53926.8m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 76.3%
- [HIGH] STRATEGY_DECAY: ml_enhanced_POLUSDT_1d_B_lightgbm is a rehabilitation candidate (WR 23.08%, PF 0.086, Sharpe -16.242)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'SHORT': 6, 'LONG': 6})
- [MEDIUM] REGIME_SHIFT: Regime changed BEARISH -> CHOPPY

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_POLUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_POLUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_JTOUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_JTOUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_HBARUSDT_1d_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_HBARUSDT_1d_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_TONUSDT_4h_D_ensemble_stack. Bias new risk toward proven survivors.