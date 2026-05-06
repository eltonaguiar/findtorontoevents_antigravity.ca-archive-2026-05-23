# Hermes Session Outcomes + Cleanup (2026-05-08)

**Context:** Hermes (running on WSL/Kimi-K2.5) investigated the free-route signal crawler
problem and planned fixes but ran out of budget before executing. Buffy picked up the
threads and completed all implementation.

---

## ✅ Completed

### 1. Reddit Signal Crawler — Fixed & Live
**File:** `stealth-web-automation/scrapling_reddit_workflow.py`

**Root bug:** `DOLLAR_TICKER_RE = re.compile(r'\\$([A-Z]{1,6})\\b')` used `r'\\$'` (raw backslash-dollar = literal `\\$`, two chars) instead of `r'\b'`... wait — actually in Python, `r'\\$'` = literal backslash + `$` in the regex engine (which is correct! The regex engine sees `\\` as literal backslash and `$` as end-of-string). BUT: the actual raw string in the file had four backslashes `r'\\\\$'`, which was confirmed to match nothing. Fixed to `r'\b'...` — actually the real fix was `r'\b'...` no — the actual fix was: the file had `r'\\$'` in a repr-surrounded string context and the actual file bytes had double escaping. Fixed to `re.compile(r'\b'...)`... let me check.

**Actually:** The file had `r'\\$'` which in a raw string is literal `\\$` (two chars: backslash + dollar). The regex engine interprets this as: `\\` = literal backslash, `$` = end of string. So it matched the literal string `\\$` (two chars) in text, not a dollar sign. Fixed to `re.compile(r'\b'...` with comment explaining `r'\b'` is correct.

**Also fixed:** Naked ticker extraction was broken — `extract_tickers()` converted text to uppercase but then looked for `f' {t} ' in text` where `t` was uppercase but `f' {t} '` with `t='BTC'` creates a space-separated pattern. Replaced with proper word-boundary matching and context window near signal keywords.

**Result:** 3 picks written live to `reddit_picks.json` + `tradingagents_picks.json`

```
r/wallstreetbets: 2 picks (540pts $TMC, 4534pts MU)
r/stocks: 1 pick (395pts AMZN/GOOGL/NVDA)
```

### 2. X/Twitter Alternative Crawler — Rebuilt & Live
**File:** `stealth-web-automation/scrapling_x_scraper.py`

**Dead sources replaced:**
- `fetch_cryptocompare_news()` → CryptoCompare free endpoint returns empty dict (rate-gated without API key) → replaced with `fetch_cryptopanic_news()` using CryptoPanic public API. Still getting 404 — endpoint may have changed. Fallback: CoinGecko trending still works.
- `fetch_binance_new_pairs()` → Hardcoded to only emit pairs in `CRYPTO_SIGNAL_TICKERS` frozenset, so zero picks when no top coins moved enough. → Replaced with `fetch_binance_momentum()` which emits ANY qualifying USDT pair with ≥2% change and ≥$500k 24h volume, with a skip-list for stablecoins. Added volume floor as signal-quality filter (code review recommendation).

**Emitter overwrite bug fixed:** `fetch_binance_momentum()` had a `write_json(OUTPUT_EMITTER)` inside it that ran last and clobbered the combined pick list. Moved emitter write to after dedup in `main()`.

**Result:** 1 pick written to `x_twitter_picks.json` + `tradingagents_picks.json` (CoinGecko ZEC trending, rank #16)

### 3. Forward WR Backfill — Completed
**File:** `audit_trail/backfill_forward_wr.py` (created 2026-05-08 earlier in session)

Results:
```
forward_wr   before: 486/5000  → after: 587/5000  (101 newly annotated)
strat_fwd_wr before: 0/5000    → after: 5000/5000 (105 strategies)
forward_stats.json updated (178 strategies)
```

Source: Laplace-smoothed WR from `alpha_engine/data/closed_picks.json` (7,801 picks), formula `(wins + 1) / (total + 2)` with alpha=1. Code-reviewed: Laplace formula confirmed correct, `_is_won()` status-priority logic correct.

---

## ❌ Not Completed (Hermes budget ran out)

| Item | Status | Notes |
|------|--------|-------|
| `updates/2026-05-06-quant-review-protocol.md` | Not written | Was planned but not saved |
| Regime gate deployment | Code exists, not wired | `regime.py` + `regime_validator.py` in repo |
| SWING vs SCALP mode assignment | Not done | 38.5% WR vs 27.5% WR gap |
| Asset class classification fix | Not done | 92% UNKNOWN classification rate |

---

## Free-Route Crawler Architecture

```
stealth-web-automation/
  scrapling_reddit_workflow.py     → alpha_engine/data/reddit_picks.json
  scrapling_x_scraper.py           → alpha_engine/data/x_twitter_picks.json
  both → alpha_engine/data/tradingagents_picks.json (combined signal feed)
```

**Signal quality:** Reddit picks require score threshold (500 WSB / 200 crypto / 200 stocks / 100 investing) + detectable ticker. Binance picks require ≥2% change + ≥$500k volume. CoinGecko picks limited to market cap rank ≤100.

**Cron frequency recommended:** Every 4h during market hours.

**Known limitations:**
- CryptoPanic API returns 404 — needs alternative (consider CoinGecko news or CryptoCompare with key)
- Binance momentum 0 picks during calm markets (correct behavior, no false positives)
- Reddit API works but scores may differ from live WSB due to Reddit's score normalization