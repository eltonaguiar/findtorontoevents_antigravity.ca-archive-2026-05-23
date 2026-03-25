# Continuous Improvement Report

Generated: 2026-03-25T20:53:07.731175+00:00

## Topline
- Open positions: 59
- Price coverage: 96.61%
- Open average PnL: 48.2639%
- Directional correctness: 71.93%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (64.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1838.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (27372.2m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 4, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)