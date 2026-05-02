# Continuous Improvement Report

Generated: 2026-05-02T17:01:54.508800+00:00

## Topline
- Open positions: 138
- Price coverage: 84.78%
- Open average PnL: 21.2929%
- Directional correctness: 64.96%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (56.7% vs 73.3%)
- [HIGH] PEER_STALE: alpha_engine data is stale (53567.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (256.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (81860.9m old)
- [HIGH] STRATEGY_DECAY: cot_positioning is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -28.446)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 3, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_cot_positioning_to_mutation_or_inverse: cot_positioning is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_ZKUSDT_4h_D_ensemble_stack, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_FETUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.