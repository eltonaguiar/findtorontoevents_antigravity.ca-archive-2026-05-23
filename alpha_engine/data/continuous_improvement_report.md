# Continuous Improvement Report

Generated: 2026-05-20T07:58:59.882307+00:00

## Topline
- Open positions: 123
- Price coverage: 77.24%
- Open average PnL: 95.1334%
- Directional correctness: 57.89%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (78945.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (90.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (107238.0m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 77.2%
- [HIGH] STRATEGY_DECAY: ml_enhanced_ETHUSDT is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on XRPUSDT ({'SHORT': 6, 'LONG': 2})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_ETHUSDT_to_mutation_or_inverse: ml_enhanced_ETHUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_bond_mean_reversion_to_mutation_or_inverse: bond_mean_reversion is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_ml_enhanced_TRXUSDT_to_mutation_or_inverse: ml_enhanced_TRXUSDT is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)