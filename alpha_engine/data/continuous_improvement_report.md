# Continuous Improvement Report

Generated: 2026-04-15T19:26:48.677248+00:00

## Topline
- Open positions: 109
- Price coverage: 97.25%
- Open average PnL: 18.8343%
- Directional correctness: 56.6%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (29232.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (62.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (57525.8m old)
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 45.45%, PF 0.766, Sharpe -1.79)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)