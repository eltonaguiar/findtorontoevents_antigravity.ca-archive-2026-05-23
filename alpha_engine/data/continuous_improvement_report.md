# Continuous Improvement Report

Generated: 2026-04-06T15:00:04.181703+00:00

## Topline
- Open positions: 134
- Price coverage: 77.61%
- Open average PnL: 23.0233%
- Directional correctness: 55.77%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (61.9% vs 73.3%)
- [HIGH] PEER_STALE: alpha_engine data is stale (16006.0m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (91.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (44299.1m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 77.6%
- [HIGH] STRATEGY_DECAY: clone_hl_copy_Auros_66M is a rehabilitation candidate (WR 44.44%, PF 0.065, Sharpe -15.333)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 6, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_clone_hl_copy_Auros_66M_to_mutation_or_inverse: clone_hl_copy_Auros_66M is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_clone_hl_copy_PensionFund_24M_to_mutation_or_inverse: clone_hl_copy_PensionFund_24M is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are forex_rsi2_mean_reversion. Bias new risk toward proven survivors.