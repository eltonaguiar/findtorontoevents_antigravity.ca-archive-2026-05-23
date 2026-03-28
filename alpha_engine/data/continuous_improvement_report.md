# Continuous Improvement Report

Generated: 2026-03-28T06:30:35.601110+00:00

## Topline
- Open positions: 51
- Price coverage: 100.0%
- Open average PnL: 21.8484%
- Directional correctness: 49.02%
- Regime: BEARISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (2536.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (113.7m old)
- [HIGH] PEER_STALE: paper_trading data is stale (30829.6m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'LONG': 2, 'SHORT': 3})
- [MEDIUM] REGIME_SHIFT: Regime changed CHOPPY -> BEARISH

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)