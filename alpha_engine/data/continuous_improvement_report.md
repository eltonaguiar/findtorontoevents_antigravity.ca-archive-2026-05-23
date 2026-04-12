# Continuous Improvement Report

Generated: 2026-04-12T13:00:06.816036+00:00

## Topline
- Open positions: 70
- Price coverage: 68.57%
- Open average PnL: 33.0136%
- Directional correctness: 47.92%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (24526.1m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (222.8m old)
- [HIGH] PEER_STALE: paper_trading data is stale (52819.2m old)
- [HIGH] PRICE_COVERAGE_GAP: Price coverage dropped to 68.6%
- [HIGH] STRATEGY_DECAY: ml_enhanced_INJUSDT_1d_B_lightgbm is a rehabilitation candidate (WR 57.14%, PF 0.766, Sharpe -1.623)

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- route_ml_enhanced_INJUSDT_1d_B_lightgbm_to_mutation_or_inverse: ml_enhanced_INJUSDT_1d_B_lightgbm is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- route_futures_momentum_to_mutation_or_inverse: futures_momentum is under threshold. Follow the repo policy: mutate or invert instead of disabling. (`alpha_mutation_scan`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm. Bias new risk toward proven survivors.