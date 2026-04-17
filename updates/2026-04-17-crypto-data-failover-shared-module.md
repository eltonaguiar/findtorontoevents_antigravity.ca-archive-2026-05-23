# 2026-04-17 — Shared crypto data failover module + 3 integrations

## TL;DR

Added `alpha_engine/crypto_data_failover.py` — a shared multi-source utility
implementing the project mandate (CLAUDE.md / `memory/feedback_api_failover.md`):

> Never use a single Binance API endpoint. Always use a 3+ fallback chain:
> Binance mirrors (api, api1, api2, api3) → CoinGecko → KuCoin → CryptoCompare.

Wired into 3 callers that were previously violating the rule:
1. `alpha_engine/winner_reverse_engineer.py` — `fetch_all_tickers()` and `fetch_klines()`
2. `crypto_signal_engine/data_fetcher.py` — `fetch_ohlcv()` and `fetch_funding()`
3. `alpha_engine/funding_rate_scanner.py` — `_get_latest_funding_rate()`

## Why the existing chain failed (triage 2026-04-17)

The user’s triage report showed:

* Every Binance call from `crypto_signal_engine` returned **HTTP 451** (geo-block from US GHA runner).
* The ONLY fallback wired up was `binance_vision` — which sits in the **same IP bucket**, so it also 400/451-ed.
* CoinGecko / KuCoin / CryptoCompare were never attempted.
* Result: 0 picks, 0 active for the entire run.

The same single-Binance pattern existed for the funding-rate scanners
("Could not fetch funding rate ... all endpoints failed" for every symbol).

The root cause is structural: every caller had hand-rolled its own
"failover" that only knew about Binance mirrors. Without a shared
implementation, the rule keeps getting re-violated whenever a new strategy
is added.

## The new chain

```
fetch_tickers_24h()
  Binance fapi (fapi/fapi1/fapi2)
  → Binance spot mirrors (api/api1/api2/api3/data-api/binance.us)
  → CoinGecko    (250 tickers, /coins/markets, throttled to ≥2.1s/call)
  → KuCoin       (/api/v1/market/allTickers)
  → CryptoCompare(/data/top/totalvolfull)

fetch_klines(symbol, interval, limit)
  Binance fapi → Binance spot mirrors
  → KuCoin       (/api/v1/market/candles, interval-mapped)
  → CoinGecko    (/coins/{id}/ohlc, days-bucketed)
  → CryptoCompare(/data/v2/histo{minute|hour|day})

fetch_funding_rate(symbol)
  Binance fapi mirrors (/fapi/v1/fundingRate)
  → Bybit        (/v5/market/funding/history)
  → OKX          (/api/v5/public/funding-rate, BTC-USDT-SWAP)
  → Coinglass    (only if COINGLASS_API_KEY is set)
```

Each non-Binance source has a dedicated **normalizer** that converts the
source's native schema to the Binance schema the rest of the codebase
expects:

| Source | Field maps applied |
|---|---|
| CoinGecko ticker | `current_price→lastPrice`, `total_volume→quoteVolume`, derived `volume = quoteVolume/lastPrice` |
| KuCoin ticker | `last→lastPrice`, `vol→volume`, `volValue→quoteVolume`, `changeRate (decimal) → priceChangePercent (×100)` |
| CryptoCompare ticker | `RAW.USD.PRICE→lastPrice`, `VOLUME24HOURTO→quoteVolume`, etc. |
| KuCoin klines | reorder `[t,o,c,h,l,v,turn]` → `[t,o,h,l,c,v,...]`, scale time `s→ms`, reverse to oldest-first |
| CoinGecko OHLC | append zero-volume column, pad to Binance 12-col shape |
| CryptoCompare histo | drop rows with `close=0`, scale time `s→ms` |

If a fetched response is missing any required field, the source is
**skipped, not normalized to garbage**. (`_is_valid_ticker` /
`_is_valid_kline_row` enforce this.)

## Circuit-breaker design

`FailoverConfig` holds per-source state in
`alpha_engine/data/failover_circuit.json`:

```json
{
  "kucoin": {
    "consecutive_failures": 3,
    "first_failure_ts":     1729195200.123,
    "open_until_ts":        1729195500.123,
    "last_failure_ts":      1729195202.456
  }
}
```

