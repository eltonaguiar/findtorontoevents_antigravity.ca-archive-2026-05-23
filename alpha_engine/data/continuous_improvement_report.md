# Continuous Improvement Report

Generated: 2026-03-26T08:51:57.545428+00:00

## Topline
- Open positions: 76
- Price coverage: 97.37%
- Open average PnL: -50.9438%
- Directional correctness: 37.84%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (217.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (2557.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (28091.0m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 5, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)