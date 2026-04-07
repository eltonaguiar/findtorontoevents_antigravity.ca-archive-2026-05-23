# Continuous Improvement Report

Generated: 2026-04-07T05:25:49.522488+00:00

## Topline
- Open positions: 150
- Price coverage: 96.0%
- Open average PnL: -7.5539%
- Directional correctness: 46.53%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (16871.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (147.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (45164.9m old)
- [HIGH] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY while open PnL fell from -0.88% to -7.55%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 9, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)