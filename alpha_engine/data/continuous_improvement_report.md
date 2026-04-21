# Continuous Improvement Report

Generated: 2026-04-20T23:00:26.098196+00:00

## Topline
- Open positions: 69
- Price coverage: 100.0%
- Open average PnL: 32.4926%
- Directional correctness: 46.38%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (36646.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (163.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (64939.5m old)
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -6.99)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on ADAUSDT ({'SHORT': 2, 'LONG': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_INJUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.