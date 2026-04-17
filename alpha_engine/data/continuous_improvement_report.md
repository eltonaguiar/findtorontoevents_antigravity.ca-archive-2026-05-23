# Continuous Improvement Report

Generated: 2026-04-17T17:02:34.677391+00:00

## Topline
- Open positions: 189
- Price coverage: 87.83%
- Open average PnL: 31.5505%
- Directional correctness: 69.28%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (31968.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (152.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (60261.6m old)
- [HIGH] REGIME_SHIFT: Regime changed CHOPPY -> BULLISH while open PnL fell from 62.30% to 31.55%
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 23.53%, PF 2.161, Sharpe 2.616)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)