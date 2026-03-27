# Continuous Improvement Report

Generated: 2026-03-27T16:34:39.705971+00:00

## Topline
- Open positions: 134
- Price coverage: 65.67%
- Open average PnL: -60.2167%
- Directional correctness: 42.05%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (1700.6m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (492.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (29993.7m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 65.7%
- [HIGH] STRATEGY_DECAY: kimi_lgbm_features is a rehabilitation candidate (WR 0.0%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 3, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_kimi_lgbm_features_to_mutation_or_inverse: kimi_lgbm_features is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`kimi_inverse_scan`)
- route_irb_hoffman_to_mutation_or_inverse: irb_hoffman is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_clone_hl_copy_PensionFund_24M_to_mutation_or_inverse: clone_hl_copy_PensionFund_24M is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)