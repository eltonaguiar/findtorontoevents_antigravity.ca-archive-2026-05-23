# Continuous Improvement Report

Generated: 2026-04-16T21:05:30.053022+00:00

## Topline
- Open positions: 234
- Price coverage: 86.75%
- Open average PnL: 28.4091%
- Directional correctness: 65.02%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (30771.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (48.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (59064.5m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 10, 'SHORT': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)