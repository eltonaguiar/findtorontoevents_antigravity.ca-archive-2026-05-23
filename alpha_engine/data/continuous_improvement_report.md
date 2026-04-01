# Continuous Improvement Report

Generated: 2026-04-01T03:14:44.194771+00:00

## Topline
- Open positions: 39
- Price coverage: 100.0%
- Open average PnL: 40.3035%
- Directional correctness: 53.85%
- Regime: CHOPPY

## Alerts
- [CRITICAL] PORTFOLIO_DRAWDOWN_BREACH: Paper portfolio derivatives hit 10.15% drawdown
- [HIGH] PEER_STALE: alpha_engine data is stale (8100.7m old)
- [HIGH] PEER_STALE: copy_trader_intel data is stale (763.6m old)
- [HIGH] PEER_STALE: paper_trading data is stale (36393.8m old)

## Recommendations
- tighten_risk_and_reduce_gross_exposure: Choppy regime or drawdown breach warrants smaller sizing and tighter review cadence.
- refresh_local_monitors: Data freshness or pricing gaps need a local refresh cycle before acting on signals. (`refresh_kpis`)
- prefer_validated_leaders_for_next_cycle: Current leaders are ml_enhanced_FETUSDT_1d_B_lightgbm, ml_enhanced_RENDERUSDT_1h_D_ensemble_stack. Bias new risk toward proven survivors.