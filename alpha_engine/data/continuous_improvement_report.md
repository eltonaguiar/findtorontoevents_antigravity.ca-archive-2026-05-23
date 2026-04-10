# Continuous Improvement Report

Generated: 2026-04-10T11:01:20.621167+00:00

## Topline
- Open positions: 134
- Price coverage: 85.07%
- Open average PnL: 20.1655%
- Directional correctness: 57.02%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (21527.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (93.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (49820.4m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 3, 'LONG': 6})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)