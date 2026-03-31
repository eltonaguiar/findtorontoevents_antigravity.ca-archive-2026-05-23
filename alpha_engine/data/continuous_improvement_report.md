# Continuous Improvement Report

Generated: 2026-03-31T04:56:23.329524+00:00

## Topline
- Open positions: 112
- Price coverage: 54.46%
- Open average PnL: 7.2294%
- Directional correctness: 40.98%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (6762.4m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (810.1m old)
- [HIGH] PEER_STALE: paper_trading data is stale (35055.4m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 54.5%
- [HIGH] STRATEGY_DECAY: forex_rsi2_mean_reversion is a rehabilitation candidate (WR 0.0%, PF 99.99, Sharpe 0.0)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on AVAXUSDT ({'LONG': 3, 'SHORT': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_forex_rsi2_mean_reversion_to_mutation_or_inverse: forex_rsi2_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)