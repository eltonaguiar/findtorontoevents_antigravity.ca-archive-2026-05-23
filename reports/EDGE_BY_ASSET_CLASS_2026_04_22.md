# Edge diagnosis by asset class — 2026-04-22

**Source:** `audit_dashboard/data/dashboard_data.json` (`picks.recent_closed`, 3,500 rows).
**Method:** last-N window stats + strategy/symbol/direction/confidence-bucket drill-downs.
**Edge definition:** WR ≥ 45% AND PF ≥ 1.10 on n ≥ 30.
**Drag definition:** WR ≤ 25% AND PF ≤ 0.6 on n ≥ 30 (candidates to kill/invert).


## Overall (system-wide)

```json
{
  "total": {
    "n": 3500,
    "wins": 1643,
    "losses": 1800,
    "flat": 57,
    "wr": 0.4694,
    "wr_excl_flat": 0.4772,
    "pf": 1.5785,
    "mean_pnl_pct": 0.3237,
    "total_pnl_pct": 1133.104
  },
  "last_20_overall": {
    "n": 20,
    "wins": 10,
    "losses": 10,
    "flat": 0,
    "wr": 0.5,
    "wr_excl_flat": 0.5,
    "pf": 1.8344,
    "mean_pnl_pct": 0.5651,
    "total_pnl_pct": 11.302
  },
  "last_50_overall": {
    "n": 50,
    "wins": 26,
    "losses": 24,
    "flat": 0,
    "wr": 0.52,
    "wr_excl_flat": 0.52,
    "pf": 1.9853,
    "mean_pnl_pct": 0.6643,
    "total_pnl_pct": 33.2139
  },
  "last_100_overall": {
    "n": 100,
    "wins": 48,
    "losses": 52,
    "flat": 0,
    "wr": 0.48,
    "wr_excl_flat": 0.48,
    "pf": 1.8748,
    "mean_pnl_pct": 0.6411,
    "total_pnl_pct": 64.1086
  },
  "last_200_overall": {
    "n": 200,
    "wins": 91,
    "losses": 109,
    "flat": 0,
    "wr": 0.455,
    "wr_excl_flat": 0.455,
    "pf": 1.697,
    "mean_pnl_pct": 0.5259,
    "total_pnl_pct": 105.1867
  }
}
```


## Claim verification (status-based vs pnl-based WR)

| asset_class   |   window |   n_used |   strict_status_wr_pct |   status_wr_pct |   pnl_wr_pct |   profit_factor |   mean_pnl_pct |
|:--------------|---------:|---------:|-----------------------:|----------------:|-------------:|----------------:|---------------:|
| stocks        |       20 |       20 |                   65   |            65   |         65   |          4.7581 |         4.6011 |
| stocks        |      100 |      100 |                   73   |            73   |         73   |          4.556  |         3.3655 |
| stocks        |      200 |      200 |                   58   |            58   |         58   |          2.2259 |         1.7413 |
| forex         |       20 |       20 |                   50   |            50   |         50   |          1.3837 |         0.2177 |
| forex         |      100 |      100 |                   22   |            22   |         22   |          0.5646 |        -0.1945 |
| forex         |      200 |      200 |                   23   |            23   |         23   |          0.4528 |        -0.2192 |
| commodities   |       20 |       20 |                   90   |            90   |         90   |         21.5772 |         1.9969 |
| commodities   |      100 |      100 |                   65   |            65   |         65   |          6.2526 |         1.2336 |
| commodities   |      200 |      163 |                   54   |            54   |         54.6 |          3.3898 |         0.6929 |
| bonds         |       20 |       12 |                   41.7 |            41.7 |         50   |          0.6623 |        -0.1277 |
| bonds         |      100 |       12 |                   41.7 |            41.7 |         50   |          0.6623 |        -0.1277 |
| bonds         |      200 |       12 |                   41.7 |            41.7 |         50   |          0.6623 |        -0.1277 |
| etfs          |       20 |       20 |                   75   |            75   |         75   |          3.7949 |         1.092  |
| etfs          |      100 |       97 |                   56.7 |            58.8 |         58.8 |          1.4441 |         0.4396 |
| etfs          |      200 |       97 |                   56.7 |            58.8 |         58.8 |          1.4441 |         0.4396 |