* **Threshold:** 3 consecutive failures inside a 60-second window opens the breaker.
* **Cooldown:** 5 minutes (300 s). Tunable per `FailoverConfig` instance.
* **Half-open:** After cooldown the next call is attempted; success resets, failure restarts the count.
* **Persistence:** State is on disk so subsequent processes (and GHA reruns) inherit the breaker — we don’t hammer a known-bad source three times per process.

### Why 5 min?

* Long enough that a transient rate-limit recovers (most exchanges reset their per-IP buckets in 60-120s).
* Short enough that a flaky source isn't permanently blacklisted; one good run reopens it.
* Aligned with the GHA scheduled-task cadence (most run every 5–15 min) so a flapping source self-heals between runs.

## CoinGecko throttle

CoinGecko free tier is 10–30 req/min. The module enforces a process-global
2.1-second minimum between calls (`COINGECKO_MIN_INTERVAL`). Heavy callers
(e.g., per-symbol kline fetches) will be paced automatically without the
caller needing to know.

## Files

### Created
- `alpha_engine/crypto_data_failover.py` (810+ lines)
- `tests/test_crypto_data_failover.py` (27 tests, all passing)
- `updates/2026-04-17-crypto-data-failover-shared-module.md` (this file)

### Modified
- `alpha_engine/winner_reverse_engineer.py` — `fetch_all_tickers()` + `fetch_klines()` now route through shared module first; legacy local fallback retained as defensive backstop.
- `alpha_engine/funding_rate_scanner.py` — `_get_latest_funding_rate()` adds Bybit / OKX / Coinglass fallback after Binance fapi mirrors fail.
- `crypto_signal_engine/data_fetcher.py` — `fetch_ohlcv()` adds `_ohlcv_shared` as Layer 0; `fetch_funding()` calls shared module first.

### NOT modified (per user constraint)
- `alpha_engine/quality_gates.py`
- `alpha_engine/production_scanner.py`

## Test results

```
27 passed in 8.66s
```

Coverage:
- 5 symbol-helper tests
- 9 normalizer tests (per source × shape validation)
- 5 circuit-breaker tests (open/close/window-reset/persistence)
- 6 end-to-end fallback tests (mocked HTTP, asserting chain progression)
- 2 module-level public-API tests

## Live smoke test

```
$ python alpha_engine/crypto_data_failover.py
fetch_tickers_24h: 707 tickers from binance_fapi:fapi
fetch_klines(BTCUSDT,1h,5): 5 bars from binance_fapi_klines:fapi
fetch_funding_rate(BTCUSDT) = 0.000028 from binance_fapi_funding:fapi
```

And with Binance simulated as geo-blocked (`_http_get_json` returns None for
`*binance*`):

```
Tickers without Binance: 250 from [coingecko]
Klines BTCUSDT 1h: 5 bars
Funding BTCUSDT: -1.646e-05
```

The chain progression now works end-to-end.

## How to extend with new sources

1. Add a `_fetch_<source>_<endpoint>()` function returning the raw response.
2. Add a `_normalize_<source>_<thing>()` function that converts the raw
   response to Binance schema and returns `None` if any required field is missing.
3. Append `(name, fn)` to the `sources` list inside `fetch_tickers_24h()`,
   `fetch_klines()`, or `fetch_funding_rate()`.
4. Make sure the source name is stable — it’s used as the circuit-breaker
   key in `failover_circuit.json`.
5. Add a unit test in `tests/test_crypto_data_failover.py` that mocks the
   raw response and asserts the normalizer produces a valid Binance shape.

## Followups (not this PR)

- `alpha_engine/production_scanner.py` lines 1294, 1334, 1578 still log
  "all endpoints failed" with Binance-only chains (out of scope per user
  constraint). Migrating those to the shared module is the obvious next step.
- `alpha_engine/kimi_inverse_scanner.py` lines 147, 195 — same issue.
- `crypto_ml_edge/data_fetcher.py` `fetch_funding_rate_history` /
  `fetch_current_funding_rates` — single-Binance, should be migrated.
- Extending `fetch_klines` to honor a higher-fidelity 1m/5m chain via Bybit
  would let us drop CoinGecko's 4-hour-bucketed OHLC entirely.
