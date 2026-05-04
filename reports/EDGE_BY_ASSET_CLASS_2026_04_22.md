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
    "wins": 1506,
    "losses": 1936,
    "flat": 58,
    "wr": 0.4303,
    "wr_excl_flat": 0.4375,
    "pf": 1.0217,
    "mean_pnl_pct": 0.0158,
    "total_pnl_pct": 55.3244
  },
  "last_20_overall": {
    "n": 20,
    "wins": 14,
    "losses": 6,
    "flat": 0,
    "wr": 0.7,
    "wr_excl_flat": 0.7,
    "pf": 10.1769,
    "mean_pnl_pct": 1.6286,
    "total_pnl_pct": 32.5715
  },
  "last_50_overall": {
    "n": 50,
    "wins": 30,
    "losses": 20,
    "flat": 0,
    "wr": 0.6,
    "wr_excl_flat": 0.6,
    "pf": 3.9244,
    "mean_pnl_pct": 1.2376,
    "total_pnl_pct": 61.8809
  },
  "last_100_overall": {
    "n": 100,
    "wins": 54,
    "losses": 46,
    "flat": 0,
    "wr": 0.54,
    "wr_excl_flat": 0.54,
    "pf": 2.0051,
    "mean_pnl_pct": 0.574,
    "total_pnl_pct": 57.3988
  },
  "last_200_overall": {
    "n": 200,
    "wins": 100,
    "losses": 100,
    "flat": 0,
    "wr": 0.5,
    "wr_excl_flat": 0.5,
    "pf": 1.6422,
    "mean_pnl_pct": 0.3982,
    "total_pnl_pct": 79.635
  }
}
```


## Claim verification (status-based vs pnl-based WR)

| asset_class   |   window |   n_used |   strict_status_wr_pct |   status_wr_pct |   pnl_wr_pct |   profit_factor |   mean_pnl_pct |
|:--------------|---------:|---------:|-----------------------:|----------------:|-------------:|----------------:|---------------:|
| stocks        |       20 |       20 |                   85   |            85   |         85   |          7.314  |         3.5807 |
| stocks        |      100 |      100 |                   70   |            70   |         70   |          3.4877 |         2.5168 |
| stocks        |      200 |      200 |                   52   |            52   |         53   |          1.5652 |         0.8856 |
| forex         |       20 |       20 |                   40   |            40   |         40   |          2.0092 |         0.1788 |
| forex         |      100 |      100 |                   48   |            48   |         48   |          2.0818 |         0.0387 |
| forex         |      200 |      200 |                   50   |            50   |         50   |          1.6838 |         0.0172 |
| commodities   |       20 |       20 |                   70   |            70   |         70   |          2.7972 |         0.0378 |
| commodities   |      100 |      100 |                   54   |            54   |         54   |          1.9335 |         0.0064 |
| commodities   |      200 |      200 |                   49   |            49   |         49   |          1.5386 |         0.003  |
| bonds         |       20 |       17 |                   47.1 |            47.1 |         47.1 |          1.6005 |         0.1673 |
| bonds         |      100 |       17 |                   47.1 |            47.1 |         47.1 |          1.6005 |         0.1673 |
| bonds         |      200 |       17 |                   47.1 |            47.1 |         47.1 |          1.6005 |         0.1673 |
| etfs          |       20 |       20 |                   85   |            85   |         85   |          6.9059 |         2.2212 |
| etfs          |      100 |       77 |                   48.1 |            50.6 |         51.9 |          1.1003 |         0.1197 |
| etfs          |      200 |       77 |                   48.1 |            50.6 |         51.9 |          1.1003 |         0.1197 |


## BOND — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  17 |      8 |        8 |      1 | 0.4706 |            0.5 | 1.6005 |         0.1673 |           2.844 |
| last_50  |  17 |      8 |        8 |      1 | 0.4706 |            0.5 | 1.6005 |         0.1673 |           2.844 |
| last_100 |  17 |      8 |        8 |      1 | 0.4706 |            0.5 | 1.6005 |         0.1673 |           2.844 |
| last_200 |  17 |      8 |        8 |      1 | 0.4706 |            0.5 | 1.6005 |         0.1673 |           2.844 |
| all_17   |  17 |      8 |        8 |      1 | 0.4706 |            0.5 | 1.6005 |         0.1673 |           2.844 |


## BOND — Top strategies (by WR, min n=10, top 10)

_empty_


## BOND — Top symbols (by WR, min n=10, top 10)

_empty_


## BOND — Direction split

| signal_type   |   n |   wins |   losses |     wr |      pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|--------:|---------------:|----------------:|
| LONG          |   9 |      4 |        5 | 0.4444 |  0.5374 |        -0.2332 |         -2.0988 |
| SHORT         |   8 |      4 |        3 | 0.5    | 25.9008 |         0.6179 |          4.9428 |


## BOND — Confidence buckets

_empty_


## BOND — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

_none found_


## BOND — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## COMMODITY — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |     14 |        6 |      0 | 0.7    |         0.7    | 2.7972 |         0.0378 |          0.7552 |
| last_50  |  50 |     29 |       21 |      0 | 0.58   |         0.58   | 2.3204 |         0.0138 |          0.6916 |
| last_100 | 100 |     54 |       46 |      0 | 0.54   |         0.54   | 1.9335 |         0.0064 |          0.6355 |
| last_200 | 200 |     98 |       98 |      4 | 0.49   |         0.5    | 1.5386 |         0.003  |          0.6026 |
| all_589  | 589 |    251 |      320 |     18 | 0.4261 |         0.4396 | 1.0856 |         0.0115 |          6.7752 |


## COMMODITY — Top strategies (by WR, min n=10, top 10)

| strategy                    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:----------------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| futures_momentum            | 465 |    205 |      247 | 0.4409 | 1.3024 |         0.0362 |         16.8362 |
| cta_cross_asset_tsmom       |  32 |     13 |       17 | 0.4062 | 1.5983 |         0.0595 |          1.9048 |
| cta_golden_cross_200        |  25 |     10 |       14 | 0.4    | 0.6147 |        -0.0009 |         -0.0215 |
| cta_commodity_momentum_term |  46 |     17 |       28 | 0.3696 | 0.0247 |        -0.0932 |         -4.2891 |


## COMMODITY — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| PL=F     | 135 |     61 |       72 | 0.4519 | 1.2747 |         0.0352 |          4.7525 |
| HG=F     | 147 |     66 |       78 | 0.449  | 2.1729 |         0.0528 |          7.7671 |
| SI=F     | 181 |     80 |       97 | 0.442  | 0.8371 |        -0.0247 |         -4.4658 |
| GC=F     |  91 |     36 |       53 | 0.3956 | 0.9529 |        -0.0058 |         -0.5234 |


## COMMODITY — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          | 306 |    136 |      160 | 0.4444 | 1.131  |         0.0068 |          2.0917 |
| SHORT         | 283 |    115 |      160 | 0.4064 | 1.0741 |         0.0165 |          4.6835 |


## COMMODITY — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| 0.50-0.60 |  30 |     10 |       18 | 0.3333 | 0.1986 |        -0.0046 |
| 0.60-0.70 | 184 |     59 |      118 | 0.3207 | 0.4273 |        -0.0743 |
| 0.70-0.80 | 371 |    180 |      182 | 0.4852 | 1.341  |         0.0463 |


## COMMODITY — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `strategy=futures_momentum & direction=LONG` — n=220, WR=0.4636, PF=3.9383, mean_pnl=0.0161
- `strategy=futures_momentum & confidence_bucket=0.70-0.80` — n=367, WR=0.485, PF=1.4079, mean_pnl=0.0534
- `symbol=PL=F` — n=135, WR=0.4519, PF=1.2747, mean_pnl=0.0352


## COMMODITY — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## CRYPTO — Window table (last-N)

| window   |    n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|-----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |   20 |      9 |       11 |      0 | 0.45   |         0.45   | 1.5383 |         0.2395 |          4.7901 |
| last_50  |   50 |     28 |       22 |      0 | 0.56   |         0.56   | 2.6312 |         0.8208 |         41.0409 |
| last_100 |  100 |     49 |       51 |      0 | 0.49   |         0.49   | 1.7388 |         0.4133 |         41.3296 |
| last_200 |  200 |     94 |      106 |      0 | 0.47   |         0.47   | 1.4429 |         0.2748 |         54.9515 |
| all_1650 | 1650 |    615 |     1032 |      3 | 0.3727 |         0.3734 | 0.8841 |        -0.1182 |       -195.064  |


## CRYPTO — Top strategies (by WR, min n=10, top 10)

| strategy                                        |   n |   wins |   losses |     wr |      pf |   mean_pnl_pct |   total_pnl_pct |
|:------------------------------------------------|----:|-------:|---------:|-------:|--------:|---------------:|----------------:|
| mega_mutation_macd_rsi_m048                     |  10 |      9 |        1 | 0.9    | 21.7148 |         5.3102 |         53.1023 |
| multi_period_rsi_confluence_eth                 |  11 |      9 |        2 | 0.8182 |  5.2423 |         0.817  |          8.9869 |
| keltner_compression_expansion_eth_v1            |  14 |     10 |        4 | 0.7143 |  2.789  |         0.3974 |          5.5634 |
| claude_ml_moderate_mut                          |  19 |     13 |        6 | 0.6842 |  3.0927 |         1.1763 |         22.35   |
| vwap_deviation_reversion_eth_v1                 |  17 |     11 |        6 | 0.6471 |  2.0886 |         0.3211 |          5.4585 |
| strong consensus (alpha_engine, ml_crypto_pred) | 104 |     60 |       42 | 0.5769 |  1.0206 |         0.0335 |          3.4859 |
| keltner_compression_expansion_sol_v1            |  22 |     12 |       10 | 0.5455 |  2.0664 |         0.3429 |          7.5433 |
| MeanReversionBB                                 |  18 |      8 |       10 | 0.4444 |  1.2    |         0.2222 |          4      |
| macd_rsi_confluence                             |  92 |     38 |       54 | 0.413  |  0.716  |        -0.4098 |        -37.7052 |
| rsi_bounce                                      |  27 |     11 |       16 | 0.4074 |  1.2845 |         0.4724 |         12.7548 |


## CRYPTO — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |      pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|--------:|---------------:|----------------:|
| POLUSDT  |  10 |      9 |        1 | 0.9    | 19.5761 |         3.7152 |         37.1521 |
| SEIUSDT  |  16 |     12 |        4 | 0.75   |  7.6026 |         1.8033 |         28.8535 |
| WLDUSDT  |  10 |      7 |        3 | 0.7    |  2.8266 |         1.4788 |         14.7878 |
| AAVEUSDT |  11 |      7 |        4 | 0.6364 |  2.1128 |         1.0557 |         11.613  |
| APEUSDT  |  10 |      6 |        4 | 0.6    |  2.1038 |         0.8347 |          8.3469 |
| NEARUSDT |  54 |     32 |       22 | 0.5926 |  2.5433 |         0.9735 |         52.5682 |
| WIFUSDT  |  18 |     10 |        8 | 0.5556 |  2.7241 |         2.1251 |         38.2521 |
| BNBUSDT  |  22 |     12 |       10 | 0.5455 |  1.4751 |         0.1807 |          3.9758 |
| XAUTUSDT |  13 |      7 |        6 | 0.5385 |  0.748  |        -0.1025 |         -1.3319 |
| JUPUSDT  |  24 |     12 |       12 | 0.5    |  1.3238 |         0.3335 |          8.003  |


## CRYPTO — Direction split

| signal_type   |    n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|-----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          | 1291 |    478 |      810 | 0.3703 | 0.9136 |        -0.0897 |       -115.773  |
| SHORT         |  359 |    137 |      222 | 0.3816 | 0.7691 |        -0.2209 |        -79.2914 |


## CRYPTO — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     | 202 |     83 |      118 | 0.4109 | 0.8951 |        -0.1366 |
| 0.50-0.60 | 273 |    130 |      143 | 0.4762 | 1.3436 |         0.2056 |
| 0.60-0.70 | 882 |    264 |      618 | 0.2993 | 0.6924 |        -0.2825 |
| 0.70-0.80 | 183 |     85 |       98 | 0.4645 | 1.3244 |         0.4226 |
| 0.80-0.90 |  82 |     39 |       41 | 0.4756 | 0.5844 |        -0.9688 |
| 0.90-1.00 |  28 |     14 |       14 | 0.5    | 2.6006 |         0.9874 |


## CRYPTO — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `symbol=NEARUSDT` — n=54, WR=0.5926, PF=2.5433, mean_pnl=0.9735
- `strategy=luxalgo_confluence & direction=LONG` — n=87, WR=0.4598, PF=1.3991, mean_pnl=0.3337


## CRYPTO — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

- `symbol=DOGEUSDT` — n=52, WR=0.1346, PF=0.1301, mean_pnl=-0.8623
- `symbol=OPUSDT` — n=54, WR=0.2407, PF=0.2912, mean_pnl=-1.021
- `symbol=LINKUSDT` — n=58, WR=0.2414, PF=0.467, mean_pnl=-0.501
- `symbol=ADAUSDT` — n=69, WR=0.2464, PF=0.3932, mean_pnl=-0.5769


## EQUITY — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |     17 |        3 |      0 | 0.85   |         0.85   | 7.314  |         3.5807 |         71.6132 |
| last_50  |  50 |     42 |        8 |      0 | 0.84   |         0.84   | 9.0141 |         3.9609 |        198.043  |
| last_100 | 100 |     70 |       30 |      0 | 0.7    |         0.7    | 3.4877 |         2.5168 |        251.679  |
| last_200 | 200 |    106 |       94 |      0 | 0.53   |         0.53   | 1.5652 |         0.8856 |        177.113  |
| all_354  | 354 |    187 |      164 |      3 | 0.5282 |         0.5328 | 1.4289 |         0.6668 |        236.056  |


## EQUITY — Top strategies (by WR, min n=10, top 10)

| strategy              |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:----------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| stocks_rsi2_pullback  |  18 |     14 |        4 | 0.7778 | 5.0955 |         0.7176 |         12.9159 |
| rs-breakout-scout     |  13 |     10 |        3 | 0.7692 | 6.9602 |         2.5457 |         33.0939 |
| vol-contraction-scout |  11 |      8 |        3 | 0.7273 | 3.6654 |         2.286  |         25.1458 |
| Breakout Momentum     |  37 |     22 |       15 | 0.5946 | 1.7176 |         1.017  |         37.63   |
| quality-minus-junk    |  17 |     10 |        7 | 0.5882 | 1.292  |         0.3433 |          5.8365 |
| rsi-divergence-scout  |  10 |      5 |        5 | 0.5    | 2.5622 |         1.9905 |         19.9051 |
| Bollinger MR          |  55 |     26 |       29 | 0.4727 | 1.4083 |         0.5611 |         30.86   |
| Classic Momentum      |  39 |     15 |       24 | 0.3846 | 0.9236 |        -0.1762 |         -6.87   |


## EQUITY — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| CVX      |  28 |     21 |        7 | 0.75   | 3.4843 |         2.231  |         62.468  |
| AMD      |  19 |     14 |        5 | 0.7368 | 3.1667 |         2.2038 |         41.873  |
| MRK      |  19 |     12 |        7 | 0.6316 | 1.6333 |         0.81   |         15.39   |
| JPM      |  14 |      8 |        6 | 0.5714 | 1.291  |         0.3172 |          4.4408 |
| XOM      |  44 |     24 |       20 | 0.5455 | 1.0775 |         0.1626 |          7.1551 |
| RIOT     |  11 |      6 |        5 | 0.5455 | 1.7717 |         1.3375 |         14.7128 |
| GOOGL    |  15 |      8 |        7 | 0.5333 | 1.3043 |         0.3491 |          5.2364 |
| META     |  10 |      5 |        5 | 0.5    | 2.8299 |         1.7049 |         17.0487 |
| SOXX     |  11 |      5 |        6 | 0.4545 | 1.8931 |         1.3559 |         14.9146 |
| AAPL     |  15 |      6 |        9 | 0.4    | 0.6872 |        -0.4231 |         -6.3468 |


## EQUITY — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          | 346 |    185 |      159 | 0.5347 | 1.4946 |         0.7427 |        256.963  |
| BUY           |   4 |      2 |        2 | 0.5    | 0.3629 |        -4.3178 |        -17.271  |
| SHORT         |   4 |      0 |        3 | 0      | 0      |        -0.9091 |         -3.6365 |


## EQUITY — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     | 148 |     81 |       67 | 0.5473 | 1.6408 |         1.0671 |
| 0.50-0.60 |  73 |     25 |       48 | 0.3425 | 0.7029 |        -0.5806 |
| 0.60-0.70 |  51 |     31 |       20 | 0.6078 | 1.3484 |         0.4231 |
| 0.70-0.80 |  27 |     18 |        6 | 0.6667 | 3.5722 |         1.9091 |
| 0.80-0.90 |  12 |      4 |        8 | 0.3333 | 1.5516 |         0.4323 |
| 0.90-1.00 |  39 |     26 |       13 | 0.6667 | 2.3914 |         1.5249 |


## EQUITY — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `strategy=Breakout Momentum & confidence_bucket=0.90-1.00` — n=33, WR=0.6667, PF=2.4717, mean_pnl=1.6252
- `strategy=Breakout Momentum & direction=LONG` — n=37, WR=0.5946, PF=1.7176, mean_pnl=1.017
- `strategy=Bollinger MR & direction=LONG` — n=55, WR=0.4727, PF=1.4083, mean_pnl=0.5611


## EQUITY — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## ETF — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |     17 |        3 |      0 | 0.85   |         0.85   | 6.9059 |         2.2212 |         44.4244 |
| last_50  |  50 |     28 |       21 |      1 | 0.56   |         0.5714 | 1.4433 |         0.5215 |         26.0756 |
| last_100 |  77 |     40 |       35 |      2 | 0.5195 |         0.5333 | 1.1003 |         0.1197 |          9.2165 |
| last_200 |  77 |     40 |       35 |      2 | 0.5195 |         0.5333 | 1.1003 |         0.1197 |          9.2165 |
| all_77   |  77 |     40 |       35 |      2 | 0.5195 |         0.5333 | 1.1003 |         0.1197 |          9.2165 |


## ETF — Top strategies (by WR, min n=10, top 10)

| strategy               |   n |   wins |   losses |   wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:-----------------------|----:|-------:|---------:|-----:|-------:|---------------:|----------------:|
| intermarket-flow-scout |  10 |      6 |        4 |  0.6 | 2.0148 |         1.004  |         10.0398 |
| quality-minus-junk     |  12 |      6 |        6 |  0.5 | 1.0514 |         0.0734 |          0.881  |


## ETF — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| QQQ      |  12 |      7 |        5 | 0.5833 | 1.3158 |         0.27   |          3.2401 |
| XLE      |  15 |      8 |        7 | 0.5333 | 1.1148 |         0.1754 |          2.6303 |
| IWM      |  12 |      6 |        6 | 0.5    | 0.4513 |        -0.7341 |         -8.809  |
| GLD      |  10 |      4 |        6 | 0.4    | 0.795  |        -0.2934 |         -2.9338 |


## ETF — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          |  77 |     40 |       35 | 0.5195 | 1.1003 |         0.1197 |          9.2165 |


## ETF — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     |  36 |     20 |       16 | 0.5556 | 1.3748 |         0.5035 |
| 0.50-0.60 |  20 |      7 |       13 | 0.35   | 0.5094 |        -0.6181 |
| 0.60-0.70 |  10 |      7 |        2 | 0.7    | 2.426  |         0.9114 |


## ETF — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

_none found_


## ETF — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## FOREX — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |      8 |       12 |      0 | 0.4    |         0.4    | 2.0092 |         0.1788 |          3.577  |
| last_50  |  50 |     27 |       23 |      0 | 0.54   |         0.54   | 2.018  |         0.0723 |          3.6157 |
| last_100 | 100 |     48 |       51 |      1 | 0.48   |         0.4848 | 2.0818 |         0.0387 |          3.8735 |
| last_200 | 200 |    100 |       89 |     11 | 0.5    |         0.5291 | 1.6838 |         0.0172 |          3.4385 |
| all_810  | 810 |    402 |      377 |     31 | 0.4963 |         0.516  | 0.9659 |        -0.0058 |         -4.7278 |


## FOREX — Top strategies (by WR, min n=10, top 10)

| strategy                      |   n |   wins |   losses |     wr |       pf |   mean_pnl_pct |   total_pnl_pct |
|:------------------------------|----:|-------:|---------:|-------:|---------:|---------------:|----------------:|
| Bollinger MR                  |  13 |      9 |        4 | 0.6923 |   4.0357 |         0.1962 |          2.55   |
| cta_fx_multifactor            |  11 |      7 |        4 | 0.6364 |   5.8913 |         0.002  |          0.0225 |
| forex-rsi-ema-scout           |  13 |      8 |        5 | 0.6154 |   3.0928 |         0.3707 |          4.8189 |
| fx_smart_carry_trade_momentum |  15 |      9 |        6 | 0.6    | 118.578  |         0.1599 |          2.3986 |
| non_crypto_consensus          | 101 |     54 |       42 | 0.5347 |   1.3531 |         0.0001 |          0.0131 |
| forex_rsi2_mean_reversion     | 550 |    271 |      259 | 0.4927 |   3.6767 |         0.0629 |         34.585  |
| Breakout Momentum             |  23 |      9 |       14 | 0.3913 |   0.3911 |        -0.5213 |        -11.99   |
| cta_cross_asset_tsmom         |  25 |      8 |       15 | 0.32   |   0.4282 |        -0.0323 |         -0.8065 |
| UNKNOWN                       |  13 |      4 |        9 | 0.3077 |   0.6156 |        -2.8608 |        -37.19   |


## FOREX — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |      pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|--------:|---------------:|----------------:|
| USDCHF=X |  56 |     37 |       16 | 0.6607 |  4.1026 |         0.1048 |          5.8679 |
| USDJPY=X |  68 |     41 |       22 | 0.6029 | 15.4966 |         0.3533 |         24.0252 |
| GBPUSD=X |  47 |     27 |       18 | 0.5745 |  1.0549 |         0.0021 |          0.0985 |
| NZDUSD=X |  64 |     33 |       28 | 0.5156 |  3.6835 |         0.0902 |          5.7756 |
| EURUSD=X |  60 |     30 |       28 | 0.5    |  0.3319 |        -0.125  |         -7.4986 |
| EURJPY=X |  44 |     22 |       21 | 0.5    |  0.029  |        -0.3118 |        -13.7191 |
| UUP      |  12 |      6 |        6 | 0.5    |  0.6404 |        -0.1367 |         -1.64   |
| GBPJPY=X |  74 |     36 |       36 | 0.4865 |  6.5739 |         0.0878 |          6.4936 |
| AUDUSD=X |  68 |     33 |       33 | 0.4853 |  0.246  |        -0.4846 |        -32.9514 |
| CADJPY=X |  65 |     31 |       31 | 0.4769 |  0.2074 |        -0.1189 |         -7.7268 |


## FOREX — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| SHORT         | 423 |    212 |      196 | 0.5012 | 4.9294 |         0.0525 |         22.2158 |
| LONG          | 374 |    186 |      172 | 0.4973 | 1.2842 |         0.0274 |         10.2464 |
| BUY           |  13 |      4 |        9 | 0.3077 | 0.6156 |        -2.8608 |        -37.19   |


## FOREX — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     |  27 |     12 |       15 | 0.4444 | 1.8164 |         0.1231 |
| 0.50-0.60 |  31 |     18 |       13 | 0.5806 | 2.9049 |         0.0732 |
| 0.60-0.70 | 104 |     52 |       46 | 0.5    | 2.0128 |         0.0293 |
| 0.70-0.80 | 521 |    262 |      240 | 0.5029 | 3.8332 |         0.0691 |
| 0.80-0.90 |  71 |     32 |       33 | 0.4507 | 0.0691 |        -0.0064 |
| 0.90-1.00 |  43 |     22 |       21 | 0.5116 | 0.4212 |        -0.2725 |


## FOREX — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `symbol=USDJPY=X` — n=68, WR=0.6029, PF=15.4966, mean_pnl=0.3533
- `symbol=GBPJPY=X` — n=74, WR=0.4865, PF=6.5739, mean_pnl=0.0878
- `strategy=forex_rsi2_mean_reversion & direction=SHORT` — n=318, WR=0.4969, PF=5.5844, mean_pnl=0.069
- `symbol=USDCHF=X` — n=56, WR=0.6607, PF=4.1026, mean_pnl=0.1048
- `strategy=forex_rsi2_mean_reversion & confidence_bucket=0.70-0.80` — n=460, WR=0.487, PF=3.7761, mean_pnl=0.0732
- `symbol=NZDUSD=X` — n=64, WR=0.5156, PF=3.6835, mean_pnl=0.0902
- `symbol=EURGBP=X` — n=70, WR=0.4571, PF=2.7365, mean_pnl=0.0138
- `strategy=forex_rsi2_mean_reversion & direction=LONG` — n=232, WR=0.4871, PF=2.5547, mean_pnl=0.0545
- `strategy=non_crypto_consensus & confidence_bucket=0.80-0.90` — n=51, WR=0.5294, PF=1.5695, mean_pnl=0.0002
- `strategy=non_crypto_consensus & direction=SHORT` — n=81, WR=0.5556, PF=1.3742, mean_pnl=0.0001
- `strategy=forex_rsi2_mean_reversion & confidence_bucket=0.60-0.70` — n=37, WR=0.5405, PF=1.2486, mean_pnl=0.0033
- `strategy=non_crypto_consensus & confidence_bucket=0.70-0.80` — n=48, WR=0.5625, PF=1.2441, mean_pnl=0.0001


## FOREX — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## UNKNOWN — Window table (last-N)

| window   |   n |   wins |   losses |   flat |   wr |   wr_excl_flat | pf   |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-----:|---------------:|:-----|---------------:|----------------:|
| last_20  |   3 |      3 |        0 |      0 |    1 |              1 |      |         0.0751 |          0.2253 |
| last_50  |   3 |      3 |        0 |      0 |    1 |              1 |      |         0.0751 |          0.2253 |
| last_100 |   3 |      3 |        0 |      0 |    1 |              1 |      |         0.0751 |          0.2253 |
| last_200 |   3 |      3 |        0 |      0 |    1 |              1 |      |         0.0751 |          0.2253 |
| all_3    |   3 |      3 |        0 |      0 |    1 |              1 |      |         0.0751 |          0.2253 |


## UNKNOWN — Top strategies (by WR, min n=10, top 10)

_empty_


## UNKNOWN — Top symbols (by WR, min n=10, top 10)

_empty_


## UNKNOWN — Direction split

| signal_type   |   n |   wins |   losses |   wr | pf   |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-----:|:-----|---------------:|----------------:|
| LONG          |   3 |      3 |        0 |    1 |      |         0.0751 |          0.2253 |


## UNKNOWN — Confidence buckets

_empty_


## UNKNOWN — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

_none found_


## UNKNOWN — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_
