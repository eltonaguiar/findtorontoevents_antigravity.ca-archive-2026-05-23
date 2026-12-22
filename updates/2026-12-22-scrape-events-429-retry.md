# scrape-events 429: retry transient rate limits in the base fetcher

## What was broken

`scrape-events` (run 50732438034) failed because toronto.com answered
`429 Client Error: Too Many Requests` on `/events/food-and-drink/` and
`/events/sports-and-outdoors/`. `BaseScraper.fetch_page` made one attempt per
URL and returned `None`, so a transient rate limit turned the whole run red.
The 2026-12-22 log review named the fix: throttle/backoff on toronto.com 429.

## What changed

`tools/scrapers/base_scraper.py`:

- `BaseScraper.fetch_page` now retries up to 4 attempts.
- Retries on HTTP 429, 502, 503, 504 and on `requests.RequestException`.
- Waits for `Retry-After` when present (capped at 30s), otherwise uses
  exponential backoff: 2s, 4s, 8s.
- Non-retryable status codes (e.g. 404) still fail after one attempt.

`tests/test_base_scraper_fetch_retry.py` pins the contract (429 recovery,
Retry-After cap, exhaustion, no retry on 404).

## Verification

```
python3 -m pytest tests/test_base_scraper_fetch_retry.py -q
```

All tests pass.
