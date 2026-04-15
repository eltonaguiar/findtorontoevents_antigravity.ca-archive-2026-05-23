# Continuous Improvement Report

Generated: 2026-04-15T07:14:19.770093+00:00

## Topline
- Open positions: 163
- Price coverage: 88.96%
- Open average PnL: 35.188%
- Directional correctness: 46.21%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (28500.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (187.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (56793.4m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 7, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)