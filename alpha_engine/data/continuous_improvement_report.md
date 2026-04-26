# Continuous Improvement Report

Generated: 2026-04-26T15:02:25.869786+00:00

## Topline
- Open positions: 218
- Price coverage: 91.28%
- Open average PnL: 15.9423%
- Directional correctness: 46.23%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (44808.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (73101.5m old)
- [HIGH] STRATEGY_DECAY: cot_positioning is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -28.446)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 5, 'LONG': 9})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_cot_positioning_to_mutation_or_inverse: cot_positioning is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_INJUSDT_1d_B_lightgbm, ml_enhanced_RENDERUSDT_1h_D_ensemble_stack. Bias new risk toward proven survivors.