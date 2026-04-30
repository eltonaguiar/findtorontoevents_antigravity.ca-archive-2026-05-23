# Forward-Only Edge Audit — 2026-04-30T21:32:37Z

> **NOTE:** No `strategy_promotion_log.json` exists in this repo.
> All picks in `universal_resolved_picks.json` are live-system emissions
> (no `_backfilled` marker). Forward-only here = all resolved picks.
> Transaction costs from `tools/data/transaction_costs.json`.

**Strategies with n≥10:** 54  |  **After-cost survivors (sum>0 AND Wilson lb≥50%):** 6

## Per-Strategy After-Cost Reality

| Strategy | Class | n | Paper WR | Wilson lb | Paper ΣPnL | Cost(bp) | AC ΣPnL | Top-3 Conc. | Picks/wk | Survives |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| Multi-Timeframe Trend Alignment | CRYPTO | 51 | 82.4% | 69.7% | 132.0 | 30 | 116.7 | 100% | 23.6 | ✅ |
| Extreme Fear Contrarian Buy | CRYPTO | 65 | 69.2% | 57.2% | 119.9 | 30 | 100.4 | 85% | 21.3 | ✅ |
| claude_ml_moderate_mut | CRYPTO | 151 | 57.0% | 49.0% | 120.9 | 30 | 75.6 | 50% | 38.8 | ❌ |
| MeanReversionBB | CRYPTO | 111 | 59.5% | 50.2% | 92.8 | 30 | 59.5 | 45% | 12.6 | ✅ |
| VWAP Deviation Scalp | CRYPTO | 17 | 94.1% | 73.0% | 55.0 | 30 | 49.9 | 100% | 17.0 | ✅ |
| AuditEnsemble_LONG | CRYPTO | 19 | 89.5% | 68.6% | 52.5 | 30 | 46.8 | 100% | 15.6 | ✅ |
| luxalgo_confluence | CRYPTO | 272 | 46.3% | 40.5% | 122.0 | 30 | 40.4 | 28% | 68.0 | ❌ |
| MomentumEMA | CRYPTO | 36 | 63.9% | 47.6% | 39.3 | 30 | 28.5 | 53% | 4.2 | ❌ |
| basket_corr_gate_mut | CRYPTO | 14 | 92.9% | 68.5% | 29.6 | 30 | 25.4 | 21% | 14.0 | ✅ |
| battleground_vwap_1h_mut | CRYPTO | 37 | 56.8% | 40.9% | 31.4 | 30 | 20.3 | 57% | 10.1 | ❌ |
| clone_hl_copy_Auros_66M | COMMODITY | 22 | 59.1% | 38.7% | 17.4 | 15 | 14.1 | 27% | 22.0 | ❌ |
| st_fear_greed_contrarian | CRYPTO | 25 | 52.0% | 33.5% | 19.6 | 30 | 12.1 | 84% | 7.9 | ❌ |
| macd_rsi_confluence | CRYPTO | 11 | 63.6% | 35.4% | 13.0 | 30 | 9.7 | 46% | 3.4 | ❌ |
| ml_enhanced_APTUSDT | COMMODITY | 10 | 60.0% | 31.3% | 10.0 | 15 | 8.5 | 100% | 2.8 | ❌ |
| signal_engine_momentum_mut | CRYPTO | 44 | 47.7% | 33.8% | 21.0 | 30 | 7.8 | 66% | 12.0 | ❌ |
| inverse_ml_enhanced_ADAUSDT_15m_D | COMMODITY | 11 | 45.5% | 21.3% | 6.5 | 15 | 4.8 | 100% | 3.7 | ❌ |
| ml_enhanced_CHZUSDT | COMMODITY | 10 | 50.0% | 23.7% | 5.0 | 15 | 3.5 | 100% | 3.5 | ❌ |
| battleground_rsi_no_regime_mut | CRYPTO | 27 | 44.4% | 27.6% | 10.8 | 30 | 2.8 | 52% | 9.5 | ❌ |
| justin_aggressive_mut | CRYPTO | 14 | 50.0% | 26.8% | 5.8 | 30 | 1.6 | 43% | 14.0 | ❌ |
| ml_enhanced_WLDUSDT | COMMODITY | 13 | 46.2% | 23.2% | 3.5 | 15 | 1.6 | 100% | 2.6 | ❌ |
| gainer_compression_relaxed_mut | CRYPTO | 34 | 41.2% | 26.4% | 11.1 | 30 | 0.9 | 47% | 9.1 | ❌ |
| Value + Quality | EQUITY | 11 | 36.4% | 15.2% | 0.0 | 10 | -1.1 | 100% | n/a | ❌ |
| Earnings Drift | EQUITY | 10 | 30.0% | 10.8% | -3.5 | 10 | -4.5 | 90% | n/a | ❌ |
| ML Ranker | EQUITY | 10 | 30.0% | 10.8% | -3.5 | 10 | -4.5 | 70% | n/a | ❌ |
| ml_enhanced_APEUSDT | COMMODITY | 14 | 35.7% | 16.3% | -3.0 | 15 | -5.1 | 100% | 4.7 | ❌ |
| clone_hl_copy_lb_None | COMMODITY | 30 | 30.0% | 16.7% | -0.8 | 15 | -5.3 | 20% | 30.0 | ❌ |
| ml_enhanced_ARBUSDT_1h_D_ensemble_stack | COMMODITY | 17 | 23.5% | 9.6% | -3.0 | 15 | -5.5 | 100% | 5.6 | ❌ |
| gainer_momentum_streak_mut | CRYPTO | 10 | 20.0% | 5.7% | -3.5 | 30 | -6.5 | 80% | 3.5 | ❌ |
| Meta Learner | EQUITY | 11 | 27.3% | 9.7% | -5.5 | 10 | -6.6 | 64% | n/a | ❌ |
| hs_Auros_66M | CRYPTO | 11 | 18.2% | 5.1% | -5.3 | 30 | -8.6 | 27% | 11.0 | ❌ |
| ml_enhanced_TIAUSDT | COMMODITY | 11 | 27.3% | 9.7% | -7.0 | 15 | -8.7 | 100% | 3.9 | ❌ |
| battleground_ml_relaxed_mut | CRYPTO | 27 | 33.3% | 18.6% | -1.5 | 30 | -9.6 | 52% | 7.7 | ❌ |
| drawdown_recovery_rsi_sol | CRYPTO | 14 | 14.3% | 4.0% | -7.1 | 30 | -11.3 | 100% | 5.5 | ❌ |
| Consecutive Beats | EQUITY | 16 | 25.0% | 10.2% | -10.0 | 10 | -11.6 | 81% | n/a | ❌ |
| st_obv_support_divergence | CRYPTO | 25 | 28.0% | 14.3% | -6.0 | 30 | -13.5 | 48% | 7.0 | ❌ |
| rapid_rsi_filter_mut | CRYPTO | 60 | 40.0% | 28.6% | 4.1 | 30 | -13.9 | 43% | 17.6 | ❌ |
| claude_ml_conservative_mut | CRYPTO | 22 | 22.7% | 10.1% | -7.5 | 30 | -14.1 | 50% | 7.1 | ❌ |
| rapid_momentum_filter_mut | CRYPTO | 49 | 38.8% | 26.4% | -0.0 | 30 | -14.7 | 47% | 14.8 | ❌ |
| ml_enhanced_TRXUSDT_4h_D_ensemble_stack | COMMODITY | 18 | 0.0% | 0.0% | -18.0 | 15 | -20.7 | 100% | 6.5 | ❌ |
| rapid_trend_only_mut | CRYPTO | 34 | 29.4% | 16.8% | -11.3 | 30 | -21.5 | 62% | 10.0 | ❌ |
| signal_engine_wide_net_mut | CRYPTO | 16 | 6.2% | 1.1% | -17.2 | 30 | -22.0 | 44% | 6.9 | ❌ |
| MACD Momentum | CRYPTO | 10 | 0.0% | 0.0% | -22.2 | 30 | -25.2 | 100% | 10.0 | ❌ |
| volume_spike_breakout | CRYPTO | 18 | 16.7% | 5.8% | -22.2 | 30 | -27.6 | 72% | 4.9 | ❌ |
| st_multi_day_momentum | CRYPTO | 16 | 12.5% | 3.5% | -23.1 | 30 | -27.9 | 94% | 7.0 | ❌ |
| kimi_funding_arb_relaxed_mut | CRYPTO | 20 | 0.0% | 0.0% | -22.9 | 30 | -28.9 | 65% | 5.9 | ❌ |
| ml_enhanced_TRXUSDT | COMMODITY | 15 | 0.0% | 0.0% | -30.0 | 15 | -32.2 | 100% | 4.1 | ❌ |
| st_rsi_momentum_confluence | CRYPTO | 15 | 0.0% | 0.0% | -28.5 | 30 | -33.0 | 87% | 5.3 | ❌ |
| ml_enhanced_JTOUSDT | COMMODITY | 18 | 5.6% | 1.0% | -31.0 | 15 | -33.7 | 100% | 4.9 | ❌ |
| BTC 4H RSI+MACD Confluence | CRYPTO | 22 | 9.1% | 2.5% | -32.0 | 30 | -38.6 | 100% | 22.0 | ❌ |
| st_bb_squeeze_expansion | CRYPTO | 34 | 0.0% | 0.0% | -40.4 | 30 | -50.6 | 100% | 12.4 | ❌ |
| unknown | EQUITY | 814 | 34.9% | 31.7% | 16.2 | 10 | -65.2 | 24% | 93.5 | ❌ |
| hs_lb_None | CRYPTO | 258 | 33.3% | 27.9% | -57.8 | 30 | -135.2 | 7% | 59.0 | ❌ |
| copy_hl_lb_None | COMMODITY | 349 | 27.8% | 23.4% | -164.5 | 15 | -216.8 | 6% | 113.6 | ❌ |
| enhanced_ml_A_xgboost | CRYPTO | 713 | 28.6% | 25.4% | -406.0 | 30 | -619.9 | 46% | 182.3 | ❌ |

