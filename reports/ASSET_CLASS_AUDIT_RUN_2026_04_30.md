
## Inputs
- payload: E:\findtorontoevents_antigravity.ca\audit_dashboard\data\dashboard_data.json
- recent_closed rows: 3500
- active_raw rows: 173

## Closed Performance By Asset Class
| Asset Class | n | WR | PF | Sum PnL% |
|---|---:|---:|---:|---:|
| CRYPTO | 1524 | 40.5% | 1.042 | 51.585 |
| FOREX | 786 | 50.9% | 1.559 | 15.935 |
| COMMODITY | 660 | 42.7% | 0.970 | -4.041 |
| EQUITY | 422 | 50.0% | 1.256 | 176.387 |
| ETF | 83 | 51.8% | 1.131 | 12.891 |
| BOND | 20 | 50.0% | 1.720 | 3.411 |
| UNKNOWN | 3 | 100.0% | inf | 0.225 |
| FUTURES | 2 | 100.0% | inf | 0.001 |

## Recent Windows
| Asset Class | Window | n | WR | PF | Sum PnL% |
|---|---:|---:|---:|---:|---:|
| BOND | 30 | 20 | 50.0% | 1.720 | 3.411 |
| BOND | 100 | 20 | 50.0% | 1.720 | 3.411 |
| BOND | 250 | 20 | 50.0% | 1.720 | 3.411 |
| COMMODITY | 30 | 30 | 43.3% | 1.820 | 13.743 |
| COMMODITY | 100 | 100 | 43.0% | 1.462 | 16.903 |
| COMMODITY | 250 | 250 | 43.2% | 1.101 | 7.693 |
| CRYPTO | 30 | 30 | 40.0% | 0.701 | -16.512 |
| CRYPTO | 100 | 100 | 46.0% | 1.071 | 7.090 |
| CRYPTO | 250 | 250 | 43.6% | 1.074 | 18.329 |
| EQUITY | 30 | 30 | 33.3% | 0.865 | -11.222 |
| EQUITY | 100 | 100 | 43.0% | 1.002 | 0.359 |
| EQUITY | 250 | 250 | 48.4% | 1.147 | 61.382 |
| ETF | 30 | 30 | 36.7% | 0.456 | -21.454 |
| ETF | 100 | 83 | 51.8% | 1.131 | 12.891 |
| ETF | 250 | 83 | 51.8% | 1.131 | 12.891 |
| FOREX | 30 | 30 | 60.0% | 2.474 | 1.046 |
| FOREX | 100 | 100 | 50.0% | 1.088 | 0.334 |
| FOREX | 250 | 250 | 50.8% | 1.862 | 9.336 |
| FUTURES | 30 | 2 | 100.0% | inf | 0.001 |
| FUTURES | 100 | 2 | 100.0% | inf | 0.001 |
| FUTURES | 250 | 2 | 100.0% | inf | 0.001 |
| UNKNOWN | 30 | 3 | 100.0% | inf | 0.225 |
| UNKNOWN | 100 | 3 | 100.0% | inf | 0.225 |
| UNKNOWN | 250 | 3 | 100.0% | inf | 0.225 |

## Top Strategy Pockets (min n=12, positive aggregate PnL)
| Asset Class | Strategy | Direction | n | WR | PF | Sum PnL% |
|---|---|---|---:|---:|---:|---:|
| COMMODITY | cftc_cot_commercial_signal | SHORT | 24 | 66.7% | 2.991 | 30.407 |
| CRYPTO | atr_percentile_gate | LONG | 22 | 95.5% | 13.510 | 9.269 |
| CRYPTO | mega_mutation_macd_rsi_m048 | LONG | 15 | 86.7% | 10.040 | 67.772 |
| CRYPTO | MeanReversionBB | SHORT | 17 | 64.7% | 3.248 | 22.840 |
| CRYPTO | vwap_deviation_reversion_sol_v1 | SHORT | 12 | 66.7% | 2.722 | 6.072 |
| CRYPTO | claude_ml_moderate_mut | LONG | 39 | 59.0% | 2.307 | 31.550 |
| EQUITY | rs-breakout-scout | LONG | 18 | 77.8% | 6.700 | 46.464 |
| EQUITY | Breakout Momentum | LONG | 38 | 57.9% | 1.528 | 31.140 |
| EQUITY | quality-minus-junk | LONG | 18 | 61.1% | 1.435 | 8.704 |
| EQUITY | Bollinger MR | LONG | 58 | 44.8% | 1.309 | 25.110 |
| EQUITY | stocks_rsi2_pullback | LONG | 38 | 55.3% | 1.148 | 4.677 |
| ETF | intermarket-flow-scout | LONG | 12 | 58.3% | 1.771 | 8.963 |
| ETF | quality-minus-junk | LONG | 12 | 50.0% | 1.051 | 0.881 |
| FOREX | cta_cross_asset_tsmom | SHORT | 26 | 69.2% | 9.597 | 3.499 |
| FOREX | fx_smart_carry_trade_momentum | LONG | 18 | 50.0% | 3.086 | 1.300 |
| FOREX | non_crypto_consensus | SHORT | 84 | 58.3% | 1.525 | 0.017 |
| FOREX | forex_rsi2_mean_reversion | LONG | 219 | 48.9% | 1.395 | 2.890 |
| FOREX | cta_cross_asset_tsmom | LONG | 36 | 44.4% | 1.299 | 0.899 |

