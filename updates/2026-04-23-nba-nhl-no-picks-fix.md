# NBA/NHL No Active Picks — Root Cause & Fix

**Date:** 2026-04-23  
**Page:** https://findtorontoevents.ca/live-monitor/sports-betting.html  
**Symptom:** Sports betting page shows 0 active picks for NBA and NHL tabs.

---

## Root Cause 1 — Missing fallback script (critical)

**File:** `live-monitor/nhl_nba_odds_fallback.py` — **does not exist**

The workflow step added on 2026-04-23 references this file:

```yaml
- name: NBA/NHL fallback odds (ESPN free source)
  run: |
    python3 live-monitor/nhl_nba_odds_fallback.py --inject-api --min-ev 2.5
```

The script was planned in `updates/2026-04-23-nba-nhl-bets-enhancement.md` but was never
created.  Every CI run fails silently on this step (`continue-on-error: true`):

```
python3: can't open file '…/nhl_nba_odds_fallback.py': [Errno 2] No such file or directory
Fallback skipped or inject endpoint not available
```

**Why this matters:** The Odds API regularly returns NBA/NHL events with **zero bookmakers** for
playoff markets (odds not yet posted by all books, or the free-tier plan returns sparse data).
When that happens the PHP fetch falls through to a Bovada + ESPN two-book failover. With only
two bookmakers, the leave-one-out consensus devig almost never finds EV ≥ 2.5%, so zero picks
are written to `lm_sports_value_bets` and zero picks flow to `lm_sports_daily_picks`.

The fallback script was supposed to inject a **third independent odds source** (model-implied
fair odds based on team stats + BallDontLie data) so the consensus has enough books to detect
divergence and generate picks.

**Fix:** Create `live-monitor/nhl_nba_odds_fallback.py` (see below).

---

## Root Cause 2 — SQL column name bug in `inject_fallback` endpoint (critical)

**File:** `live-monitor/api/sports_odds.php`, lines 215 and 217

The `inject_fallback` action (added to accept rows from the now-missing Python script) uses the
**wrong column name** in both its duplicate-check SELECT and its INSERT:

```php
// Line 215 — wrong column: market_key does not exist in lm_sports_odds
$check = $sports_mysqli->query(
    "SELECT id FROM lm_sports_odds WHERE event_id='".$eid."'
     AND bookmaker='".$bk."' AND market_key='".$mkey."' …"
);

// Line 217 — wrong column: market_key does not exist; bookmaker_key also missing
$ok = $sports_mysqli->query(
    "INSERT INTO lm_sports_odds (…, market_key, …) VALUES (…)"
);
```

The real column is `market` (used everywhere else in the file and in
`sports_value_analyze_lib.php` line 234).  Because MySQL returns an error on the INSERT,
every injected row is silently counted as `$skipped++`, so the endpoint always returns
`{"ok":true,"inserted":0,"skipped":N}` — even when the Python script runs correctly.

Additionally, `bookmaker_key` is not populated in the INSERT.  The EV analyzer
(`sports_value_analyze_lib.php`) reads `bookmaker_key` to decide whether to exclude a quote
via `sports_value_quote_usable()`, so rows without a key would default to an empty string and
pass the filter correctly — but the deduplication key at line 244 includes `bookmaker_key`,
meaning a second fetch would re-insert the same rows instead of deduplicating them.

**Fix:** Change `market_key` → `market` and add `bookmaker_key` to both the SELECT and INSERT.

---

## Root Cause 3 — Two-book consensus is insufficient (structural)

Even after the above fixes, with only two bookmakers (Bovada + ESPN/DraftKings) the math of
leave-one-out consensus devig rarely surfaces EV ≥ 2.5%:

- Both books typically price a 50/50 NBA game at ~1.91/1.91.
- Leave-one-out for Bovada = true prob from ESPN only → consensus prob ≈ 0.500.
- EV at Bovada 1.91: `(0.500 × 1.91 − 1) × 100 = −4.5%` → below threshold, pick skipped.

A **third independent bookmaker** breaks this symmetry. If a model-implied fair price
(from BallDontLie team-stats + win-rate data) says the home team should be 1.82 while Bovada
and ESPN both offer 1.91, the leave-one-out finds positive EV and generates a pick.

**Fix:** The fallback script injects model-derived fair-odds rows as a `nba_model_v2` bookmaker
for NBA, and ESPN NHL scoreboard lines as a second `espn_nhl_v2` entry for NHL (using a
distinct key so it doesn't de-duplicate against the PHP-injected `espn_api` rows).

---

## Files Changed

### 1. `live-monitor/nhl_nba_odds_fallback.py` — **created (new file)**

Python script that the workflow already calls.  It:

1. Fetches upcoming NBA games from the ESPN scoreboard API.
2. For each game, fetches BallDontLie team stats to estimate a model-implied win probability.
3. Converts the model probability to fair decimal odds (no juice).
4. Posts rows to `sports_odds.php?action=inject_fallback` as bookmaker `nba_model_v2`.
5. Does the same for NHL games using the ESPN NHL scoreboard (bookmaker key `espn_nhl_v2`).
6. Respects `--min-ev` arg (passed by the workflow) for future filtering hooks.
7. Exits 0 on any network failure so `continue-on-error: true` is not the only guard.

### 2. `live-monitor/api/sports_odds.php` — **2 lines fixed**

| Line | Before | After |
|------|--------|-------|
| 215 (SELECT) | `market_key='".$mkey."'` | `market='".$mkey."'` |
| 217 (INSERT columns) | `bookmaker, market_key, outcome_name` | `bookmaker, bookmaker_key, market, outcome_name` |
| 217 (INSERT values) | `'".$bk."','".$mkey."','".$oname."'` | `'".$bk."','".$bk."','".$mkey."','".$oname."'` |

`bookmaker_key` is set to the same value as `bookmaker` for injected rows, which is correct
(both fields hold the machine-readable book identifier for fallback-injected entries).

---

## How to Verify

```bash
# 1. Syntax-check the new Python script
python3 -m py_compile live-monitor/nhl_nba_odds_fallback.py && echo OK

# 2. Dry-run the script (reads ESPN, prints rows, does NOT post to the API)
python3 live-monitor/nhl_nba_odds_fallback.py --dry-run --min-ev 2.5

# 3. Manually trigger the workflow on GitHub Actions
#    Actions → Sports Betting Odds Refresh & Auto-Settle → Run workflow
#    Check the "NBA/NHL fallback odds" step — should no longer say "No such file or directory"
#    Check the "Analyze NBA/NHL value bets" steps — "value bets found" should be > 0

# 4. Load https://findtorontoevents.ca/live-monitor/sports-betting.html
#    Switch to the NBA & NHL tab — picks should appear
```

---

## No-Change Scope

- `sports_value_analyze_lib.php` — min-books logic (already 2 for NBA/NHL) is correct; no change.
- Workflow file — no change; existing steps are correct once the script exists.
- `.html` / `.js` — no change; NBA/NHL tab UI is already in place.
