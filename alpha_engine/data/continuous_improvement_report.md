# Continuous Improvement Report

Generated: 2026-04-16T11:05:21.515956+00:00

## Topline
- Open positions: 179
- Price coverage: 94.41%
- Open average PnL: -53.7841%
- Directional correctness: 47.95%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (30171.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (58464.4m old)
- [HIGH] STRATEGY_DECAY: quan_engine_scalp is a rehabilitation candidate (WR 28.87%, PF 0.392, Sharpe -5.971)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on RENDERUSDT ({'LONG': 5, 'SHORT': 7})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_quan_engine_scalp_to_mutation_or_inverse: quan_engine_scalp is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)