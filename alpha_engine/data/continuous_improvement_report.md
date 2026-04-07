# Continuous Improvement Report

Generated: 2026-04-07T02:13:42.040135+00:00

## Topline
- Open positions: 93
- Price coverage: 96.77%
- Open average PnL: 0.5225%
- Directional correctness: 44.44%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (16679.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (68.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (44972.7m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)