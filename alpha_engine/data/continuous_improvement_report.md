# Continuous Improvement Report

Generated: 2026-05-18T04:01:42.111777+00:00

## Topline
- Open positions: 145
- Price coverage: 74.48%
- Open average PnL: 40.7428%
- Directional correctness: 46.3%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (75827.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (755.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (104120.7m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 74.5%
- [HIGH] STRATEGY_DECAY: ml_enhanced_ETHUSDT is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 3, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_ETHUSDT_to_mutation_or_inverse: ml_enhanced_ETHUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_TRXUSDT_to_mutation_or_inverse: ml_enhanced_TRXUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_AAVEUSDT_to_mutation_or_inverse: ml_enhanced_AAVEUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)