## BOND — Window table (last-N)

| window   |   n |   wins |   losses |   flat |   wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-----:|---------------:|-------:|---------------:|----------------:|
| last_20  |  12 |      6 |        5 |      1 |  0.5 |         0.5455 | 0.6623 |        -0.1277 |         -1.5322 |
| last_50  |  12 |      6 |        5 |      1 |  0.5 |         0.5455 | 0.6623 |        -0.1277 |         -1.5322 |
| last_100 |  12 |      6 |        5 |      1 |  0.5 |         0.5455 | 0.6623 |        -0.1277 |         -1.5322 |
| last_200 |  12 |      6 |        5 |      1 |  0.5 |         0.5455 | 0.6623 |        -0.1277 |         -1.5322 |
| all_12   |  12 |      6 |        5 |      1 |  0.5 |         0.5455 | 0.6623 |        -0.1277 |         -1.5322 |


## BOND — Top strategies (by WR, min n=10, top 10)

_empty_


## BOND — Top symbols (by WR, min n=10, top 10)

_empty_


## BOND — Direction split

| signal_type   |   n |   wins |   losses |   wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-----:|-------:|---------------:|----------------:|
| LONG          |  12 |      6 |        5 |  0.5 | 0.6623 |        -0.1277 |         -1.5322 |


## BOND — Confidence buckets

_empty_


## BOND — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

_none found_


## BOND — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## COMMODITY — Window table (last-N)

| window   |   n |   wins |   losses |   flat |    wr |   wr_excl_flat |      pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|------:|---------------:|--------:|---------------:|----------------:|
| last_20  |  20 |     18 |        2 |      0 | 0.9   |         0.9    | 21.5772 |         1.9969 |         39.9383 |
| last_50  |  50 |     44 |        6 |      0 | 0.88  |         0.88   | 19.6219 |         1.9188 |         95.9402 |
| last_100 | 100 |     65 |       34 |      1 | 0.65  |         0.6566 |  6.2526 |         1.2336 |        123.359  |
| last_200 | 163 |     89 |       69 |      5 | 0.546 |         0.5633 |  3.3898 |         0.6929 |        112.941  |
| all_163  | 163 |     89 |       69 |      5 | 0.546 |         0.5633 |  3.3898 |         0.6929 |        112.941  |


## COMMODITY — Top strategies (by WR, min n=10, top 10)

| strategy                   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| cftc_cot_commercial_signal |  54 |     42 |       12 | 0.7778 | 4.5025 |         1.1221 |         60.5943 |
| cot_positioning            |  28 |     16 |       11 | 0.5714 | 5.0014 |         1.732  |         48.4958 |
| cta_golden_cross_200       |  26 |     11 |       14 | 0.4231 | 0.6398 |        -0.0008 |         -0.0201 |
| cta_cross_asset_tsmom      |  34 |     14 |       18 | 0.4118 | 1.599  |         0.0566 |          1.9248 |


## COMMODITY — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| CT=F     |  73 |     59 |       14 | 0.8082 | 9.2045 |         1.7915 |        130.781  |
| HG=F     |  27 |     11 |       15 | 0.4074 | 0.0438 |        -0.0289 |         -0.7792 |
| SI=F     |  13 |      5 |        6 | 0.3846 | 0.077  |        -0.2994 |         -3.8916 |
| GC=F     |  27 |     10 |       16 | 0.3704 | 0.0403 |        -0.0515 |         -1.3908 |


## COMMODITY — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| SHORT         | 113 |     72 |       39 | 0.6372 | 5.4442 |         1.0613 |        119.927  |
| LONG          |  50 |     17 |       30 | 0.34   | 0.6555 |        -0.1397 |         -6.9851 |


## COMMODITY — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| 0.50-0.60 |  42 |     16 |       24 | 0.381  | 0.7012 |        -0.0801 |
| 0.60-0.70 | 104 |     67 |       35 | 0.6442 | 5.449  |         1.066  |


