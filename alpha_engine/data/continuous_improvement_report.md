# Continuous Improvement Report

Generated: 2026-04-16T11:22:29.063278+00:00

## Topline
- Open positions: 107
- Price coverage: 93.46%
- Open average PnL: 16.784%
- Directional correctness: 55.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (30188.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (112.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (58481.5m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)