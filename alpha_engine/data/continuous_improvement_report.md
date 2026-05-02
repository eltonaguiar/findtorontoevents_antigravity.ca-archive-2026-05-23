# Continuous Improvement Report

Generated: 2026-05-02T03:57:20.852172+00:00

## Topline
- Open positions: 169
- Price coverage: 88.17%
- Open average PnL: -12.525%
- Directional correctness: 55.7%
- Regime: BULLISH

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (52783.3m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (56.9m old)
- [HIGH] PEER_STALE: paper_trading data is stale (81076.4m old)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 3, 'LONG': 7})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_ZKUSDT_4h_D_ensemble_stack, ml_enhanced_BNBUSDT_15m_B_lightgbm, ml_enhanced_INJUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.