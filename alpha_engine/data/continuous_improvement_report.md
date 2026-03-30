# Continuous Improvement Report

Generated: 2026-03-30T14:42:32.499717+00:00

## Topline
- Open positions: 114
- Price coverage: 92.11%
- Open average PnL: 2.9694%
- Directional correctness: 53.33%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (5908.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (146.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (34201.6m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)