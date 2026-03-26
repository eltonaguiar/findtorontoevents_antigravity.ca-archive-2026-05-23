# Continuous Improvement Report

Generated: 2026-03-26T00:03:41.044170+00:00

## Topline
- Open positions: 58
- Price coverage: 96.55%
- Open average PnL: 73.6458%
- Directional correctness: 71.43%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (110.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (2029.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (27562.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 4, 'SHORT': 2})
- [MEDIUM] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)