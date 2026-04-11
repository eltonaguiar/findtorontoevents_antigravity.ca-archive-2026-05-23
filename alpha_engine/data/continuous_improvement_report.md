# Continuous Improvement Report

Generated: 2026-04-11T12:17:48.888145+00:00

## Topline
- Open positions: 46
- Price coverage: 95.65%
- Open average PnL: 42.6221%
- Directional correctness: 52.27%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (23043.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (65.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (51336.9m old)

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)