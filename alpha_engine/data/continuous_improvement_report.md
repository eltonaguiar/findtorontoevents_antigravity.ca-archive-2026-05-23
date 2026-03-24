# Continuous Improvement Report

Generated: 2026-03-24T23:20:19.805710+00:00

## Topline
- Open positions: 125
- Price coverage: 84.8%
- Open average PnL: 30.7147%
- Directional correctness: 56.6%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: copy_trader_intel data is stale (545.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26079.4m old)
- [HIGH] REALIZED_WIN_RATE_BREACH: Alpha engine realized win rate is 43.0%
- [HIGH] STRATEGY_DECAY: cta_tsmom_blend is a rehabilitation candidate (WR 5.56%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 4, 'LONG': 6})
- [MEDIUM] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_cta_tsmom_blend_to_mutation_or_inverse: cta_tsmom_blend is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_momentum_catcher_to_mutation_or_inverse: momentum_catcher is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_binance_smart_money_to_mutation_or_inverse: binance_smart_money is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`copytrader_mutation_extract`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)