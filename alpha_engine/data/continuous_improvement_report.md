# Continuous Improvement Report

Generated: 2026-04-09T01:07:58.282388+00:00

## Topline
- Open positions: 220
- Price coverage: 87.27%
- Open average PnL: -18.5573%
- Directional correctness: 43.75%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (19493.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (57.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (47787.0m old)
- [HIGH] STRATEGY_DECAY: fx_smart_carry_trade_momentum is a rehabilitation candidate (WR 28.57%, PF 0.422, Sharpe -6.842)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 6, 'LONG': 10})
- [MEDIUM] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_fx_smart_carry_trade_momentum_to_mutation_or_inverse: fx_smart_carry_trade_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_quan_engine_scalp_to_mutation_or_inverse: quan_engine_scalp is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)