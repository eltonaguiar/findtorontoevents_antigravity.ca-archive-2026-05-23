# Continuous Improvement Report

Generated: 2026-04-03T06:36:27.395240+00:00

## Topline
- Open positions: 68
- Price coverage: 73.53%
- Open average PnL: 18.8494%
- Directional correctness: 52.0%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (11182.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1027.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (39475.5m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 73.5%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'LONG': 2, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)