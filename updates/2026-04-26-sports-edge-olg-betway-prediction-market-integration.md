# Sports edge: OLG, Betway, and prediction-market integration

## What was broken

- OLG ProLine+ and Betway scrapers already existed, but the live page did not show whether those sources were actually feeding the next 48h odds funnel.
- `sports_picks.php` could read `sports_prediction_market_signals.json`, but the refresh workflow never pushed fresh Polymarket sports signals to the live server, so prediction-market confirmations were usually inactive.
- OLG/ProLine+ was recognized as a Canadian book in pick scoring, but not in the raw odds Canadian flag or paper auto-place whitelist.
- The live cards could carry prediction-market fields from the API, but there was no visible badge or source coverage summary in `sports-betting.html`.

## What changed

- Added `sports_picks.php?action=inject_prediction_market_signals` for authenticated JSON uploads from the prediction-market bridge. The endpoint writes a capped, sanitized signal file to `live-monitor/backfill/sports_prediction_market_signals.json`.
- Updated `prediction_market_agents/sports_prediction_market_bridge.py` with `--inject-api`, `--inject-url`, and `--key` so the workflow can fetch Polymarket sports markets and publish the compact signal payload to production.
- Wired the bridge into `.github/workflows/sports-betting-refresh.yml` after the OLG/Betway scraper steps and before daily picks.
- Added source coverage to `sports_picks.php?action=today`: next-48h events, devig-eligible events, OLG rows, Betway rows, top books, and prediction-market signal metadata.
- Updated `sports-betting.html` with a source-edge panel and per-pick prediction-market badge.
- Added OLG/ProLine+ aliases to `sports_odds.php` Canadian-book detection and `sports_bets.php` paper auto-place whitelist.

## Edge methodology encoded

- Use OLG and Betway as additive Ontario/Canada line-shopping sources, not as a guarantee of value.
- Use Polymarket as a crowd-probability confirmation layer when the market matches a game by team names.
- Keep EV as the primary ranking signal: high win probability is not enough unless the offered odds beat the modeled or consensus probability.
- Keep CLV and devig eligibility visible as process-quality checks; source coverage tells us whether the model had enough independent books to trust the edge.

## Research sources checked

- OLG PROLINE+: https://www.olg.ca/en/sports/prolineplus.html
- Betway Canada: https://betway.com/en-ca/
- Polymarket market-data docs: https://docs.polymarket.com/market-data/overview
- Polymarket sports markets: https://polymarket.com/sports
- OLG responsible gambling / PlaySmart references: https://www.olg.ca/en/legal/responsible-gambling-policy.html
- Sports betting market-efficiency research: https://journals.sagepub.com/doi/10.1177/15270025231204997
- Positive-EV sports betting model research: https://arxiv.org/abs/1910.08858

## Verification

- `python -m py_compile prediction_market_agents/sports_prediction_market_bridge.py`
- `python prediction_market_agents/sports_prediction_market_bridge.py --no-save-json` returned `{"ok": true, "count": 18, "injected": null}`
- `git diff --check`
- PHP CLI was not available in this workspace, so `php -l` could not be run.
- Manual API shape review: `sports_picks.php?action=today` now returns `source_coverage` and prediction-market metadata under `summary`.

No real-money wagering is automated; this remains a paper/research monitor.
