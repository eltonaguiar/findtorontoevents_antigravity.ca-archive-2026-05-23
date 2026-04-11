# Continuous Improvement Report

Generated: 2026-04-11T04:08:39.717533+00:00

## Topline
- Open positions: 48
- Price coverage: 95.83%
- Open average PnL: 37.962%
- Directional correctness: 52.17%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (22554.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (70.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (50847.7m old)

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)