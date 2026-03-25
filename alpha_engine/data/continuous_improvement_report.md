# Continuous Improvement Report

Generated: 2026-03-25T14:08:53.209479+00:00

## Topline
- Open positions: 102
- Price coverage: 90.2%
- Open average PnL: 51.4145%
- Directional correctness: 66.3%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (66.7% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (88.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1434.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26967.9m old)
- [HIGH] STRATEGY_DECAY: binance_smart_money is a rehabilitation candidate (WR 45.45%, PF 0.477, Sharpe -4.983)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_binance_smart_money_to_mutation_or_inverse: binance_smart_money is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`copytrader_mutation_extract`)
- route_cta_tsmom_blend_to_mutation_or_inverse: cta_tsmom_blend is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)