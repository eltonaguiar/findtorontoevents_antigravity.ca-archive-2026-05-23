# Continuous Improvement Report

Generated: 2026-03-24T22:04:38.325701+00:00

## Topline
- Open positions: 240
- Price coverage: 69.17%
- Open average PnL: 21.9515%
- Directional correctness: 60.24%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (1011.2m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (470.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26003.7m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 69.2%
- [HIGH] REALIZED_WIN_RATE_BREACH: Alpha engine realized win rate is 42.0%
- [HIGH] STRATEGY_DECAY: yahoo_analyst_consensus is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 7, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_yahoo_analyst_consensus_to_mutation_or_inverse: yahoo_analyst_consensus is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_ema_stack_momentum_to_mutation_or_inverse: futures_ema_stack_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_bb_mean_reversion_to_mutation_or_inverse: futures_bb_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)