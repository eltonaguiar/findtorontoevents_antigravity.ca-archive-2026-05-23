# FinGPT-style sentiment feature — non-crypto picks

**Date:** 2026-04-22
**Branch:** `feat/ship-week-integrations-2026-04-21`
**Scope:** Feature contract (single scalar), NOT a platform.

## What shipped

- **`alpha_engine/fingpt_sentiment.py`** (replaces a prior crypto-centric draft
  that used rule-based keyword scoring as a fallback — violation of the
  "no synthetic data" rule).
  - Public API: `fingpt_sentiment(symbol, asset_class=None, *, text=None,
    fetch_news=True) -> float | None`.
  - Returns a scalar in `[-1, +1]` or `None`. Never returns a synthetic value.
  - Short-circuits to `None` for `crypto` / `meme` asset classes (already
    covered by `cryptopanic_feargreed.py`).

- **`tests/test_fingpt_sentiment.py`** — 7 contract tests, all pass:
  - Crypto asset class returns `None`.
  - Empty / whitespace text returns `None`.
  - No news + no model returns `None` (degrades gracefully, no placeholders).
  - Hosted-API failure does NOT raise — falls through to `None`.
  - Valid text with mocked scorer returns scalar in `[-1, 1]`.
  - Multi-headline aggregation stays bounded.
  - Per-symbol in-memory cache prevents duplicate API calls in a scan.

- **`alpha_engine/scanner.py`** — wired as a sidecar on pick open:
  - New import block (scanner.py ~line 276) with graceful optional fallback.
  - New helper `_compute_fingpt_sentiment_safe(signal, category)`.
  - New field `extra.fingpt_sentiment` written for every non-crypto pick
    (scanner.py ~line 3688, inside the `db.open_pick({..., "extra": {...}})`
    call).

## How it activates

All configuration is env-driven — no code changes required to flip between
fallback levels.

### Scoring fallback chain (3 levels)
1. **Hosted FinGPT-compatible API** — set BOTH `FINGPT_API_URL` and
   `FINGPT_API_KEY`. Accepts two response shapes: `{"score": <float>}` or
   HuggingFace-style `[{"label": "positive", "score": ...}, ...]`.
2. **Local FinBERT** — `transformers` + `torch` are already installed in
   the Python 3.14 env on this box (verified). Uses `ProsusAI/finbert` by
   default; override with `FINBERT_MODEL`. Lazy-loads on first scoring call.
3. **None** — no synthetic fallback (per CLAUDE.md real-data rule).

### News text fallback chain (4 real endpoints)
1. NewsAPI.org — `NEWSAPIDOTORG` or `NEWSAPI_KEY`
2. GNews — `GNEWS_API_KEY`
3. TheNewsAPI — `THENEWSAPI`
4. Mediastack — `MEDIASTACK_API_KEY`

If none are configured (or all return empty), the feature emits `None`.

### Other env vars
- `FINGPT_CACHE_TTL_SEC` — in-memory cache TTL (default 3600s).

## Wire status

- **Sidecar wire (scanner.py):** SHIPPED. Every non-crypto pick now carries
  `extra.fingpt_sentiment` (float or null) at open time.
- **ml_ranker.FEATURES wire:** DEFERRED. The `FEATURES` list is frozen by
  cached-model feature-count alignment (see Phase 20 comment in
  `ml_ranker.py` — adding features requires Boruta re-run + clearing
  `selected_feature_indices`). A `TODO(ml-ranker-wire)` comment is in place
  at the sidecar site. Path forward: capture sidecar values on closed picks
  for N weeks, then promote to `FEATURES` at the next full retrain.

## How to validate in prod

1. **Local dry-run** (no network, no model required):
   ```
   python -m unittest tests.test_fingpt_sentiment
   ```
   Expect 7 passing tests.

2. **Sidecar attachment** — open a non-crypto pick in the scanner and
   grep for `fingpt_sentiment` in the resulting pick's `extra` JSON
   (`alpha_engine/data/alpha.db` or `closed_picks*.json`). Value is
   either a float in `[-1, 1]` or `null`.

3. **Backend activation check** (once news/model keys are set):
   ```
   python alpha_engine/fingpt_sentiment.py AAPL EQUITY
   ```
   Prints `fingpt_sentiment(AAPL, EQUITY) = <float | None>`.

4. **Graceful degradation** — unset all news + model env vars, run the
   scanner; every pick should get `fingpt_sentiment = null`. No exceptions,
   no pipeline impact.

## Non-goals (deliberately out of scope)

- No live LLM in CI (per consensus constraint).
- No new hard dependencies (`transformers`/`torch` stay optional).
- No training pipeline, no online learning, no on-disk cache — this is a
  feature provider, not a platform.
- Crypto sentiment — already covered by `cryptopanic_feargreed.py`.
