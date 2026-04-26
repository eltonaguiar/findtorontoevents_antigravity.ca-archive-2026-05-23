# Continuous Improvement Report

Generated: 2026-04-26T11:01:52.458201+00:00

## Topline
- Open positions: 190
- Price coverage: 91.58%
- Open average PnL: 18.8941%
- Directional correctness: 48.28%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (44567.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (211.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (72860.9m old)
- [HIGH] STRATEGY_DECAY: cot_positioning is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -28.446)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 4, 'LONG': 6})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_cot_positioning_to_mutation_or_inverse: cot_positioning is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_ZKUSDT_4h_D_ensemble_stack, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_INJUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.