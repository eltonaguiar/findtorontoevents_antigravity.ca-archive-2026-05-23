# Continuous Improvement Report

Generated: 2026-04-09T03:08:20.346638+00:00

## Topline
- Open positions: 46
- Price coverage: 95.65%
- Open average PnL: 42.0241%
- Directional correctness: 56.82%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (19614.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (96.3m old)
- [HIGH] PEER_STALE: paper_trading data is stale (47907.4m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on SOLUSDT ({'LONG': 1, 'SHORT': 4})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_INJUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.