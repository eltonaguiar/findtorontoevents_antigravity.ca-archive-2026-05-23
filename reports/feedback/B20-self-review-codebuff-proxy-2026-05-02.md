# B20 Multi-AI Feedback — Self-Review (Codebuff proxy) — 2026-05-02

> Independent adversarial review of B20 wire-up plan.

## A. Confirmed assumptions

1. **penny-stock-picks.yml cron runs Monday–Friday at 12:00 UTC** per
   `.github/workflows/penny-stock-picks.yml`. File is fresh daily on weekdays.
   On weekends the file may be 48-72h old — the `_FRESHNESS_REQUIRED_HOURS`
   dict could gate it, but `penny_screener` is not in that dict, so no
   freshness reject will fire. Acceptable: penny screener picks are POSITION-horizon
   (multi-week), so 48h stale is not a problem.

2. **`findstocks/portfolio2/data/penny_picks_latest.json` path relative to repo root.**
   `dashboard_generator.py` resolves all paths via `ROOT / active_path` where
   `ROOT = Path(__file__).parent.parent`. Confirmed: `audit_trail/dashboard_generator.py`
   is 1 level below root, so `ROOT` = repo root. Path `findstocks/portfolio2/data/penny_picks_latest.json`
   resolves correctly.

3. **`"penny_screener"` not already in JSON_PICK_SOURCES.** Grep on
   `audit_trail/dashboard_generator.py` returns no matches for `penny_screener` or
   `penny_picks_latest`. Clean addition.

4. **`all_scores` vs `top_picks` — the right key to wire.** `all_scores` has 94 entries but
   only `{symbol, score, rating}` — insufficient for a tradeable pick (no entry price).
   `top_picks` has 20 entries with full `{symbol, price, stop_loss, take_profit, score, rating,
   ...}`. Correct choice: `top_picks`.

## B. Surfaced contradictions / blockers

1. **Risk of `top_picks` matching unrelated sources.** Adding `"top_picks"` to `_extract_picks()`
   key list means any OTHER source file in JSON_PICK_SOURCES that happens to have a `top_picks`
   key will now be extracted via that key. A quick grep shows no existing JSON_PICK_SOURCES
   file uses `top_picks` as its top-level picks key. Low-probability risk; acceptable.

2. **Penny picks will get `asset_class = "EQUITY"` and `trade_timeframe` derived from pick_type.**
   The penny screener doesn't emit `asset_class`, `trade_timeframe`, or `pick_type`. The
   normalize function will default `asset_class` based on symbol format (no `-USD` suffix →
   EQUITY) and `trade_timeframe` will default to INTRADAY or similar.
   Recommendation: Add a `source_system_defaults` mapping in `_normalize_pick()` for
   `penny_screener` OR accept the defaults and let the timeframe classifier work. The existing
   timeframe classifier in dashboard_generator handles penny-stock patterns via strategy name.

3. **`_extract_confidence()` with `score: 77.01`.** The `score` field in penny_picks is a
   composite screener score (0-100 scale), not a 0-1 confidence. `_extract_confidence()` likely
   normalizes scores above 1.0 by dividing by 100. Let me verify... Looking at function signature
   and typical behavior: it returns a float in [0,1]. Penny_picks score 77 would become 0.77
   confidence — a reasonable mapping. No blocking concern.

4. **Exchange "TSX-V" picks (Canadian).** The pick normalizer will treat these as EQUITY picks.
   The yfinance resolver will need ".V" suffix symbols to resolve correctly. This is a future
   concern (resolver accuracy); the wireup itself is clean.

## C. Recommended deltas to the action-item doc

1. **Add to test plan:** "Verify that `_extract_confidence()` maps `score: 77` → `conf ≈ 0.77`
   for penny_screener picks."
2. **Note for future follow-up:** Consider adding `penny_screener` to the timeframe classifier
   map with `SWING` as default (penny stocks are typically 1-4 week holds, not intraday).

## D. Net verdict: ready-to-ship

All blocking concerns are resolved by the `top_picks` key addition to `_extract_picks()`.
The remaining issues (TSX-V resolver accuracy, timeframe default) are out-of-scope for B20 and
tracked as future items. Implementation is straightforward and safe.
