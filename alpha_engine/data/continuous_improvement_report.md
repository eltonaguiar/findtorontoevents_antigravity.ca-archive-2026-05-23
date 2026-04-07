# Continuous Improvement Report

Generated: 2026-04-07T15:02:51.891839+00:00

## Topline
- Open positions: 98
- Price coverage: 90.82%
- Open average PnL: 5.6578%
- Directional correctness: 43.82%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (17448.8m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (93.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (45741.9m old)
- [HIGH] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY while open PnL fell from 37.79% to 5.66%
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 0.0%, PF 99.99, Sharpe 0.0)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 4, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)