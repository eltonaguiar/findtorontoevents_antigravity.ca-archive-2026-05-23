# Continuous Improvement Report

Generated: 2026-05-18T23:03:08.842587+00:00

## Topline
- Open positions: 144
- Price coverage: 68.75%
- Open average PnL: 132113.2583%
- Directional correctness: 63.64%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (76969.1m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (151.5m old)
- [HIGH] PEER_STALE: paper_trading data is stale (105262.2m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 68.8%
- [HIGH] STRATEGY_DECAY: ml_enhanced_TRXUSDT is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on SOLUSDT ({'LONG': 2, 'SHORT': 6})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_TRXUSDT_to_mutation_or_inverse: ml_enhanced_TRXUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_ETHUSDT_to_mutation_or_inverse: ml_enhanced_ETHUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_cta_commodity_momentum_term_to_mutation_or_inverse: cta_commodity_momentum_term is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)