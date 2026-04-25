# Continuous Improvement Report

Generated: 2026-04-25T05:34:34.720712+00:00

## Topline
- Open positions: 113
- Price coverage: 98.23%
- Open average PnL: 6.9007%
- Directional correctness: 33.33%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (42800.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (154.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (71093.6m old)
- [HIGH] STRATEGY_DECAY: quan_engine_scalp is a rehabilitation candidate (WR 37.71%, PF 0.432, Sharpe -5.546)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 3, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_quan_engine_scalp_to_mutation_or_inverse: quan_engine_scalp is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_ZKUSDT_4h_D_ensemble_stack, ml_enhanced_INJUSDT_1d_B_lightgbm, ml_enhanced_FETUSDT_15m_B_lightgbm. Bias new risk toward proven survivors.