## Field Separation (rank-tertiles)
| Asset Class | Field | Bucket | n | WR | PF | Sum PnL% |
|---|---|---|---:|---:|---:|---:|
| EQUITY | trust_score | low | 140 | 37.1% | 0.596 | -122.872 |
| EQUITY | trust_score | mid | 141 | 48.9% | 1.339 | 77.715 |
| EQUITY | trust_score | high | 141 | 63.8% | 2.417 | 221.543 |
| EQUITY | strat_fwd_wr | low | 140 | 26.4% | 0.479 | -197.591 |
| EQUITY | strat_fwd_wr | mid | 141 | 51.1% | 1.485 | 95.376 |
| EQUITY | strat_fwd_wr | high | 141 | 72.3% | 3.443 | 278.601 |
| EQUITY | strat_fwd_pf | low | 135 | 28.1% | 0.373 | -214.051 |
| EQUITY | strat_fwd_pf | mid | 135 | 57.0% | 1.486 | 89.380 |
| EQUITY | strat_fwd_pf | high | 136 | 60.3% | 3.023 | 278.150 |
| EQUITY | confidence | low | 140 | 50.7% | 1.418 | 105.216 |
| EQUITY | confidence | mid | 141 | 41.1% | 0.926 | -18.103 |
| EQUITY | confidence | high | 141 | 58.2% | 1.463 | 89.273 |
| ETF | trust_score | low | 27 | 25.9% | 0.510 | -23.438 |
| ETF | trust_score | mid | 28 | 57.1% | 1.473 | 13.546 |
| ETF | trust_score | high | 28 | 71.4% | 2.023 | 22.783 |
| ETF | strat_fwd_wr | low | 27 | 22.2% | 0.290 | -31.939 |
| ETF | strat_fwd_wr | mid | 28 | 53.6% | 1.325 | 12.809 |
| ETF | strat_fwd_wr | high | 28 | 78.6% | 3.247 | 32.022 |
| ETF | strat_fwd_pf | low | 26 | 34.6% | 0.290 | -26.465 |
| ETF | strat_fwd_pf | mid | 26 | 61.5% | 1.852 | 20.722 |
| ETF | strat_fwd_pf | high | 27 | 51.9% | 1.209 | 7.742 |
| ETF | confidence | low | 27 | 77.8% | 2.842 | 42.960 |
| ETF | confidence | mid | 28 | 17.9% | 0.271 | -37.570 |
| ETF | confidence | high | 28 | 60.7% | 1.315 | 7.501 |
| FOREX | trust_score | low | 262 | 42.7% | 0.625 | -4.177 |
| FOREX | trust_score | mid | 262 | 51.1% | 1.283 | 2.144 |
| FOREX | trust_score | high | 262 | 58.8% | 2.831 | 17.969 |
| FOREX | strat_fwd_wr | low | 262 | 42.4% | 0.172 | -8.689 |
| FOREX | strat_fwd_wr | mid | 262 | 50.4% | 1.764 | 6.401 |
| FOREX | strat_fwd_wr | high | 262 | 59.9% | 2.889 | 18.224 |
| FOREX | strat_fwd_pf | low | 259 | 54.4% | 1.567 | 7.638 |
| FOREX | strat_fwd_pf | mid | 260 | 46.5% | 1.160 | 1.068 |
| FOREX | strat_fwd_pf | high | 260 | 50.4% | 1.712 | 5.961 |
| FOREX | confidence | low | 262 | 50.4% | 1.467 | 7.616 |
| FOREX | confidence | mid | 262 | 51.5% | 3.258 | 6.827 |
| FOREX | confidence | high | 262 | 50.8% | 1.162 | 1.493 |
| COMMODITY | trust_score | low | 220 | 42.7% | 0.156 | -47.224 |
| COMMODITY | trust_score | mid | 220 | 36.8% | 0.243 | -6.337 |
| COMMODITY | trust_score | high | 220 | 48.6% | 1.703 | 49.520 |
| COMMODITY | strat_fwd_wr | low | 220 | 38.6% | 0.231 | -45.390 |
| COMMODITY | strat_fwd_wr | mid | 220 | 41.8% | 0.434 | -2.487 |
| COMMODITY | strat_fwd_wr | high | 220 | 47.7% | 1.614 | 43.836 |
| COMMODITY | strat_fwd_pf | low | 219 | 41.6% | 0.012 | -50.563 |
| COMMODITY | strat_fwd_pf | mid | 219 | 37.4% | 0.428 | -10.407 |
| COMMODITY | strat_fwd_pf | high | 220 | 48.6% | 1.867 | 56.787 |
| COMMODITY | confidence | low | 220 | 36.4% | 0.937 | -3.768 |
| COMMODITY | confidence | mid | 220 | 47.7% | 0.704 | -8.554 |
| COMMODITY | confidence | high | 220 | 44.1% | 1.179 | 8.282 |
| CRYPTO | trust_score | low | 508 | 29.9% | 0.776 | -76.361 |
| CRYPTO | trust_score | mid | 508 | 39.6% | 0.817 | -93.887 |
| CRYPTO | trust_score | high | 508 | 52.0% | 1.608 | 221.833 |
| CRYPTO | strat_fwd_wr | low | 508 | 27.4% | 0.486 | -173.501 |
| CRYPTO | strat_fwd_wr | mid | 508 | 41.1% | 0.992 | -3.659 |
| CRYPTO | strat_fwd_wr | high | 508 | 53.0% | 1.565 | 228.745 |
| CRYPTO | strat_fwd_pf | low | 496 | 29.6% | 0.521 | -210.175 |
| CRYPTO | strat_fwd_pf | mid | 496 | 41.1% | 1.036 | 11.984 |
| CRYPTO | strat_fwd_pf | high | 497 | 49.7% | 1.545 | 228.252 |
| CRYPTO | confidence | low | 508 | 44.5% | 0.984 | -5.826 |
| CRYPTO | confidence | mid | 508 | 40.6% | 1.319 | 100.097 |
| CRYPTO | confidence | high | 508 | 36.4% | 0.923 | -42.685 |

