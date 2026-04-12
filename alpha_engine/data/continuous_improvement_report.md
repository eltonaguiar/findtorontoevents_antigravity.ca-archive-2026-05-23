# Continuous Improvement Report

Generated: 2026-04-12T10:46:26.272749+00:00

## Topline
- Open positions: 51
- Price coverage: 100.0%
- Open average PnL: 35.154%
- Directional correctness: 50.98%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (24392.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (89.1m old)
- [HIGH] PEER_STALE: paper_trading data is stale (52685.5m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 2, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)