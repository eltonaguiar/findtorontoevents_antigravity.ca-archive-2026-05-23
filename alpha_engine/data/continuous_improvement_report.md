# Continuous Improvement Report

Generated: 2026-04-20T01:17:25.271319+00:00

## Topline
- Open positions: 206
- Price coverage: 88.83%
- Open average PnL: -20.3495%
- Directional correctness: 50.82%
- Regime: BEARISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (35343.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (63.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (63636.5m old)
- [HIGH] REGIME_SHIFT: Regime changed CHOPPY -> BEARISH while open PnL fell from -12.46% to -20.35%
- [HIGH] STRATEGY_DECAY: futures_momentum is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -14.979)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 11, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.