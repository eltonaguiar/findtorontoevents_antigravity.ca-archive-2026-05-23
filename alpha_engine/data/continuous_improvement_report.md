# Continuous Improvement Report

Generated: 2026-04-17T09:45:00.637080+00:00

## Topline
- Open positions: 114
- Price coverage: 97.37%
- Open average PnL: 40.3635%
- Directional correctness: 63.96%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (31531.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (74.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (59824.1m old)
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 18.18%, PF 0.503, Sharpe -2.982)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)