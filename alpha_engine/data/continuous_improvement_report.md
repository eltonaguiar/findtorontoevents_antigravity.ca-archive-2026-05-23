# Continuous Improvement Report

Generated: 2026-03-25T01:40:41.403239+00:00

## Topline
- Open positions: 99
- Price coverage: 89.9%
- Open average PnL: 31.4347%
- Directional correctness: 59.55%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (84.5m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (686.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26219.7m old)
- [HIGH] REALIZED_WIN_RATE_BREACH: Alpha engine realized win rate is 43.0%
- [HIGH] STRATEGY_DECAY: cta_tsmom_blend is a rehabilitation candidate (WR 7.69%, PF 0.006, Sharpe -4.778)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_cta_tsmom_blend_to_mutation_or_inverse: cta_tsmom_blend is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_binance_smart_money_to_mutation_or_inverse: binance_smart_money is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`copytrader_mutation_extract`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)