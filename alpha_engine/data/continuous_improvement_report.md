# Continuous Improvement Report

Generated: 2026-04-17T21:00:44.854073+00:00

## Topline
- Open positions: 114
- Price coverage: 97.37%
- Open average PnL: 205972.1376%
- Directional correctness: 63.06%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (32206.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (94.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (60499.8m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 7, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)