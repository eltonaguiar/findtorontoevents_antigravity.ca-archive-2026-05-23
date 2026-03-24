# Continuous Improvement Report

Generated: 2026-03-24T04:34:19.389461+00:00

## Topline
- Open positions: 182
- Price coverage: 64.84%
- Open average PnL: -20.1702%
- Directional correctness: 41.53%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (46.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (24953.4m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 64.8%
- [HIGH] REALIZED_WIN_RATE_BREACH: Alpha engine realized win rate is 41.5%
- [HIGH] STRATEGY_DECAY: yahoo_analyst_consensus is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe -31.749)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_yahoo_analyst_consensus_to_mutation_or_inverse: yahoo_analyst_consensus is under threshold. Follow the repo policy: mutate or invert before kill. (`alpha_mutation_scan`)
- route_momentum_catcher_to_mutation_or_inverse: momentum_catcher is under threshold. Follow the repo policy: mutate or invert before kill. (`alpha_mutation_scan`)
- route_cta_tsmom_blend_to_mutation_or_inverse: cta_tsmom_blend is under threshold. Follow the repo policy: mutate or invert before kill. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)