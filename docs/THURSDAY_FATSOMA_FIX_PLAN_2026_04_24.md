# Thursday + Fatsoma Dating Events — Fix Plan & Handoff

**Author:** claude-code (opus-4.7)
**Date:** 2026-04-24
**Branch context:** investigation done on `feature/add-thursday-scraper`
**Status:** Investigation complete, no commits made on main, no PRs opened.

---

## TL;DR

Three independent issues are causing dating events from Thursday/Fatsoma to be missing from findtorontoevents.ca. Fix them as **three small, independent PRs**:

| # | PR | Effort | Blocked by |
|---|----|--------|------------|
| 1 | Add Thursday scraper + deprecate Fatsoma | small | nothing |
| 2 | (optional) CFL/OLG sports work | medium | nothing — already exists as commit `db60b18fba` |
| 3 | Delete 4 stale `source=Thursday` rows from `events.json` | tiny | PR 1 must be merged AND one scheduled scrape must have run |

---

## Root cause summary (verified)

### Cause A — Thursday scraper is not on `main`

Commits `9ba3e6a74b` (docs) and `17ca2c4309` (code: `tools/scrapers/thursday_scraper.py` + `unified_scraper.py` wiring) live only on `feature/add-thursday-scraper`. The daily workflow `.github/workflows/scrape-events.yml` runs from `main`, so the new scraper has never executed in CI.

Verify:
```bash
git fetch origin
git merge-base --is-ancestor 17ca2c4309 origin/main && echo "on main" || echo "NOT on main"
git show origin/main:tools/scrapers/unified_scraper.py | grep -i thursday   # → no matches
```

### Cause B — Fatsoma scraper is on `main` but yields 0 events

`FatsomaScraper` is wired into `unified_scraper.py` on `main` (commit `1d09d64040`) and the daily workflow is succeeding (last 9 of 10 runs ✓), yet `events.json` on `main` contains:
- `source=Fatsoma`: **0 events**
- `source=Thursday`: 4 stale rows dated 2026-01-30 (one-time imports, no current code produces them)

Reason — Fatsoma's public surface no longer exposes Toronto events on any discoverable endpoint:

| URL probed | Result |
|---|---|
| `https://www.fatsoma.com/discover?category-id=292067f6-…` (current scraper URL) | 200, 52 events, **0 toronto mentions**, all UK cities (London, Bristol, Manchester, Bath, York, Newcastle, Guildford, Tunbridge Wells, Belfast) |
| `/discover?location=toronto`, `/discover/toronto`, `/toronto`, `/canada/toronto`, `/discover?country=ca`, `/discover?city=toronto` | All 200, all UK |
| `https://api.fatsoma.com/v1/events?location=toronto` | 200, 202KB, identical UK payload — `location` ignored |
| `…/v1/events?city=…`, `?country=CA`, `?lat=43.65&lng=-79.38&radius=50000` | All 200, identical UK payload — params ignored |
| `…/v1/events/search?q=toronto` | 400 |
| `https://www.fatsoma.com/e/c41j6xsc/thursday-sunrise-forgives-toronto` (direct event page) | 200, 19 toronto mentions — pages still exist, just not discoverable |

The current scraper's filter `if "toronto" not in combined: continue` correctly drops every card because no card has "toronto" in its slug, title, or surrounding 300 chars. **Fatsoma is structurally undiscoverable for Toronto without an internal API key or hardcoded brand-page slugs.** Every Thursday-branded Fatsoma event (e.g. "Thursday | Sunrise Forgives | Toronto") is also on `getthursday.com/toronto/`, which the new Thursday scraper covers — so deprecating Fatsoma loses no real coverage.

Reproduce:
```bash
curl -sS "https://www.fatsoma.com/discover?category-id=292067f6-677e-4af9-9196-1211e04d3039" \
  -A "Mozilla/5.0" | grep -c -i toronto   # → 0
```

### Cause C — 4 stale `source=Thursday` rows in `events.json` on main

All dated 2026-01-30; no code on `main` produces this source. They appear to be a one-shot manual import months ago. Will not be auto-overwritten by the new scraper because `generate_event_id(title, date_iso, source)` keys on date — different date → different ID → coexists with stale row.

