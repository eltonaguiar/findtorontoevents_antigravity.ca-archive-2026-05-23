# Continuous Improvement Report

Generated: 2026-03-25T00:15:50.823364+00:00

## Topline
- Open positions: 103
- Price coverage: 90.29%
- Open average PnL: 38.3654%
- Directional correctness: 60.22%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (81.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (601.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26134.9m old)
- [HIGH] REALIZED_WIN_RATE_BREACH: Alpha engine realized win rate is 43.0%
- [HIGH] STRATEGY_DECAY: cta_tsmom_blend is a rehabilitation candidate (WR 4.35%, PF 0.0, Sharpe -5.044)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 5, 'SHORT': 3})
- [MEDIUM] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_cta_tsmom_blend_to_mutation_or_inverse: cta_tsmom_blend is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are binance_smart_money. Bias new risk toward proven survivors.