# Continuous Improvement Report

Generated: 2026-03-26T04:22:39.473626+00:00

## Topline
- Open positions: 156
- Price coverage: 70.51%
- Open average PnL: 7.303%
- Directional correctness: 49.09%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (257.9m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (2288.2m old)
- [HIGH] PEER_STALE: paper_trading data is stale (27821.7m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 70.5%
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BNBUSDT ({'LONG': 5, 'SHORT': 3})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_RENDERUSDT_4h_D_ensemble_stack. Bias new risk toward proven survivors.