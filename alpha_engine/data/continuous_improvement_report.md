# Continuous Improvement Report

Generated: 2026-03-26T00:58:55.045520+00:00

## Topline
- Open positions: 91
- Price coverage: 91.21%
- Open average PnL: 51.3474%
- Directional correctness: 71.08%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (54.1m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (2084.4m old)
- [HIGH] PEER_STALE: paper_trading data is stale (27618.0m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 4, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_RENDERUSDT_4h_D_ensemble_stack. Bias new risk toward proven survivors.