## Active Raw Mix
| Asset Class | Active Raw | Top Strategies |
|---|---:|---|
| CRYPTO | 118 | enhanced_ml_A_xgboost (24), luxalgo_confluence (6), tsmom_volscaled (5), MeanReversionBB (4), prediction_market_consensus (3) |
| EQUITY | 25 | regime_terminal (9), smart_money_consensus (4), stocks_rsi2_pullback (4), moderate consensus (smart_money, alpha_engine) (2), super signal (strong) via alpha_engine (1) |
| FOREX | 14 | non_crypto_consensus (7), forex_rsi2_mean_reversion (4), regime_terminal (2), fx_smart_forex_rsi2_mean_reversion (1) |
| COMMODITY | 7 | non_crypto_consensus (4), cftc_cot_commercial_signal (3) |
| SPORTS | 4 | value_bet (4) |
| ETF | 3 | super signal (strong) via kimi (2), adx-trend-scout (1) |
| FUTURES | 2 | futures_connors_rsi2 (2) |

## UEPS / PEAD Status
- ueps_picks.generated_at: 2026-04-30T01:25:45.022199+00:00
- ueps summary: {'n_long': 30, 'n_short': 0, 'n_swing': 0}
- active_picks rows: 187
- active long_term_value rows: 0
- active PEAD-like rows: 0
- recent_closed PEAD-like rows: 8
- PEAD-like closed strategies: ['post-earnings-rev-scout']

Done.
