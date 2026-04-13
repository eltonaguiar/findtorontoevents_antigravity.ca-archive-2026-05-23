# Continuous Improvement Report

Generated: 2026-04-13T23:01:02.732718+00:00

## Topline
- Open positions: 167
- Price coverage: 85.03%
- Open average PnL: 33.6931%
- Directional correctness: 61.97%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (26567.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (451.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (54860.1m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_POLUSDT_1d_B_lightgbm is a rehabilitation candidate (WR 20.0%, PF 0.063, Sharpe -18.111)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})
- [MEDIUM] REGIME_SHIFT: Regime changed CHOPPY -> BULLISH

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_POLUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_POLUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_HBARUSDT_1d_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_HBARUSDT_1d_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_JTOUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_JTOUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_TONUSDT_4h_D_ensemble_stack, ml_enhanced_FETUSDT_1d_B_lightgbm, forex_rsi2_mean_reversion. Bias new risk toward proven survivors.