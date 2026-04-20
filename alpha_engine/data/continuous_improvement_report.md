# Continuous Improvement Report

Generated: 2026-04-20T18:25:52.793731+00:00

## Topline
- Open positions: 72
- Price coverage: 98.61%
- Open average PnL: 34.4468%
- Directional correctness: 46.48%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (36371.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (294.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (64664.9m old)
- [HIGH] STRATEGY_DECAY: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is a rehabilitation candidate (WR 14.29%, PF 0.008, Sharpe -27.796)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_ZKUSDT_4h_D_ensemble_stack_to_mutation_or_inverse: ml_enhanced_ZKUSDT_4h_D_ensemble_stack is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_myfxbook_retail_contrarian_to_mutation_or_inverse: myfxbook_retail_contrarian is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)