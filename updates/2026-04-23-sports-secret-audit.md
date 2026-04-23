# Secret-exposure audit — sports failover branches / `main` (2026-04-23)

## Scope

- `live-monitor/api/db_config.php` and workflow-generated config patterns  
- Grep for `THE_ODDS`, `ODDS_API`, 32+ hex substrings in `live-monitor/` and `.github/workflows/`

## Findings

1. **Deploy workflow** ([`torontoevent-deploy-live-monitor.yml`](../.github/workflows/torontoevent-deploy-live-monitor.yml)) — **no longer embeds** a literal primary Odds API key; both `THE_ODDS_API_KEY` and `ODDS_API_IO_KEY` are passed from **GitHub Actions secrets** into the generated `db_config.php` on **both** deploy targets. Good.

2. **Committed `db_config.php`** in the repo (local dev / fallback) still contains a **hex-formatted** `$THE_ODDS_API_KEY` assignment. This predates the workflow change and **may match** historical git history. **Action:** rotate the key at the-odds-api if exposure is a concern; production FTP deploy **overwrites** this file from CI when the workflow runs.

3. **PR branches (historical):** `git grep` on `origin/main` for odds-related symbols is limited to expected PHP consumers + the workflow. No new accidental paste of `ODDS_API_IO_KEY` literal values in app code on `main` beyond `db_config.php` and variable **names** in `sports_odds.php` (reads from `db_config`).

4. **Runtime note (not a key leak):** `sports_failover_proxy.php` (from #342) uses **null coalescing `??`**, **short array `[]`**, and **closures** in places — these require **PHP 5.4+** (closures) and **PHP 7+** (`??`). If any live-monitor host is still **PHP 5.2** per [php-server-environment](../../.cursor/rules/php-server-environment.mdc), that endpoint will **not parse** until the runtime is upgraded or the file is rewritten for 5.2. **Verify** the PHP version on torontoevent.net / 50webs for `live-monitor/api/`.

## Verdict

- **No additional secret strings** to strip from the workflow YAML on current `main`.  
- **Rotate** legacy committed key in `db_config.php` on next credential rotation.  
- **Confirm** production PHP version vs `sports_failover_proxy.php` language level.
