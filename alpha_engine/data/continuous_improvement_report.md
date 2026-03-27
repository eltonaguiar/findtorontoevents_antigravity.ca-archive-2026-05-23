# Continuous Improvement Report

Generated: 2026-03-27T04:30:29.178757+00:00

## Topline
- Open positions: 122
- Price coverage: 70.49%
- Open average PnL: -13.8764%
- Directional correctness: 40.7%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (976.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1218.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (29269.5m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 70.5%
- [HIGH] STRATEGY_DECAY: clone_hl_copy_Auros_66M is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe 0.0)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 3, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_clone_hl_copy_Auros_66M_to_mutation_or_inverse: clone_hl_copy_Auros_66M is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_RENDERUSDT_4h_D_ensemble_stack. Bias new risk toward proven survivors.