## COMMODITY — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `symbol=CT=F` — n=73, WR=0.8082, PF=9.2045, mean_pnl=1.7915
- `strategy=cftc_cot_commercial_signal & confidence_bucket=0.60-0.70` — n=48, WR=0.8125, PF=5.3106, mean_pnl=1.2485
- `strategy=cftc_cot_commercial_signal & direction=SHORT` — n=51, WR=0.8039, PF=4.5218, mean_pnl=1.1886


## COMMODITY — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## CRYPTO — Window table (last-N)

| window   |    n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|-----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |   20 |      9 |       11 |      0 | 0.45   |         0.45   | 1.3756 |         0.2732 |          5.4633 |
| last_50  |   50 |     25 |       25 |      0 | 0.5    |         0.5    | 1.8183 |         0.5588 |         27.9396 |
| last_100 |  100 |     48 |       52 |      0 | 0.48   |         0.48   | 1.838  |         0.623  |         62.3019 |
| last_200 |  200 |     83 |      117 |      0 | 0.415  |         0.415  | 1.3587 |         0.2837 |         56.7439 |
| all_1514 | 1514 |    740 |      773 |      1 | 0.4888 |         0.4891 | 1.5697 |         0.4716 |        714.056  |


## CRYPTO — Top strategies (by WR, min n=10, top 10)

| strategy                                  |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:------------------------------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| st_fear_greed_contrarian                  | 109 |     81 |       28 | 0.7431 | 4.3966 |         0.7695 |         83.8809 |
| macd_rsi_m048                             |  18 |     13 |        5 | 0.7222 | 4.6769 |         3.3532 |         60.3573 |
| crypto_kalman_trend_residual_reversion_v1 |  20 |     13 |        7 | 0.65   | 2.4123 |         0.2999 |          5.9989 |
| claude_ml_moderate_mut                    |  63 |     38 |       25 | 0.6032 | 2.3488 |         0.8827 |         55.61   |
| crypto_mtf_ema_slope_alignment_v1         |  39 |     23 |       16 | 0.5897 | 2.028  |         0.2091 |          8.1551 |
| MomentumEMA                               |  17 |     10 |        7 | 0.5882 | 2.7497 |         0.9665 |         16.43   |
| multi_period_rsi_confluence_eth           |  19 |     11 |        8 | 0.5789 | 2.6497 |         0.3415 |          6.4893 |
| vwap_deviation_reversion_eth_v1           |  14 |      8 |        6 | 0.5714 | 2.4772 |         0.3625 |          5.0752 |
| ensemble                                  |  52 |     28 |       24 | 0.5385 | 2.2777 |         0.8715 |         45.3161 |
| st_rsi_vol_bounce                         |  15 |      8 |        7 | 0.5333 | 2.1801 |         0.3277 |          4.9151 |


## CRYPTO — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |      pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|--------:|---------------:|----------------:|
| UNIUSDT  |  11 |     10 |        1 | 0.9091 | 22.2105 |         1.8939 |         20.833  |
| SEIUSDT  |  34 |     27 |        7 | 0.7941 |  5.984  |         1.7536 |         59.621  |
| ZKUSDT   |  11 |      8 |        3 | 0.7273 |  3.5061 |         1.5787 |         17.3655 |
| HBARUSDT |  10 |      7 |        3 | 0.7    |  3.6027 |         1.351  |         13.5095 |
| SOL-USD  |  18 |     12 |        6 | 0.6667 |  2.6072 |         1.0537 |         18.9673 |
| ADA-USD  |  12 |      8 |        4 | 0.6667 |  2.8607 |         1.3292 |         15.9505 |
| SUIUSDT  |  47 |     29 |       18 | 0.617  |  1.579  |         0.4367 |         20.5257 |
| ETH-USD  |  13 |      8 |        5 | 0.6154 |  2.1842 |         0.929  |         12.0773 |
| STXUSDT  |  18 |     11 |        7 | 0.6111 |  0.741  |        -0.6091 |        -10.9644 |
| ONDOUSDT | 110 |     67 |       43 | 0.6091 |  3.9375 |         2.0739 |        228.126  |


## CRYPTO — Direction split

| signal_type   |    n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|-----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          | 1081 |    596 |      484 | 0.5513 | 2.103  |         0.8325 |         899.883 |
| SHORT         |  433 |    144 |      289 | 0.3326 | 0.5754 |        -0.4292 |        -185.827 |


