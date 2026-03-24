# Continuous Improvement Report

Generated: 2026-03-24T22:44:38.101916+00:00

## Topline
- Open positions: 140
- Price coverage: 82.86%
- Open average PnL: 21.7722%
- Directional correctness: 58.62%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] CONFIDENCE_INVERSION: High-confidence picks are underperforming low-confidence picks (62.5% vs 100.0%)
- [HIGH] PEER_STALE: alpha_engine data is stale (1051.2m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (510.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26043.7m old)
- [HIGH] REALIZED_WIN_RATE_BREACH: Alpha engine realized win rate is 42.0%
- [HIGH] STRATEGY_DECAY: cta_tsmom_blend is a rehabilitation candidate (WR 5.56%, PF 0.0, Sharpe None)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'LONG': 7, 'SHORT': 3})
- [MEDIUM] REGIME_SHIFT: Regime changed BULLISH -> CHOPPY

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- audit_confidence_calibration: High-confidence picks are not earning their weight; calibration likely drifted. (`refresh_pick_quality`)
- route_cta_tsmom_blend_to_mutation_or_inverse: cta_tsmom_blend is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)