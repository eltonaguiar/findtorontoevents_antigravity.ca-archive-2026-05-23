# Continuous Improvement Report

Generated: 2026-03-25T04:11:54.535974+00:00

## Topline
- Open positions: 186
- Price coverage: 53.23%
- Open average PnL: 26.4254%
- Directional correctness: 56.57%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (67.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (837.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26371.0m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 53.2%
- [HIGH] STRATEGY_DECAY: futures_bb_mean_reversion is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -7.937)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 4, 'LONG': 6})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_futures_bb_mean_reversion_to_mutation_or_inverse: futures_bb_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_yahoo_analyst_consensus_to_mutation_or_inverse: yahoo_analyst_consensus is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_cta_tsmom_blend_to_mutation_or_inverse: cta_tsmom_blend is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_RENDERUSDT_1h_D_ensemble_stack. Bias new risk toward proven survivors.