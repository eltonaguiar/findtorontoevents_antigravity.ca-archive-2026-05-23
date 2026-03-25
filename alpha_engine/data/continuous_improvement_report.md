# Continuous Improvement Report

Generated: 2026-03-25T11:41:29.679484+00:00

## Topline
- Open positions: 98
- Price coverage: 89.8%
- Open average PnL: 61.0052%
- Directional correctness: 63.64%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: copy_trader_intel data is stale (1287.0m old)
- [HIGH] PEER_STALE: paper_trading data is stale (26820.5m old)
- [HIGH] STRATEGY_DECAY: binance_smart_money is a rehabilitation candidate (WR 50.0%, PF 0.666, Sharpe -2.648)
- [MEDIUM] PEER_DIRECTION_CONFLICT: Peer systems disagree on BTCUSDT ({'SHORT': 4, 'LONG': 5})

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_binance_smart_money_to_mutation_or_inverse: binance_smart_money is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`copytrader_mutation_extract`)
- review_symbol_level_peer_conflicts: Conflicting peer directions can indicate regime disagreement or stale assumptions. (`refresh_portfolio_monitor`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_RENDERUSDT_1h_D_ensemble_stack. Bias new risk toward proven survivors.