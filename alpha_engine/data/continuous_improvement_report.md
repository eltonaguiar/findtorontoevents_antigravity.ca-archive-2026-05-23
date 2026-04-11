# Continuous Improvement Report

Generated: 2026-04-11T10:57:01.523466+00:00

## Topline
- Open positions: 126
- Price coverage: 79.37%
- Open average PnL: 74.2912%
- Directional correctness: 45.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (22963.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (72.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (51256.1m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 79.4%
- [HIGH] STRATEGY_DECAY: ml_enhanced_HBARUSDT_1d_D_ensemble_stack is a rehabilitation candidate (WR 28.57%, PF 0.127, Sharpe -11.88)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'SHORT': 4, 'LONG': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_HBARUSDT_1d_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_HBARUSDT_1d_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_INJUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_INJUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_RENDERUSDT_1h_D_ensemble_stack. Bias new risk toward proven survivors.