Verify:
```bash
git show origin/main:events.json | python -c "
import json,sys
evs=json.load(sys.stdin)
for e in evs:
  if (e.get('source') or '')=='Thursday':
    print(e.get('title'),'|',e.get('date'),'|',e.get('id'))
"
```

Stale IDs to remove (verify against live `events.json` before deleting — IDs are content-derived):
- "Thursday | Track & Field (2 Events In 1) | Toronto" — 2026-01-30
- "Thursday | Bangarang (LGBTQ+) | Toronto" — 2026-01-30
- "Thursday | National Bowling | VALENTINE'S SPECIAL | Toronto" — 2026-01-30
- "Thursday | Isabelle's | Toronto" — 2026-01-30

---

## PR 1 — Add Thursday scraper + deprecate Fatsoma

**Goal:** get dating events flowing to findtorontoevents.ca via the daily scrape workflow.

### Branch setup
```bash
git fetch origin
git checkout -b fix/thursday-scraper-and-deprecate-fatsoma origin/main
git cherry-pick 9ba3e6a74b 17ca2c4309
```

> The third commit on `feature/add-thursday-scraper` (`db60b18fba` — CFL/OLG/sports_odds.php) is unrelated to dating events and **must not** be in this PR. Leave it for PR 2.

### Edit: `tools/scrapers/unified_scraper.py`

Locate the active scraper list (around line 161 after the cherry-pick) and remove `FatsomaScraper()` while leaving the `from .fatsoma_scraper import FatsomaScraper` import in place so the file remains importable for anyone who wants to revive it.

Replace this block:
```python
            # Fatsoma Toronto dating events (global platform, filtered to Toronto)
            FatsomaScraper(),

            # Thursday dating events (getthursday.com/toronto/)
            GetThursdayScraper(),
```

with:
```python
            # Fatsoma Toronto dating events — DEPRECATED 2026-04-24.
            # Fatsoma's discover page (/discover?category-id=…) and public API
            # (api.fatsoma.com/v1/events) no longer expose any Toronto events;
            # location params are ignored and only UK cards are returned.
            # Direct event-detail pages still exist but are not discoverable.
            # All Thursday-branded events on Fatsoma are mirrored on
            # getthursday.com/toronto/ which is covered by GetThursdayScraper
            # below. Re-enable only after a working Toronto-filtered endpoint
            # is identified. See docs/THURSDAY_FATSOMA_FIX_PLAN_2026_04_24.md.
            # FatsomaScraper(),

            # Thursday dating events (getthursday.com/toronto/)
            GetThursdayScraper(),
```

(Do not delete `tools/scrapers/fatsoma_scraper.py` — keep the implementation as a reference for whoever revives it.)

### Verify locally before pushing
```bash
# Imports compile
python -c "import sys; sys.path.insert(0,'tools'); from scrapers.unified_scraper import UnifiedTorontoScraper; print('imports OK')"

# Thursday scraper actually returns events (network call — should print ~10 events)
python tools/scrapers/thursday_scraper.py
```

### Push + PR
```bash
git push -u origin fix/thursday-scraper-and-deprecate-fatsoma

gh pr create --base main --title "fix: add Thursday dating scraper, deprecate Fatsoma (UK-only discover)" --body "$(cat <<'EOF'
## Summary
- Adds `GetThursdayScraper` and wires it into the daily scrape pipeline so dating events from getthursday.com/toronto/ flow to findtorontoevents.ca.
- Deprecates `FatsomaScraper` from the active scraper list. Fatsoma's `/discover` page and `api.fatsoma.com/v1/events` no longer expose Toronto events on any tested endpoint or location filter (verified 2026-04-24). Scraper has been silently returning 0 Toronto events. All Thursday-branded Fatsoma events are mirrored on getthursday.com which is now covered.

## Why
Investigation in `docs/THURSDAY_FATSOMA_FIX_PLAN_2026_04_24.md`. `events.json` on main currently has 0 Fatsoma events and 4 stale Thursday rows from January.

## Test plan
- [ ] `python -c "from tools.scrapers.unified_scraper import UnifiedTorontoScraper"` succeeds
- [ ] `python tools/scrapers/thursday_scraper.py` returns ≥6 current events
- [ ] After merge, next scheduled `scrape-events.yml` run completes successfully
- [ ] After that run, `events.json` contains ≥6 events with `source=Thursday` dated ≥2026-04-25

## Out of scope
- Stale 2026-01-30 Thursday rows cleanup → follow-up PR (PR 3 in plan doc)
- CFL scraper / OLG line checker / sports_odds.php fix on `feature/add-thursday-scraper` → separate PR (PR 2 in plan doc)
EOF
)"
```

