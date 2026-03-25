# Continuous Improvement Report

Generated: 2026-03-25T04:17:37.479139+00:00

## Topline
- Open positions: 108
- Price coverage: 90.74%
- Open average PnL: 24.9552%
- Directional correctness: 58.16%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (73.2m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (843.1m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26376.7m old)
- [HIGH] STRATEGY_DECAY: cta_tsmom_blend is a rehabilitation candidate (WR 16.0%, PF 0.068, Sharpe -3.175)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_bb_mean_reversion_to_mutation_or_inverse: futures_bb_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_yahoo_analyst_consensus_to_mutation_or_inverse: yahoo_analyst_consensus is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_cta_tsmom_blend_to_mutation_or_inverse: cta_tsmom_blend is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_RENDERUSDT_1h_D_ensemble_stack. Bias new risk toward proven survivors.