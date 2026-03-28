# Continuous Improvement Report

Generated: 2026-03-28T22:12:55.565530+00:00

## Topline
- Open positions: 68
- Price coverage: 98.53%
- Open average PnL: 41.9558%
- Directional correctness: 58.21%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (3478.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (432.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (31772.0m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 2, 'SHORT': 3})
- [MEDIUM] REGIME_SHIFT: Regime changed BEARISH -> CHOPPY

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)