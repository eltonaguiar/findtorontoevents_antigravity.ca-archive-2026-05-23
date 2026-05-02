# B20 Multi-AI Feedback — Claude Sonnet 4.6 — 2026-05-02

> Review action item B20 from `reports/REMAINING_ACTION_ITEMS_2026_04_30.md`.

## A. Confirmed assumptions

1. **File paths are correct.** `audit_trail/dashboard_generator.py` is the canonical location for
   `JSON_PICK_SOURCES` (confirmed at line 3927–3931 where B28's UEPS entry was added using the
   same pattern). `findstocks/portfolio2/data/penny_picks_latest.json` exists and is fresh
   (mtime 2026-05-02 02:20 UTC), produced by `.github/workflows/penny-stock-picks.yml`.

2. **`_extract_picks()` needs one addition.** The penny_picks file uses `top_picks` as its
   top-level picks list. `_extract_picks()` does NOT include `top_picks` in its key iteration
   (lines 6805-6828). The existing key list covers: `consensus_picks`, `activePicks`,
   `active_picks`, `open_picks`, `picks`, `forward_picks`, `open_trades`, `trades`, `top`,
   `winners`, `super_signals`, `signals`, `predictions`, `forward_signals`, `closedPicks`,
   `closed_picks`. `top` is in the list but `top_picks` is not — so the current code would fall
   through and return `[]`. Fix: add `"top_picks"` to the key list immediately before `"top"`.

3. **`_normalize_pick()` handles the penny_picks field set correctly.**
   - `symbol` ✅ direct
   - `price` → `entry_price` ✅ via fallback chain (`raw.get("entry_price", ... raw.get("price", 0))`)
   - `rating` = "STRONG_BUY" → `direction` = "LONG" ✅ via `"BUY" in direction` branch
   - `stop_loss` ✅ in `sl_candidates`
   - `take_profit` ✅ in `tp_candidates`
   - `score` → used by `_extract_confidence()` as a proxy confidence value

4. **Wire-Up Rule satisfied.** `JSON_PICK_SOURCES` is consumed by `generate()` in production.
   Adding an entry here means the next dashboard cron will load `penny_screener` picks through
   the production normalization → quality gate → dashboard payload path. No separate wiring plan
   needed — same pattern as PR #544 (tradingagents), PR #546 (skyrocket).

5. **Quality gates will filter most/all penny picks today.** Penny stocks (`LCX.V`, etc.) lack
   `strat_fwd_wr`, `trust_score`, and other HC gate fields. They will land in `active_raw` but
   not surface on the main active table until they accrue track record. This is the INTENDED
   behavior per B20's acceptance criteria: "surface on /audit (modulo whatever quality gates
   filter them; that's a separate concern)."

6. **No `"penny_screener"` currently in `_HIDDEN_SYSTEMS` or `_GHOST_SYSTEMS`.** Clean
   registration.

## B. Surfaced contradictions / blockers

1. **`top_picks` key gap in `_extract_picks()`.** This is the only gap between the spec and
   current code. The spec says "verify schema compatibility with `_extract_picks`" — the
   verification reveals this must also be fixed in `_extract_picks()` or the wireup silently
   returns 0 picks (no error, just empty).

2. **`top_picks_count: 20` but `top_picks` list also has 20 entries today.** On days with fewer
   candidates, `top_picks` may have fewer entries. The existing `if isinstance(data[key], list)
   and data[key]` guard in `_extract_picks()` already handles empty list → skip. Safe.

3. **No `direction` field in penny_picks.** `_normalize_pick()` will infer from `take_profit > price`
   → LONG. This is correct for penny stocks (all are screened as buy candidates). No false SHORT
   risk.

4. **`exchange` = "TSX-V" (Canadian micro-caps).** The `_normalize_pick()` asset_class
   classifier will probably assign these as `EQUITY`. Fine — they ARE equity picks.

## C. Recommended deltas to the action-item doc

1. **Add to "Files" section:** "`audit_trail/dashboard_generator.py` — also extend
   `_extract_picks()` to recognize `top_picks` key (without this, the registration silently
   returns 0 picks)."
2. **No other changes needed.** Risk remains LOW; test plan is sound.

## D. Net verdict: ready-to-ship

The B20 spec is implementable as described with one minor addition: extend `_extract_picks()` to
handle the `top_picks` key before adding the JSON_PICK_SOURCES entry. Risk: LOW. Tests: new
`tests/test_penny_picks_wireup.py`. No production behavior change beyond loading the source.
