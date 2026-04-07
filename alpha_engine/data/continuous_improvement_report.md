# Continuous Improvement Report

Generated: 2026-04-07T22:48:44.570517+00:00

## Topline
- Open positions: 56
- Price coverage: 98.21%
- Open average PnL: 43.0726%
- Directional correctness: 60.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (17914.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (127.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (46207.8m old)
- [HIGH] STRATEGY_DECAY: quan_engine_scalp is a rehabilitation candidate (WR 26.81%, PF 0.358, Sharpe -6.615)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on SOLUSDT ({'SHORT': 5, 'LONG': 1})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_quan_engine_scalp_to_mutation_or_inverse: quan_engine_scalp is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)