## CRYPTO — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     | 364 |    183 |      181 | 0.5027 | 1.4579 |         0.4515 |
| 0.50-0.60 | 357 |    163 |      193 | 0.4566 | 1.4686 |         0.269  |
| 0.60-0.70 | 542 |    288 |      254 | 0.5314 | 1.7131 |         0.5597 |
| 0.70-0.80 | 130 |     49 |       81 | 0.3769 | 0.957  |        -0.0438 |
| 0.80-0.90 |  70 |     34 |       36 | 0.4857 | 2.3474 |         1.6174 |
| 0.90-1.00 |  51 |     23 |       28 | 0.451  | 1.8971 |         0.84   |


## CRYPTO — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `symbol=SEIUSDT` — n=34, WR=0.7941, PF=5.984, mean_pnl=1.7536
- `strategy=st_fear_greed_contrarian & direction=LONG` — n=109, WR=0.7431, PF=4.3966, mean_pnl=0.7695
- `strategy=st_fear_greed_contrarian & confidence_bucket=0.60-0.70` — n=109, WR=0.7431, PF=4.3966, mean_pnl=0.7695
- `symbol=ONDOUSDT` — n=110, WR=0.6091, PF=3.9375, mean_pnl=2.0739
- `strategy=luxalgo_confluence & direction=LONG` — n=86, WR=0.593, PF=2.5041, mean_pnl=0.8267
- `strategy=ensemble & confidence_bucket=0.60-0.70` — n=50, WR=0.56, PF=2.3829, mean_pnl=0.9376
- `strategy=claude_ml_moderate_mut & direction=LONG` — n=63, WR=0.6032, PF=2.3488, mean_pnl=0.8827
- `strategy=claude_ml_moderate_mut & confidence_bucket=0.60-0.70` — n=63, WR=0.6032, PF=2.3488, mean_pnl=0.8827
- `strategy=strong consensus (alpha_engine, ml_crypto_pred) & direction=LONG` — n=107, WR=0.5234, PF=2.2813, mean_pnl=1.3582
- `strategy=ensemble & direction=LONG` — n=52, WR=0.5385, PF=2.2777, mean_pnl=0.8715
- `strategy=unknown & direction=LONG` — n=153, WR=0.5294, PF=2.2435, mean_pnl=0.9544
- `symbol=LINKUSDT` — n=32, WR=0.5625, PF=2.1581, mean_pnl=0.6811
- `strategy=strong consensus (alpha_engine, ml_crypto_pred) & confidence_bucket=0.90-1.00` — n=30, WR=0.5, PF=2.0902, mean_pnl=1.1489
- `strategy=crypto_mtf_ema_slope_alignment_v1 & confidence_bucket=0.50-0.60` — n=39, WR=0.5897, PF=2.028, mean_pnl=0.2091
- `symbol=APTUSDT` — n=39, WR=0.5385, PF=2.0003, mean_pnl=0.8616


## CRYPTO — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## EQUITY — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |     13 |        7 |      0 | 0.65   |         0.65   | 4.7581 |         4.6011 |         92.0222 |
| last_50  |  50 |     32 |       18 |      0 | 0.64   |         0.64   | 3.1986 |         2.9541 |        147.707  |
| last_100 | 100 |     73 |       27 |      0 | 0.73   |         0.73   | 4.556  |         3.3655 |        336.552  |
| last_200 | 200 |    116 |       84 |      0 | 0.58   |         0.58   | 2.2259 |         1.7413 |        348.25   |
| all_277  | 277 |    158 |      116 |      3 | 0.5704 |         0.5766 | 1.972  |         1.2528 |        347.022  |


## EQUITY — Top strategies (by WR, min n=10, top 10)

