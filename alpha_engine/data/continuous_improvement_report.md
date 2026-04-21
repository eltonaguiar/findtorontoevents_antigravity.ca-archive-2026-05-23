# Continuous Improvement Report

Generated: 2026-04-21T09:40:43.357952+00:00

## Topline
- Open positions: 68
- Price coverage: 97.06%
- Open average PnL: 44.5493%
- Directional correctness: 71.21%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (37286.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (264.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (65579.8m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on NZDUSD=X ({'LONG': 1, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_JTOUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_JTOUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_ZKUSDT_4h_D_ensemble_stack. Bias new risk toward proven survivors.