### Post-merge verification
After the next scheduled run of `scrape-events.yml` (12:00 UTC daily) or after a manual `gh workflow run scrape-events.yml`:
```bash
gh run list --workflow=scrape-events.yml --branch main --limit 3
git fetch origin
git show origin/main:events.json | python -c "
import json,sys
evs=json.load(sys.stdin)
thursday=[e for e in evs if (e.get('source') or '')=='Thursday']
print(f'Thursday events: {len(thursday)}')
for e in sorted(thursday, key=lambda x:x.get('date','')):
  print(' ', e['date'][:10], '|', e['title'])
"
```
Expect: ~10 events with dates spanning 2026-04-25 through 2026-07-23, **plus** the 4 stale 2026-01-30 rows still present (cleaned up in PR 3).

---

## PR 2 — CFL scraper + OLG line checker (optional, unrelated to dating events)

Commit `db60b18fba` already exists on `feature/add-thursday-scraper`. To ship it independently:

```bash
git fetch origin
git checkout -b feat/cfl-scraper-olg-checker origin/main
git cherry-pick db60b18fba
git push -u origin feat/cfl-scraper-olg-checker
gh pr create --base main --title "feat: CFL scraper + OLG line checker + duplicate-key fix" \
  --body "Cherry-picked from feature/add-thursday-scraper. See commit message for details."
```

Files touched (all sports-betting, no overlap with PR 1):
- `live-monitor/cfl_odds_scraper.py` (new)
- `live-monitor/olg_line_checker.py` (new)
- `live-monitor/api/sports_odds.php` (DELETE-on-zero-events bug fix)
- `.github/workflows/sports-betting-refresh.yml` (CFL wiring)
- `updates/2026-04-24-sports-data-sources-integration.md` (new)

This PR is independent of PR 1; can be opened in either order. **Skip if not requested by owner.**

---

## PR 3 — Delete 4 stale 2026-01-30 Thursday rows

**Do not start until PR 1 is merged AND one scheduled scrape has run successfully** (otherwise the cleanup commit will conflict with the auto-commit from `scrape-events.yml`).

```bash
git fetch origin
git pull --rebase origin main
git checkout -b chore/cleanup-stale-thursday-rows origin/main
```

Run this script to do the deletion (verify titles/IDs against live `events.json` first — content-derived IDs may have shifted if the file was rewritten):

```bash
python - <<'PY'
import json
from pathlib import Path

STALE_TITLES = {
    "Thursday | Track & Field (2 Events In 1) | Toronto",
    "Thursday | Bangarang (LGBTQ+) | Toronto",
    "Thursday | National Bowling | VALENTINE’S SPECIAL | Toronto",
    "Thursday | Isabelle’s | Toronto",
}
STALE_DATE_PREFIX = "2026-01-30"

for path in ("events.json", "next/events.json"):
    p = Path(path)
    if not p.exists():
        continue
    data = json.loads(p.read_text(encoding="utf-8"))
    events = data if isinstance(data, list) else data.get("events", [])
    before = len(events)
    kept = [
        e for e in events
        if not (
            (e.get("source") or "") == "Thursday"
            and e.get("title") in STALE_TITLES
            and (e.get("date") or "").startswith(STALE_DATE_PREFIX)
        )
    ]
    removed = before - len(kept)
    if isinstance(data, list):
        out = kept
    else:
        data["events"] = kept
        out = data
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{path}: removed {removed} stale rows ({before} -> {len(kept)})")
PY
```

