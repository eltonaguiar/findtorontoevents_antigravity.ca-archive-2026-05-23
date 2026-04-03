# Continuous Improvement Report

Generated: 2026-04-03T03:13:29.407747+00:00

## Topline
- Open positions: 37
- Price coverage: 100.0%
- Open average PnL: 43.5539%
- Directional correctness: 64.86%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (10979.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (824.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (39272.5m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 2, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)