# Continuous Improvement Report

Generated: 2026-04-07T13:02:09.596664+00:00

## Topline
- Open positions: 104
- Price coverage: 77.88%
- Open average PnL: 37.7907%
- Directional correctness: 59.26%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (17328.1m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (2108.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (45621.2m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 77.9%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 4, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)