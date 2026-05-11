# Continuous Improvement Report

Generated: 2026-05-11T04:02:03.286685+00:00

## Topline
- Open positions: 128
- Price coverage: 78.91%
- Open average PnL: 111.9329%
- Directional correctness: 63.37%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (65748.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (61.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (94041.1m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 78.9%
- [HIGH] STRATEGY_DECAY: ml_enhanced_TRXUSDT is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 3, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_TRXUSDT_to_mutation_or_inverse: ml_enhanced_TRXUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_forex_carry_momentum_to_mutation_or_inverse: forex_carry_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)