| strategy                |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:------------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| donchian-stock-breakout |  14 |     11 |        3 | 0.7857 | 7.1335 |         6.2463 |         87.4482 |
| vol-contraction-scout   |  13 |     10 |        3 | 0.7692 | 5.3616 |         3.1652 |         41.1479 |
| rs-breakout-scout       |  21 |     16 |        5 | 0.7619 | 6.8886 |         3.0738 |         64.5492 |
| price-accel-scout       |  12 |      8 |        4 | 0.6667 | 5.5233 |         3.4351 |         41.2212 |
| quality-minus-junk      |  18 |     11 |        7 | 0.6111 | 1.4354 |         0.4836 |          8.7041 |
| stocks_rsi2_pullback    |  36 |     20 |       16 | 0.5556 | 1.1924 |         0.1846 |          6.6462 |
| quality-momentum-scout  |  10 |      5 |        5 | 0.5    | 0.98   |        -0.0337 |         -0.337  |
| rsi-divergence-scout    |  10 |      5 |        5 | 0.5    | 2.5622 |         1.9905 |         19.9051 |


## EQUITY — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| AMZN     |  13 |     10 |        3 | 0.7692 | 5.0636 |         2.2901 |         29.7714 |
| CVX      |  17 |     13 |        4 | 0.7647 | 2.6766 |         1.0512 |         17.8697 |
| GOOGL    |  14 |     10 |        4 | 0.7143 | 3.2548 |         1.8453 |         25.8338 |
| RIOT     |  14 |      9 |        5 | 0.6429 | 5.025  |         4.6878 |         65.6295 |
| AMD      |  30 |     19 |       11 | 0.6333 | 2.9843 |         2.6676 |         80.0292 |
| XOM      |  21 |     13 |        8 | 0.619  | 1.119  |         0.1701 |          3.5712 |
| SOXX     |  16 |      9 |        7 | 0.5625 | 2.4912 |         1.7987 |         28.7794 |
| AAPL     |  18 |      9 |        9 | 0.5    | 0.9438 |        -0.0637 |         -1.1467 |
| COIN     |  10 |      5 |        5 | 0.5    | 1.3325 |         1.0431 |         10.4314 |
| META     |  10 |      5 |        5 | 0.5    | 2.1467 |         1.4084 |         14.0836 |


## EQUITY — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          | 273 |    158 |      113 | 0.5788 | 1.9923 |         1.2845 |        350.658  |
| SHORT         |   4 |      0 |        3 | 0      | 0      |        -0.9091 |         -3.6365 |


## EQUITY — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     | 148 |     94 |       54 | 0.6351 | 2.6911 |         2.1746 |
| 0.50-0.60 |  47 |     16 |       31 | 0.3404 | 0.7993 |        -0.3914 |
| 0.60-0.70 |  59 |     34 |       25 | 0.5763 | 1.7643 |         0.7989 |
| 0.70-0.80 |  14 |     10 |        1 | 0.7143 | 3.01   |         0.3731 |


## EQUITY — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `symbol=AMD` — n=30, WR=0.6333, PF=2.9843, mean_pnl=2.6676
- `strategy=stocks_rsi2_pullback & confidence_bucket=0.60-0.70` — n=35, WR=0.5714, PF=1.1932, mean_pnl=0.1906
- `strategy=stocks_rsi2_pullback & direction=LONG` — n=36, WR=0.5556, PF=1.1924, mean_pnl=0.1846


## EQUITY — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## ETF — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |     15 |        5 |      0 | 0.75   |         0.75   | 3.7949 |         1.092  |         21.841  |
| last_50  |  50 |     39 |       11 |      0 | 0.78   |         0.78   | 4.4174 |         1.6985 |         84.9239 |
| last_100 |  97 |     57 |       39 |      1 | 0.5876 |         0.5938 | 1.4441 |         0.4396 |         42.6427 |
| last_200 |  97 |     57 |       39 |      1 | 0.5876 |         0.5938 | 1.4441 |         0.4396 |         42.6427 |
| all_97   |  97 |     57 |       39 |      1 | 0.5876 |         0.5938 | 1.4441 |         0.4396 |         42.6427 |


## ETF — Top strategies (by WR, min n=10, top 10)

| strategy               |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:-----------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| intermarket-flow-scout |  15 |     10 |        5 | 0.6667 | 2.1224 |         0.8702 |         13.0533 |
| quality-minus-junk     |  12 |      6 |        6 | 0.5    | 1.0514 |         0.0734 |          0.881  |