## Survivors (after-cost net > 0 AND Wilson lb ≥ 50%)

| Strategy | Class | n | Paper WR | Wilson lb | After-cost ΣPnL | Picks/wk |
|---|---|---:|---:|---:|---:|---:|
| Multi-Timeframe Trend Alignment | CRYPTO | 51 | 82.4% | 69.7% | 116.7 | 23.6 |
| Extreme Fear Contrarian Buy | CRYPTO | 65 | 69.2% | 57.2% | 100.4 | 21.3 |
| MeanReversionBB | CRYPTO | 111 | 59.5% | 50.2% | 59.5 | 12.6 |
| VWAP Deviation Scalp | CRYPTO | 17 | 94.1% | 73.0% | 49.9 | 17.0 |
| AuditEnsemble_LONG | CRYPTO | 19 | 89.5% | 68.6% | 46.8 | 15.6 |
| basket_corr_gate_mut | CRYPTO | 14 | 92.9% | 68.5% | 25.4 | 14.0 |

## High Symbol Concentration Warning (≥80% in top-3 symbols)

| Strategy | Class | n | Top-3 Symbols | Concentration |
|---|---|---:|---|---:|
| Multi-Timeframe Trend Alignment | CRYPTO | 51 | ETHUSDT, BTCUSDT | 100% |
| Extreme Fear Contrarian Buy | CRYPTO | 65 | BTCUSDT, AVAXUSDT, SOLUSDT | 85% |
| VWAP Deviation Scalp | CRYPTO | 17 | DOGEUSDT, SOLUSDT, AVAXUSDT | 100% |
| AuditEnsemble_LONG | CRYPTO | 19 | BTCUSDT | 100% |
| st_fear_greed_contrarian | CRYPTO | 25 | APTUSDT, UNIUSDT, SOLUSDT | 84% |
| ml_enhanced_APTUSDT | COMMODITY | 10 | APTUSDT | 100% |
| inverse_ml_enhanced_ADAUSDT_15m_D | COMMODITY | 11 | ADAUSDT | 100% |
| ml_enhanced_CHZUSDT | COMMODITY | 10 | CHZUSDT | 100% |
| ml_enhanced_WLDUSDT | COMMODITY | 13 | WLDUSDT | 100% |
| Value + Quality | EQUITY | 11 | BNB-USD, BTC-USD, XRP-USD | 100% |
| Earnings Drift | EQUITY | 10 | WIF-USD, ETH-USD, LINK-USD | 90% |
| ml_enhanced_APEUSDT | COMMODITY | 14 | APEUSDT | 100% |
| ml_enhanced_ARBUSDT_1h_D_ensemble_stack | COMMODITY | 17 | ARBUSDT | 100% |
| gainer_momentum_streak_mut | CRYPTO | 10 | SEIUSDT, APTUSDT, BNBUSDT | 80% |
| ml_enhanced_TIAUSDT | COMMODITY | 11 | TIAUSDT | 100% |
| drawdown_recovery_rsi_sol | CRYPTO | 14 | SOLUSDT | 100% |
| Consecutive Beats | EQUITY | 16 | ETH-USD, WIF-USD, BTC-USD | 81% |
| ml_enhanced_TRXUSDT_4h_D_ensemble_stack | COMMODITY | 18 | TRXUSDT | 100% |
| MACD Momentum | CRYPTO | 10 | TRXUSDT | 100% |
| st_multi_day_momentum | CRYPTO | 16 | ARBUSDT, UNIUSDT, ATOMUSDT | 94% |
| ml_enhanced_TRXUSDT | COMMODITY | 15 | TRXUSDT | 100% |
| st_rsi_momentum_confluence | CRYPTO | 15 | APTUSDT, ADAUSDT, UNIUSDT | 87% |
| ml_enhanced_JTOUSDT | COMMODITY | 18 | JTOUSDT | 100% |
| BTC 4H RSI+MACD Confluence | CRYPTO | 22 | SOLUSDT, BTCUSDT, BNBUSDT | 100% |
| st_bb_squeeze_expansion | CRYPTO | 34 | TRXUSDT, BTCUSDT, DOGEUSDT | 100% |

_Generated: 2026-04-30T21:32:37Z_
