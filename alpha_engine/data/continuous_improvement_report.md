# Continuous Improvement Report

Generated: 2026-04-15T09:08:55.217944+00:00

## Topline
- Open positions: 99
- Price coverage: 67.68%
- Open average PnL: 37.8254%
- Directional correctness: 47.76%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (28614.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (302.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (56908.0m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 67.7%
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 25.0%, PF 0.967, Sharpe -0.167)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_INJUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.