Sanity check:
```bash
python -c "
import json
evs=json.load(open('events.json',encoding='utf-8'))
stale=[e for e in evs if (e.get('source') or '')=='Thursday' and (e.get('date') or '').startswith('2026-01-30')]
print('Remaining stale Thursday rows:', len(stale))
"
# expect: 0
```

Commit + PR:
```bash
git add events.json next/events.json
git commit -m "chore: remove 4 stale Thursday rows dated 2026-01-30 from events.json

These rows were a one-time import from before the Thursday scraper
existed on main. The new scraper (PR #<n>) generates current rows
with different IDs and does not displace these. See
docs/THURSDAY_FATSOMA_FIX_PLAN_2026_04_24.md."

git pull --rebase origin main   # MANDATORY per CLAUDE.md
git push -u origin chore/cleanup-stale-thursday-rows
gh pr create --base main --title "chore: remove 4 stale Thursday rows from events.json" \
  --body "Follow-up to Thursday scraper PR. See docs/THURSDAY_FATSOMA_FIX_PLAN_2026_04_24.md PR 3."
```

If the rebase shows conflicts on `events.json`, the daily scrape ran between fetch and push — re-run the cleanup script against the freshly-pulled file and re-commit.

---

## Risks & things to watch

1. **`events.json` is auto-committed daily.** Any branch that touches it will eventually conflict. PR 3 must be done in a single fetch→edit→push cycle, ideally right after a successful daily scrape commit (lowest collision window).
2. **Counter sync.** Recent commit `8f44dedcaa` (sync events counter with visible card count after overlay filter) means the homepage counter reflects **filtered** rows. Adding ~10 Thursday events should bump the counter by ~10; if it doesn't, check `live-monitor`/dashboard filter logic, not the scraper.
3. **The `wire-up rule` in CLAUDE.md** is satisfied: `GetThursdayScraper` is invoked in `unified_scraper.py:scrapers` list, which feeds `tools/scrape_and_sync_events.py` — production pick/sync path. ✓
4. **Don't run dashboard generators locally** (CLAUDE.md). Only `py_compile` and the standalone `python tools/scrapers/thursday_scraper.py` test from PR 1's verification steps.
5. **Peer coordination** (CLAUDE.md): on first turn of executing this plan, run `mcp__agent-bus__bus_send` with a one-line summary so other Claude instances don't double-PR. Investigation already announced on the bus 2026-04-24.

---

## Files changed by this plan (cumulative)

| File | PR | Change |
|---|---|---|
| `tools/scrapers/thursday_scraper.py` | 1 | new (+397) |
| `tools/scrapers/unified_scraper.py` | 1 | +5 lines (Thursday wiring), edit Fatsoma block to comment-out + reason |
| `tools/scrapers/fatsoma_scraper.py` | 1 | unchanged (kept as deprecated reference) |
| `updates/2026-04-24-add-thursday-dating-scraper.md` | 1 | new (+140) |
| `live-monitor/cfl_odds_scraper.py` | 2 | new |
| `live-monitor/olg_line_checker.py` | 2 | new |
| `live-monitor/api/sports_odds.php` | 2 | bug fix |
| `.github/workflows/sports-betting-refresh.yml` | 2 | CFL wiring |
| `updates/2026-04-24-sports-data-sources-integration.md` | 2 | new |
| `events.json`, `next/events.json` | 3 | -4 stale rows each |

## Out of scope (explicitly not touched)

- All other modified files in current working tree (`audit_trail/quality_gates.py`, `battleground_quality_filter.py`, `bundle_baby_system.py`, `discord_bundle_baby.py`, `live-monitor/api/sports_*.php` apart from `sports_odds.php`, `live-monitor/sports-betting.html`, `playwright.config.ts`, dashboard tests, etc.)
- All untracked debug/inspection files in current working tree (`tools/inspect_*.js`, `tools/debug_main_path.js`, `playwright_*.log`, `tmp/*`, `EVENTS_COUNTER_SYNC_FIX.md`)
- `FATSOMA.MD` (prior analysis — leave for now; this plan supersedes it)
