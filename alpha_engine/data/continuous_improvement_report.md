# Continuous Improvement Report

Generated: 2026-04-20T23:00:42.096433+00:00

## Topline
- Open positions: 185
- Price coverage: 92.43%
- Open average PnL: 3.8248%
- Directional correctness: 44.44%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (36646.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (163.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (64939.7m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is a rehabilitation candidate (WR 14.29%, PF 0.008, Sharpe -27.796)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'SHORT': 4, 'LONG': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_ZKUSDT_4h_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_myfxbook_retail_contrarian_to_mutation_or_inverse: myfxbook_retail_contrarian is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_INJUSDT_1d_B_lightgbm, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_DYDXUSDT_15m_D_ensemble_stack. Bias new risk toward proven survivors.