## ETF — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| XLK      |  12 |     10 |        2 | 0.8333 | 6.3629 |         2.2568 |         27.082  |
| QQQ      |  18 |     14 |        4 | 0.7778 | 4.2938 |         1.208  |         21.7437 |
| SPY      |  13 |      7 |        6 | 0.5385 | 1.2705 |         0.2036 |          2.6471 |
| XLE      |  15 |      8 |        7 | 0.5333 | 1.1532 |         0.234  |          3.51   |
| IWM      |  17 |      8 |        9 | 0.4706 | 0.5209 |        -0.5516 |         -9.3768 |
| GLD      |  11 |      4 |        7 | 0.3636 | 0.6462 |        -0.5663 |         -6.229  |


## ETF — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          |  97 |     57 |       39 | 0.5876 | 1.4441 |         0.4396 |         42.6427 |


## ETF — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     |  47 |     28 |       19 | 0.5957 | 1.5967 |         0.6785 |
| 0.50-0.60 |  27 |     12 |       15 | 0.4444 | 0.7115 |        -0.2985 |
| 0.60-0.70 |  13 |     10 |        2 | 0.7692 | 3.9629 |         1.4567 |


## ETF — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

_none found_


## ETF — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## FOREX — Window table (last-N)

| window   |    n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|-----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |   20 |     10 |       10 |      0 | 0.5    |         0.5    | 1.3837 |         0.2177 |          4.3544 |
| last_50  |   50 |     18 |       32 |      0 | 0.36   |         0.36   | 1.0475 |         0.0207 |          1.0353 |
| last_100 |  100 |     22 |       78 |      0 | 0.22   |         0.22   | 0.5646 |        -0.1945 |        -19.4467 |
| last_200 |  200 |     46 |      154 |      0 | 0.23   |         0.23   | 0.4528 |        -0.2192 |        -43.8467 |
| all_1433 | 1433 |    590 |      797 |     46 | 0.4117 |         0.4254 | 0.5896 |        -0.0574 |        -82.2057 |


## FOREX — Top strategies (by WR, min n=10, top 10)

| strategy                           |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:-----------------------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| fx_smart_forex_rsi2_mean_reversion |  16 |     11 |        4 | 0.6875 | 5.9911 |         0.189  |          3.0246 |
| cta_fx_multifactor                 |  14 |      9 |        5 | 0.6429 | 0.1096 |        -0.0298 |         -0.4167 |
| non_crypto_consensus               | 114 |     64 |       46 | 0.5614 | 1.5515 |         0.0003 |          0.0289 |
| MeanReversionBB                    |  15 |      8 |        7 | 0.5333 | 1.6257 |         0.37   |          5.55   |
| forex-rsi-ema-scout                |  19 |     10 |        9 | 0.5263 | 1.5699 |         0.1605 |          3.0504 |
| forex_rsi2_mean_reversion          | 665 |    288 |      357 | 0.4331 | 0.9091 |        -0.0077 |         -5.0934 |
| myfxbook_retail_contrarian         | 318 |    136 |      174 | 0.4277 | 0.3556 |        -0.1086 |        -34.5436 |
| fx_smart_carry_trade_momentum      |  40 |     17 |       23 | 0.425  | 1.4319 |         0.0426 |          1.7037 |
| cta_cross_asset_tsmom              |  27 |     10 |       15 | 0.3704 | 0.5031 |        -0.0223 |         -0.6025 |
| unknown                            |  15 |      5 |       10 | 0.3333 | 0.4688 |        -0.1347 |         -2.0202 |


## FOREX — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| USDCHF=X |  80 |     53 |       24 | 0.6625 | 2.3323 |         0.0587 |          4.6951 |
| GBPUSD=X |  61 |     35 |       23 | 0.5738 | 0.9065 |        -0.0067 |         -0.4073 |
| EURGBP=X | 105 |     55 |       46 | 0.5238 | 4.1277 |         0.0238 |          2.4984 |
| AUDUSD=X | 108 |     56 |       47 | 0.5185 | 2.1054 |         0.0701 |          7.5758 |
| EURUSD=X |  69 |     35 |       30 | 0.5072 | 1.4498 |         0.0168 |          1.1574 |
| NZDUSD=X | 148 |     60 |       84 | 0.4054 | 0.9956 |        -0.0007 |         -0.1099 |
| USDCAD=X | 109 |     43 |       62 | 0.3945 | 1.9062 |         0.0393 |          4.2819 |
| CADJPY=X | 114 |     43 |       67 | 0.3772 | 0.1992 |        -0.1001 |        -11.4109 |
| USDJPY=X | 144 |     52 |       84 | 0.3611 | 0.3188 |        -0.1595 |        -22.9749 |
| GBPJPY=X | 162 |     56 |      104 | 0.3457 | 0.3349 |        -0.1173 |        -19.0068 |


