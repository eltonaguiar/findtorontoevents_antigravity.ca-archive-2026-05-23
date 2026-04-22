# Continuous Improvement Report

Generated: 2026-04-22T09:14:02.535017+00:00

## Topline
- Open positions: 242
- Price coverage: 89.67%
- Open average PnL: 15.2261%
- Directional correctness: 67.74%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (38700.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (66993.1m old)
- [HIGH] REGIME_SHIFT: Regime changed CHOPPY -> BULLISH while open PnL fell from 40.32% to 15.23%
- [HIGH] STRATEGY_DECAY: ml_enhanced_FETUSDT_1d_B_lightgbm is a rehabilitation candidate (WR 26.32%, PF 0.401, Sharpe -5.73)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 9, 'SHORT': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_FETUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_FETUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)