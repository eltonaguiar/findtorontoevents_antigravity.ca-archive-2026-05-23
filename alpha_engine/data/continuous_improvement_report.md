# Continuous Improvement Report

Generated: 2026-04-01T14:41:41.187051+00:00

## Topline
- Open positions: 105
- Price coverage: 52.38%
- Open average PnL: 60.8662%
- Directional correctness: 72.73%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (8787.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1450.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (37080.7m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 52.4%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 3, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)