## FOREX — Direction split

| signal_type   |   n |   wins |   losses |     wr |    pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|------:|---------------:|----------------:|
| LONG          | 801 |    263 |      512 | 0.3283 | 0.385 |        -0.14   |       -112.101  |
| SHORT         | 632 |    327 |      285 | 0.5174 | 2.656 |         0.0473 |         29.8957 |


## FOREX — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     |  55 |     24 |       31 | 0.4364 | 1.319  |         0.1083 |
| 0.50-0.60 | 181 |     62 |      118 | 0.3425 | 0.3709 |        -0.1618 |
| 0.60-0.70 | 389 |    150 |      223 | 0.3856 | 0.2966 |        -0.1136 |
| 0.70-0.80 | 709 |    301 |      385 | 0.4245 | 0.7642 |        -0.0237 |
| 0.80-0.90 |  76 |     38 |       33 | 0.5    | 0.0914 |        -0.0059 |
| 0.90-1.00 |  23 |     15 |        7 | 0.6522 | 4.5924 |         0.1094 |


## FOREX — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `symbol=EURGBP=X` — n=105, WR=0.5238, PF=4.1277, mean_pnl=0.0238
- `strategy=forex_rsi2_mean_reversion & direction=SHORT` — n=346, WR=0.4855, PF=2.4288, mean_pnl=0.0482
- `symbol=USDCHF=X` — n=80, WR=0.6625, PF=2.3323, mean_pnl=0.0587
- `symbol=AUDUSD=X` — n=108, WR=0.5185, PF=2.1054, mean_pnl=0.0701
- `strategy=non_crypto_consensus & direction=SHORT` — n=87, WR=0.5977, PF=2.0314, mean_pnl=0.0004
- `strategy=non_crypto_consensus & confidence_bucket=0.80-0.90` — n=59, WR=0.5593, PF=1.7157, mean_pnl=0.0002
- `symbol=EURUSD=X` — n=69, WR=0.5072, PF=1.4498, mean_pnl=0.0168
- `strategy=non_crypto_consensus & confidence_bucket=0.70-0.80` — n=50, WR=0.56, PF=1.1502, mean_pnl=0.0001


## FOREX — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

- `strategy=forex_carry_momentum & direction=LONG` — n=141, WR=0.0922, PF=0.1022, mean_pnl=-0.3854


## UNKNOWN — Window table (last-N)

| window   |   n |   wins |   losses |   flat |   wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-----:|---------------:|-------:|---------------:|----------------:|
| last_20  |   4 |      3 |        1 |      0 | 0.75 |           0.75 | 5.0178 |         0.0451 |          0.1804 |
| last_50  |   4 |      3 |        1 |      0 | 0.75 |           0.75 | 5.0178 |         0.0451 |          0.1804 |
| last_100 |   4 |      3 |        1 |      0 | 0.75 |           0.75 | 5.0178 |         0.0451 |          0.1804 |
| last_200 |   4 |      3 |        1 |      0 | 0.75 |           0.75 | 5.0178 |         0.0451 |          0.1804 |
| all_4    |   4 |      3 |        1 |      0 | 0.75 |           0.75 | 5.0178 |         0.0451 |          0.1804 |


## UNKNOWN — Top strategies (by WR, min n=10, top 10)

_empty_


## UNKNOWN — Top symbols (by WR, min n=10, top 10)

_empty_


## UNKNOWN — Direction split

| signal_type   |   n |   wins |   losses |   wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-----:|-------:|---------------:|----------------:|
| LONG          |   4 |      3 |        1 | 0.75 | 5.0178 |         0.0451 |          0.1804 |


## UNKNOWN — Confidence buckets

_empty_


## UNKNOWN — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

_none found_


## UNKNOWN — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_
