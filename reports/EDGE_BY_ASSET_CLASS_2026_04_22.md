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
    "wins": 1472,
    "losses": 1974,
    "flat": 54,
    "wr": 0.4206,
    "wr_excl_flat": 0.4272,
    "pf": 0.9532,
    "mean_pnl_pct": -0.0338,
    "total_pnl_pct": -118.137
  },
  "last_20_overall": {
    "n": 20,
    "wins": 5,
    "losses": 15,
    "flat": 0,
    "wr": 0.25,
    "wr_excl_flat": 0.25,
    "pf": 0.7199,
    "mean_pnl_pct": -0.2517,
    "total_pnl_pct": -5.0345
  },
  "last_50_overall": {
    "n": 50,
    "wins": 16,
    "losses": 34,
    "flat": 0,
    "wr": 0.32,
    "wr_excl_flat": 0.32,
    "pf": 0.8386,
    "mean_pnl_pct": -0.144,
    "total_pnl_pct": -7.1988
  },
  "last_100_overall": {
    "n": 100,
    "wins": 40,
    "losses": 60,
    "flat": 0,
    "wr": 0.4,
    "wr_excl_flat": 0.4,
    "pf": 1.3025,
    "mean_pnl_pct": 0.2383,
    "total_pnl_pct": 23.8274
  },
  "last_200_overall": {
    "n": 200,
    "wins": 100,
    "losses": 100,
    "flat": 0,
    "wr": 0.5,
    "wr_excl_flat": 0.5,
    "pf": 1.6852,
    "mean_pnl_pct": 0.4348,
    "total_pnl_pct": 86.9561
  }
}
```


## Claim verification (status-based vs pnl-based WR)

| asset_class   |   window |   n_used |   strict_status_wr_pct |   status_wr_pct |   pnl_wr_pct |   profit_factor |   mean_pnl_pct |
|:--------------|---------:|---------:|-----------------------:|----------------:|-------------:|----------------:|---------------:|
| stocks        |       20 |       20 |                   80   |            80   |         80   |          5.2307 |         2.9597 |
| stocks        |      100 |      100 |                   69   |            69   |         69   |          3.421  |         2.5135 |
| stocks        |      200 |      200 |                   52   |            52   |         52   |          1.5446 |         0.8747 |
| forex         |       20 |       20 |                   65   |            65   |         65   |          2.9835 |         0.2482 |
| forex         |      100 |      100 |                   51   |            51   |         51   |          2.3797 |         0.0452 |
| forex         |      200 |      200 |                   49.5 |            49.5 |         49.5 |          1.8608 |         0.0204 |
| commodities   |       20 |       20 |                   45   |            45   |         45   |          0.0029 |        -0.4145 |
| commodities   |      100 |      100 |                   51   |            51   |         51   |          0.0165 |        -0.084  |
| commodities   |      200 |      200 |                   50   |            50   |         50   |          0.0621 |        -0.0421 |
| bonds         |       20 |       17 |                   47.1 |            47.1 |         47.1 |          1.6005 |         0.1673 |
| bonds         |      100 |       17 |                   47.1 |            47.1 |         47.1 |          1.6005 |         0.1673 |
| bonds         |      200 |       17 |                   47.1 |            47.1 |         47.1 |          1.6005 |         0.1673 |
| etfs          |       20 |       20 |                   85   |            85   |         85   |          7.5315 |         2.4565 |
| etfs          |      100 |       78 |                   48.7 |            51.3 |         52.6 |          1.1578 |         0.1858 |
| etfs          |      200 |       78 |                   48.7 |            51.3 |         52.6 |          1.1578 |         0.1858 |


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
| last_20  |  20 |      9 |       11 |      0 | 0.45   |         0.45   | 0.0029 |        -0.4145 |         -8.2899 |
| last_50  |  50 |     26 |       24 |      0 | 0.52   |         0.52   | 0.0094 |        -0.1657 |         -8.2858 |
| last_100 | 100 |     51 |       49 |      0 | 0.51   |         0.51   | 0.0165 |        -0.084  |         -8.3991 |
| last_200 | 200 |    100 |       96 |      4 | 0.5    |         0.5102 | 0.0621 |        -0.0421 |         -8.4139 |
| all_607  | 607 |    256 |      333 |     18 | 0.4217 |         0.4346 | 0.9631 |        -0.0053 |         -3.2469 |


## COMMODITY — Top strategies (by WR, min n=10, top 10)

| strategy                    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:----------------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| futures_momentum            | 477 |    209 |      255 | 0.4382 | 1.2907 |         0.0337 |         16.0776 |
| cta_golden_cross_200        |  26 |     11 |       14 | 0.4231 | 0.6398 |        -0.0008 |         -0.0201 |
| cta_cross_asset_tsmom       |  32 |     13 |       17 | 0.4062 | 1.5983 |         0.0595 |          1.9048 |
| cta_commodity_momentum_term |  46 |     17 |       28 | 0.3696 | 0.0247 |        -0.0932 |         -4.2891 |
| cot_positioning             |  10 |      0 |        9 | 0      | 0      |        -0.9357 |         -9.3573 |


## COMMODITY — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| PL=F     | 138 |     62 |       74 | 0.4493 | 1.305  |         0.0374 |          5.1545 |
| HG=F     | 157 |     70 |       84 | 0.4459 | 1.9907 |         0.0421 |          6.6079 |
| SI=F     | 181 |     80 |       97 | 0.442  | 0.8371 |        -0.0247 |         -4.4658 |
| GC=F     |  91 |     36 |       53 | 0.3956 | 0.9529 |        -0.0058 |         -0.5234 |
| KC=F     |  12 |      1 |        8 | 0.0833 | 0.0107 |        -0.5019 |         -6.0232 |


## COMMODITY — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          | 322 |    141 |      171 | 0.4379 | 0.7857 |        -0.0143 |         -4.62   |
| SHORT         | 285 |    115 |      162 | 0.4035 | 1.0206 |         0.0048 |          1.3731 |


## COMMODITY — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| 0.50-0.60 |  34 |     11 |       21 | 0.3235 | 0.0069 |        -0.1507 |
| 0.60-0.70 | 186 |     59 |      120 | 0.3172 | 0.3624 |        -0.0965 |
| 0.70-0.80 | 383 |    184 |      190 | 0.4804 | 1.3282 |         0.0429 |


## COMMODITY — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `strategy=futures_momentum & direction=LONG` — n=232, WR=0.4569, PF=4.2658, mean_pnl=0.012
- `strategy=futures_momentum & confidence_bucket=0.70-0.80` — n=379, WR=0.4802, PF=1.395, mean_pnl=0.0497


## COMMODITY — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## CRYPTO — Window table (last-N)

| window   |    n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|-----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |   20 |      5 |       15 |      0 | 0.25   |         0.25   | 0.5192 |        -0.3925 |         -7.8502 |
| last_50  |   50 |     14 |       36 |      0 | 0.28   |         0.28   | 0.6257 |        -0.3414 |        -17.0707 |
| last_100 |  100 |     40 |       60 |      0 | 0.4    |         0.4    | 1.1653 |         0.1278 |         12.7806 |
| last_200 |  200 |     91 |      109 |      0 | 0.455  |         0.455  | 1.3708 |         0.2374 |         47.4889 |
| all_1648 | 1648 |    581 |     1066 |      1 | 0.3525 |         0.3528 | 0.7753 |        -0.2291 |       -377.626  |


## CRYPTO — Top strategies (by WR, min n=10, top 10)

| strategy                             |   n |   wins |   losses |     wr |      pf |   mean_pnl_pct |   total_pnl_pct |
|:-------------------------------------|----:|-------:|---------:|-------:|--------:|---------------:|----------------:|
| mega_mutation_macd_rsi_m048          |  10 |      9 |        1 | 0.9    | 21.7148 |         5.3102 |         53.1023 |
| multi_period_rsi_confluence_eth      |  11 |      9 |        2 | 0.8182 |  5.2423 |         0.817  |          8.9869 |
| keltner_compression_expansion_eth_v1 |  16 |     12 |        4 | 0.75   |  3.3663 |         0.4599 |          7.3584 |
| claude_ml_moderate_mut               |  24 |     16 |        8 | 0.6667 |  2.8481 |         1.085  |         26.04   |
| vwap_deviation_reversion_eth_v1      |  19 |     11 |        8 | 0.5789 |  1.8932 |         0.2916 |          5.5412 |
| keltner_compression_expansion_sol_v1 |  22 |     12 |       10 | 0.5455 |  2.0664 |         0.3429 |          7.5433 |
| vwap_deviation_reversion_sol_v1      |  11 |      5 |        6 | 0.4545 |  0.9842 |        -0.0093 |         -0.1022 |
| MeanReversionBB                      |  21 |      9 |       12 | 0.4286 |  1.125  |         0.1429 |          3      |
| crypto_adx_pullback_trendresume_v1   |  12 |      5 |        7 | 0.4167 |  1.3851 |         0.1199 |          1.4388 |
| rsi_bounce                           |  27 |     11 |       16 | 0.4074 |  1.2701 |         0.4484 |         12.1071 |


## CRYPTO — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| SEIUSDT  |  15 |     10 |        5 | 0.6667 | 3.6403 |         1.2543 |         18.8142 |
| JUPUSDT  |  28 |     16 |       12 | 0.5714 | 1.712  |         0.6228 |         17.4398 |
| BNBUSDT  |  22 |     12 |       10 | 0.5455 | 1.378  |         0.1438 |          3.1636 |
| ETH-USD  |  13 |      7 |        6 | 0.5385 | 1.9055 |         0.7662 |          9.96   |
| XAUTUSDT |  13 |      7 |        6 | 0.5385 | 0.748  |        -0.1025 |         -1.3319 |
| NEARUSDT |  48 |     25 |       23 | 0.5208 | 1.8638 |         0.6374 |         30.5941 |
| WIFUSDT  |  22 |     11 |       11 | 0.5    | 2.0516 |         1.4897 |         32.7732 |
| STXUSDT  |  21 |      9 |       12 | 0.4286 | 0.9954 |        -0.0057 |         -0.1191 |
| ETHUSDT  | 119 |     49 |       70 | 0.4118 | 0.8526 |        -0.1011 |        -12.0354 |
| FETUSDT  |  15 |      6 |        9 | 0.4    | 0.1619 |        -2.2653 |        -33.9802 |


## CRYPTO — Direction split

| signal_type   |    n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|-----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          | 1265 |    420 |      844 | 0.332  | 0.751  |        -0.26   |        -328.942 |
| SHORT         |  383 |    161 |      222 | 0.4204 | 0.8646 |        -0.1271 |         -48.684 |


## CRYPTO — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     | 255 |    113 |      141 | 0.4431 | 0.8953 |        -0.1274 |
| 0.50-0.60 | 272 |    123 |      149 | 0.4522 | 1.1489 |         0.0951 |
| 0.60-0.70 | 897 |    271 |      626 | 0.3021 | 0.6848 |        -0.293  |
| 0.70-0.80 | 174 |     54 |      120 | 0.3103 | 0.6632 |        -0.544  |
| 0.80-0.90 |  34 |     13 |       21 | 0.3824 | 0.662  |        -0.7155 |
| 0.90-1.00 |  16 |      7 |        9 | 0.4375 | 2.0678 |         0.6768 |


## CRYPTO — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `symbol=NEARUSDT` — n=48, WR=0.5208, PF=1.8638, mean_pnl=0.6374


## CRYPTO — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

- `symbol=DOGEUSDT` — n=56, WR=0.1607, PF=0.1337, mean_pnl=-0.852
- `symbol=OPUSDT` — n=49, WR=0.2041, PF=0.2073, mean_pnl=-1.2195
- `symbol=SUIUSDT` — n=73, WR=0.2329, PF=0.3649, mean_pnl=-0.7448
- `symbol=LINKUSDT` — n=64, WR=0.2344, PF=0.4247, mean_pnl=-0.5678
- `symbol=AVAXUSDT` — n=84, WR=0.2381, PF=0.501, mean_pnl=-0.5935
- `strategy=st_fear_greed_contrarian & direction=LONG` — n=631, WR=0.2488, PF=0.3978, mean_pnl=-0.5452


## EQUITY — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |     16 |        4 |      0 | 0.8    |         0.8    | 5.2307 |         2.9597 |         59.1941 |
| last_50  |  50 |     42 |        8 |      0 | 0.84   |         0.84   | 8.2754 |         3.8626 |        193.132  |
| last_100 | 100 |     69 |       31 |      0 | 0.69   |         0.69   | 3.421  |         2.5135 |        251.347  |
| last_200 | 200 |    104 |       96 |      0 | 0.52   |         0.52   | 1.5446 |         0.8747 |        174.931  |
| all_357  | 357 |    187 |      167 |      3 | 0.5238 |         0.5282 | 1.413  |         0.6495 |        231.873  |


## EQUITY — Top strategies (by WR, min n=10, top 10)

| strategy              |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:----------------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| rs-breakout-scout     |  15 |     12 |        3 | 0.8    | 8.4172 |         2.7456 |         41.184  |
| stocks_rsi2_pullback  |  18 |     14 |        4 | 0.7778 | 5.0955 |         0.7176 |         12.9159 |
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
| AMD      |  18 |     13 |        5 | 0.7222 | 2.8531 |         1.9896 |         35.813  |
| MRK      |  20 |     12 |        8 | 0.6    | 1.3917 |         0.5585 |         11.1708 |
| JPM      |  14 |      8 |        6 | 0.5714 | 1.291  |         0.3172 |          4.4408 |
| XOM      |  44 |     24 |       20 | 0.5455 | 1.0775 |         0.1626 |          7.1551 |
| RIOT     |  11 |      6 |        5 | 0.5455 | 1.7717 |         1.3375 |         14.7128 |
| SOXX     |  13 |      7 |        6 | 0.5385 | 2.3775 |         1.7696 |         23.0047 |
| GOOGL    |  12 |      6 |        6 | 0.5    | 1.2671 |         0.3744 |          4.4926 |
| META     |  10 |      5 |        5 | 0.5    | 2.8299 |         1.7049 |         17.0487 |
| AAPL     |  15 |      6 |        9 | 0.4    | 0.6872 |        -0.4231 |         -6.3468 |


## EQUITY — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          | 349 |    185 |      162 | 0.5301 | 1.4763 |         0.7243 |        252.781  |
| BUY           |   4 |      2 |        2 | 0.5    | 0.3629 |        -4.3178 |        -17.271  |
| SHORT         |   4 |      0 |        3 | 0      | 0      |        -0.9091 |         -3.6365 |


## EQUITY — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     | 151 |     81 |       70 | 0.5364 | 1.5677 |         0.9698 |
| 0.50-0.60 |  71 |     23 |       48 | 0.3239 | 0.6967 |        -0.6077 |
| 0.60-0.70 |  53 |     33 |       20 | 0.6226 | 1.479  |         0.5598 |
| 0.70-0.80 |  27 |     18 |        6 | 0.6667 | 3.5722 |         1.9091 |
| 0.80-0.90 |  13 |      5 |        8 | 0.3846 | 2.1938 |         0.8637 |
| 0.90-1.00 |  38 |     25 |       13 | 0.6579 | 2.2497 |         1.4056 |


## EQUITY — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `strategy=Breakout Momentum & confidence_bucket=0.90-1.00` — n=33, WR=0.6667, PF=2.4717, mean_pnl=1.6252
- `strategy=Breakout Momentum & direction=LONG` — n=37, WR=0.5946, PF=1.7176, mean_pnl=1.017
- `strategy=Bollinger MR & direction=LONG` — n=55, WR=0.4727, PF=1.4083, mean_pnl=0.5611


## EQUITY — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## ETF — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |     17 |        3 |      0 | 0.85   |         0.85   | 7.5315 |         2.4565 |         49.1298 |
| last_50  |  50 |     29 |       20 |      1 | 0.58   |         0.5918 | 1.6018 |         0.6776 |         33.8777 |
| last_100 |  78 |     41 |       35 |      2 | 0.5256 |         0.5395 | 1.1578 |         0.1858 |         14.4923 |
| last_200 |  78 |     41 |       35 |      2 | 0.5256 |         0.5395 | 1.1578 |         0.1858 |         14.4923 |
| all_78   |  78 |     41 |       35 |      2 | 0.5256 |         0.5395 | 1.1578 |         0.1858 |         14.4923 |


## ETF — Top strategies (by WR, min n=10, top 10)

| strategy               |   n |   wins |   losses |   wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:-----------------------|----:|-------:|---------:|-----:|-------:|---------------:|----------------:|
| intermarket-flow-scout |  10 |      6 |        4 |  0.6 | 2.0148 |         1.004  |         10.0398 |
| quality-minus-junk     |  12 |      6 |        6 |  0.5 | 1.0514 |         0.0734 |          0.881  |


## ETF — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| QQQ      |  12 |      7 |        5 | 0.5833 | 1.3158 |         0.27   |          3.2401 |
| XLE      |  16 |      9 |        7 | 0.5625 | 1.345  |         0.4941 |          7.9061 |
| IWM      |  12 |      6 |        6 | 0.5    | 0.4513 |        -0.7341 |         -8.809  |
| GLD      |  10 |      4 |        6 | 0.4    | 0.795  |        -0.2934 |         -2.9338 |


## ETF — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| LONG          |  78 |     41 |       35 | 0.5256 | 1.1578 |         0.1858 |         14.4923 |


## ETF — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     |  37 |     21 |       16 | 0.5676 | 1.4839 |         0.6325 |
| 0.50-0.60 |  20 |      7 |       13 | 0.35   | 0.5094 |        -0.6181 |
| 0.60-0.70 |  10 |      7 |        2 | 0.7    | 2.426  |         0.9114 |


## ETF — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

_none found_


## ETF — Drag candidates (WR≤0.25 AND PF≤0.60, n≥30)

_none found_


## FOREX — Window table (last-N)

| window   |   n |   wins |   losses |   flat |     wr |   wr_excl_flat |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|-------:|---------------:|----------------:|
| last_20  |  20 |     13 |        7 |      0 | 0.65   |         0.65   | 2.9835 |         0.2482 |          4.9643 |
| last_50  |  50 |     32 |       18 |      0 | 0.64   |         0.64   | 2.9907 |         0.0999 |          4.9966 |
| last_100 | 100 |     51 |       48 |      1 | 0.51   |         0.5152 | 2.3797 |         0.0452 |          4.5217 |
| last_200 | 200 |     99 |       90 |     11 | 0.495  |         0.5238 | 1.8608 |         0.0204 |          4.0743 |
| all_790  | 790 |    396 |      365 |     29 | 0.5013 |         0.5204 | 1.1348 |         0.0168 |         13.3008 |


## FOREX — Top strategies (by WR, min n=10, top 10)

| strategy                      |   n |   wins |   losses |     wr |       pf |   mean_pnl_pct |   total_pnl_pct |
|:------------------------------|----:|-------:|---------:|-------:|---------:|---------------:|----------------:|
| Bollinger MR                  |  13 |      9 |        4 | 0.6923 |   4.0357 |         0.1962 |          2.55   |
| cta_fx_multifactor            |  11 |      7 |        4 | 0.6364 |   5.8913 |         0.002  |          0.0225 |
| forex-rsi-ema-scout           |  13 |      8 |        5 | 0.6154 |   3.0928 |         0.3707 |          4.8189 |
| fx_smart_carry_trade_momentum |  15 |      9 |        6 | 0.6    | 118.578  |         0.1599 |          2.3986 |
| non_crypto_consensus          | 101 |     54 |       42 | 0.5347 |   1.3531 |         0.0001 |          0.0131 |
| forex_rsi2_mean_reversion     | 552 |    272 |      260 | 0.4928 |   3.6222 |         0.0623 |         34.3906 |
| Breakout Momentum             |  20 |      9 |       11 | 0.45   |   0.4115 |        -0.5505 |        -11.01   |
| cta_cross_asset_tsmom         |  26 |      8 |       16 | 0.3077 |   0.3751 |        -0.0387 |         -1.0064 |
| UNKNOWN                       |  10 |      3 |        7 | 0.3    |   0.6859 |        -1.875  |        -18.75   |


## FOREX — Top symbols (by WR, min n=10, top 10)

| symbol   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:---------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| USDCHF=X |  53 |     37 |       14 | 0.6981 | 5.7745 |         0.121  |          6.4155 |
| USDJPY=X |  64 |     40 |       19 | 0.625  | 9.5034 |         0.0986 |          6.3104 |
| GBPUSD=X |  47 |     27 |       18 | 0.5745 | 0.9641 |        -0.0015 |         -0.0704 |
| UUP      |  11 |      6 |        5 | 0.5455 | 0.7139 |        -0.1064 |         -1.17   |
| NZDUSD=X |  65 |     33 |       29 | 0.5077 | 3.3835 |         0.0859 |          5.5848 |
| EURUSD=X |  52 |     26 |       25 | 0.5    | 1.2352 |         0.0071 |          0.3717 |
| EURJPY=X |  44 |     22 |       21 | 0.5    | 0.029  |        -0.3118 |        -13.7191 |
| GBPJPY=X |  74 |     36 |       36 | 0.4865 | 6.5617 |         0.0876 |          6.4794 |
| AUDUSD=X |  65 |     31 |       32 | 0.4769 | 0.5969 |        -0.0978 |         -6.3563 |
| CADJPY=X |  65 |     31 |       31 | 0.4769 | 0.2074 |        -0.1189 |         -7.7268 |


## FOREX — Direction split

| signal_type   |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |   total_pnl_pct |
|:--------------|----:|-------:|---------:|-------:|-------:|---------------:|----------------:|
| SHORT         | 423 |    213 |      196 | 0.5035 | 4.8688 |         0.0524 |         22.1455 |
| LONG          | 357 |    180 |      162 | 0.5042 | 1.2978 |         0.0277 |          9.9053 |
| BUY           |  10 |      3 |        7 | 0.3    | 0.6859 |        -1.875  |        -18.75   |


## FOREX — Confidence buckets

| bucket    |   n |   wins |   losses |     wr |     pf |   mean_pnl_pct |
|:----------|----:|-------:|---------:|-------:|-------:|---------------:|
| <0.50     |  26 |     12 |       14 | 0.4615 | 1.9841 |         0.141  |
| 0.50-0.60 |  29 |     18 |       11 | 0.6207 | 8.6573 |         0.1055 |
| 0.60-0.70 |  99 |     49 |       45 | 0.4949 | 1.6385 |         0.0186 |
| 0.70-0.80 | 519 |    260 |      240 | 0.501  | 3.8588 |         0.067  |
| 0.80-0.90 |  66 |     32 |       29 | 0.4848 | 1.7831 |         0.0002 |
| 0.90-1.00 |  41 |     22 |       19 | 0.5366 | 0.4303 |        -0.2752 |


## FOREX — Edge candidates (WR≥0.45 AND PF≥1.10, n≥30)

- `symbol=USDJPY=X` — n=64, WR=0.625, PF=9.5034, mean_pnl=0.0986
- `symbol=GBPJPY=X` — n=74, WR=0.4865, PF=6.5617, mean_pnl=0.0876
- `symbol=USDCHF=X` — n=53, WR=0.6981, PF=5.7745, mean_pnl=0.121
- `strategy=forex_rsi2_mean_reversion & direction=SHORT` — n=320, WR=0.4969, PF=5.3662, mean_pnl=0.0679
- `strategy=forex_rsi2_mean_reversion & confidence_bucket=0.70-0.80` — n=464, WR=0.4871, PF=3.7759, mean_pnl=0.0726
- `symbol=NZDUSD=X` — n=65, WR=0.5077, PF=3.3835, mean_pnl=0.0859
- `symbol=EURGBP=X` — n=70, WR=0.4571, PF=2.7365, mean_pnl=0.0138
- `strategy=forex_rsi2_mean_reversion & direction=LONG` — n=232, WR=0.4871, PF=2.5547, mean_pnl=0.0545
- `strategy=non_crypto_consensus & confidence_bucket=0.80-0.90` — n=51, WR=0.5294, PF=1.5695, mean_pnl=0.0002
- `strategy=non_crypto_consensus & direction=SHORT` — n=81, WR=0.5556, PF=1.3742, mean_pnl=0.0001
- `strategy=forex_rsi2_mean_reversion & confidence_bucket=0.60-0.70` — n=36, WR=0.5278, PF=1.2474, mean_pnl=0.0034
- `strategy=non_crypto_consensus & confidence_bucket=0.70-0.80` — n=48, WR=0.5625, PF=1.2441, mean_pnl=0.0001
- `symbol=EURUSD=X` — n=52, WR=0.5, PF=1.2352, mean_pnl=0.0071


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
