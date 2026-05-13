# Leap Crypto top16-250 scraper synthesis — 2026-05-13

## Headline

**231 / 235 profile pages scraped, 0 / 231 produced usable parsed data.** The
HTML capture itself worked (~192 KB per profile, valid `<title>`, no
Cloudflare challenge markers). The CSS-selector parser in
`tools/scrape_leap_top250_profiles.py::parse_profile / parse_ideas / parse_scripts`
is stale — TradingView migrated to hash-suffixed CSS modules
(`buttonContent-_b0ghPff`, `content-D4RPB3ZC`, …) and the legacy
`tv-user-profile__*` / `tv-widget-idea__*` selectors no longer match.

Net: every JSON row in `reports/data/leap_profiles_parsed/*.json` shows
`status: "ok"` with `ideas_count: 0`, `scripts_count: 0`, empty
`profile.socials`, empty `stats`. The raw HTML is intact and re-parsable — no
need to re-scrape.

## Numbers

| Metric | Value |
|---|---|
| Target slice (leaderboard rank 16-250) | 235 traders |
| Parsed JSONs on disk | 231 |
| Status `ok` | 230 |
| Status `partial` | 1 |
| With non-empty `ideas` list | **0** |
| With non-empty `scripts` list | **0** |
| With non-empty `profile.socials` | **0** |
| Total ideas captured | 0 |
| Total scripts captured | 0 |

### Missing profiles (4)

| Rank | Username | Reason |
|---|---|---|
| 80 | gtricardo | No parsed JSON — likely scraper failure |
| 86 | Setindex2014 | No parsed JSON |
| 186 | LupinT2T_Market_Masters_Gang | No parsed JSON |
| 199 | ijtan_ | No parsed JSON |

## Evidence

Inspection of `reports/data/leap_profiles_html/MarketMaverick007/profile.html`
(rank 16, +161.93 % / +$161,930):

- 192,367 bytes — clearly real page content, not a 4xx/5xx stub
- `<title>MarketMaverick007 — Trading Ideas and Scripts — TradingView</title>`
- `<body class="">` — no anti-bot class injected
- No `cf-challenge-running`, no `__NEXT_DATA__`, no `window.__INITIAL_STATE__`
- Class-name probe: every functional class is hash-suffixed
  (`content-FujgyDpN`, `buttonContent-_b0ghPff`, `middle-RDCgMoEQ`,
  `title-RDCgMoEQ`, …). Only legacy `tv-header__*` classes survive in the
  global chrome, none in the profile body.
- Inline `application/json` blocks are present — these are the new data
  surface.

## Recommended next step (single PR, ~150-300 lines)

Rewrite the three `parse_*` functions in `tools/scrape_leap_top250_profiles.py`
to extract data from the inline JSON, not CSS. Two parallel paths to try:

1. **JSON-LD blocks** — TV embeds `<script type="application/ld+json">`
   payloads for the profile schema. Easiest extraction.
2. **Hydration JSON** — locate the largest `application/json` block (usually
   serialized SSR state) and walk its tree for `ideas`, `scripts`, `bio`,
   `socials`. Pattern is similar to Next.js `__NEXT_DATA__` but with a
   different mount point.

Both can be implemented without re-scraping: the 231 raw HTML files in
`reports/data/leap_profiles_html/` already contain the data. A
`--parse-only` mode that walks existing HTML on disk would re-emit the
parsed JSON in minutes vs the 30+ hour scraper cycle.

## What we DID confirm

- StealthyFetcher (camoufox + Cloudflare solver) + proxy pool reliably
  bypasses TradingView's WAF at the 1-by-1 cadence the user mandated
  (2026-05-13). 231 / 235 success rate over a single contiguous run is
  better than the alternatives audited earlier in the session.
- The 4 missing usernames are not a systematic pattern (ranks 80, 86, 186,
  199 spread across the slice) — likely transient WAF blips and re-runnable.
- Leaderboard top-of-slice (post rank-15) is still ridiculously strong:
  rank 16 MarketMaverick007 +161.93 %, rank 25 yeudaa111 +135.67 %. The
  follow-up parser PR is worth doing.

## Action items

1. Open follow-up PR retitled `feat(leap-scraper): JSON-driven parser
   replacing dead tv-* selectors` against the existing parsed-JSON output
   path. Re-process the 231 cached HTMLs first to validate before retrying
   the network leg.
2. Re-scrape just the 4 missing ranks (80, 86, 186, 199) after the parser
   PR lands.
3. After both, re-run leaderboard-style WR / PnL aggregation across the
   slice. The 1-by-1 cadence means the next full pass takes 30+ hours;
   prefer the parse-only mode for iteration.

## Refs

- Source-of-truth leaderboard: `reports/data/leap_top250_leaderboard_2026-05-13.json`
- Raw HTML cache: `reports/data/leap_profiles_html/<username>/{profile,ideas,scripts}.html`
- Stale parsed JSON: `reports/data/leap_profiles_parsed/<username>.json`
- Scraper: `tools/scrape_leap_top250_profiles.py`
- Earlier session notes: `agent_shared_memory.json` (Leap account
  re-entry decision, scraper start, etc.)
