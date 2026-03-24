# Continuous Improvement Report

Generated: 2026-03-24T20:48:25.756616+00:00

## Topline
- Open positions: 238
- Price coverage: 69.33%
- Open average PnL: 12.235%
- Directional correctness: 53.33%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (56.2% vs 71.4%)
- [HIGH] PEER_STALE: alpha_engine data is stale (935.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (393.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (25927.5m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 69.3%
- [HIGH] REALIZED_WIN_RATE_BREACH: Alpha engine realized win rate is 42.0%
- [HIGH] REGIME_SHIFT: Regime changed CHOPPY -> BULLISH while open PnL fell from 25.41% to 12.23%
- [HIGH] STRATEGY_DECAY: yahoo_analyst_consensus is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 7, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_yahoo_analyst_consensus_to_mutation_or_inverse: yahoo_analyst_consensus is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_ema_stack_momentum_to_mutation_or_inverse: futures_ema_stack_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_bb_mean_reversion_to_mutation_or_inverse: futures_bb_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)