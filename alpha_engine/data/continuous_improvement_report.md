# Continuous Improvement Report

Generated: 2026-04-18T05:22:08.020241+00:00

## Topline
- Open positions: 139
- Price coverage: 87.05%
- Open average PnL: 20.7981%
- Directional correctness: 41.32%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (32708.1m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (142.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (61001.2m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 3, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)