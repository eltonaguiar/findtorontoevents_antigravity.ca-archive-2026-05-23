# Continuous Improvement Report

Generated: 2026-04-25T05:26:19.468422+00:00

## Topline
- Open positions: 161
- Price coverage: 88.2%
- Open average PnL: 15.1578%
- Directional correctness: 57.75%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (42792.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (146.1m old)
- [HIGH] PEER_STALE: paper_trading data is stale (71085.4m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_HBARUSDT_1d_D_ensemble_stack is a rehabilitation candidate (WR 38.46%, PF 0.212, Sharpe -8.721)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_HBARUSDT_1d_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_HBARUSDT_1d_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_INJUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_INJUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_ZKUSDT_4h_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_RENDERUSDT_1h_D_ensemble_stack, ml_enhanced_FETUSDT_15m_B_lightgbm. Bias new risk toward proven survivors.