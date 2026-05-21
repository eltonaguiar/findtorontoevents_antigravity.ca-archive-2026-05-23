# Audit Dashboard GHA Run Optimization Review (2026-05-21)

## Executive summary

**Unified Audit Dashboard** (`audit-dashboard.yml`) failed on every scheduled run from ~07:30 UTC through 01:43 UTC due to `UnboundLocalError: pnl_pct` in `universal_pick_resolver.py` (F-1 cap block outside `if result:`). Fix **`bd2014c20be`** is on `main`; manual dispatch run **26202177578** passed **Resolve active picks** at ~03:00 UTC.

This session adds: **pymysql install before resolver**, **empty valid `stock_picks.json`**, **HTML skip guard in resolver**, **goldmine collector `curl -fsS` + JSON validation**.

---

## Related workflows

| Workflow file | Display name | Trigger | Touches `/audit` deploy |
|---------------|--------------|---------|-------------------------|
| `audit-dashboard.yml` | Unified Audit Dashboard | cron `:10`, `workflow_dispatch` | **Yes** — generator + FTP 3 sites |
| `audit-hourly-update.yml` | Audit Hourly Update | hourly | Partial — lighter refresh |
| `audit-frontend-manifest.yml` | Audit Frontend Manifest | daily + path push | Template/manifest only |
| `audit-drift-telemetry.yml` | (drift telemetry) | 6h cron | Read-only drift |
| `audit-impact-tracker.yml` | Audit Impact Tracker | schedule | Analytics |
| `db-freshness-guardian.yml` | DB Freshness Guardian | hourly | No deploy — DB gate |
| `db-freshness-check.yml` | DB Freshness Check | schedule | No deploy |
| `cross-db-audit.yml` | Cross-DB Strategy Consistency Audit | daily | No deploy |
| `cross-db-consistency.yml` | Cross-DB Consistency | push paths | No deploy |
| `kimi-goldmine-collector.yml` | KIMI Goldmine Data Collection | 2h cron | Feeds `data/goldmine/*` → dashboard |
| `deploy-alpha-dashboard.yml` | Deploy Alpha Engine Dashboard | path push (stale) | Separate alpha UI |
| `deploy-riseoftheclaw.yml` | Deploy Rise of the Claw Dashboard | schedule | GH Pages `/audit/` mirror |
| `mysql-stale-picks-resolver.yml` | MySQL Stale Picks Resolver | schedule | Resolver overlap |
| `paper-trading.yml` | Paper Trading | schedule | `paper_trade_mysql_writer` overlap |
| `hyro-bridge-regen.yml` / `hyro-daily.yml` | Hyro bridge | schedule | Hyro JSON on `/audit` |
| `quant-auditor-fast-pr.yml` | Quant Auditor Fast PR | PR paths | CI on generator changes |
| `growth-stock-screener-daily.yml` | Growth Stock Screener | daily | `growth_stock_picks.json` |

**Push-trigger paths** for generator/resolver (from grep): `quant-auditor-fast-pr.yml`, `audit-frontend-manifest.yml`, `audit-drift-telemetry.yml`, `cross-db-audit.yml`, `cross-db-consistency.yml`, plus the inventory in `AGENTS.md` for `audit-dashboard.yml` (push trigger removed 2026-05-19 — cron + dispatch only).

### Last run status (2026-05-21 ~03:25 UTC)

| Workflow | Last status |
|----------|-------------|
| Unified Audit Dashboard | `pending` / in_progress (dispatch 26202177578, 26202182804) — resolver step **passed** post-bd2014c20be |
| DB Freshness Guardian | `success` (26203283526) |
| Cross-DB Strategy Consistency Audit | `success` (26147648761, daily) |
| KIMI Goldmine Data Collection | `in_progress` (26203169210) |
| Audit Hourly Update | `success` (26199771242) |
| Audit Frontend Manifest | `success` (push-triggered on path change) |

---

## Prior run failures

### Last 3 failed scheduled runs (Unified Audit Dashboard)

| Run ID | Started (UTC) | Duration | Failed step | Root cause |
|--------|---------------|----------|-------------|------------|
| 26199614362 | 2026-05-21 01:17 | 31m55s | Resolve active picks | `UnboundLocalError: pnl_pct` at line 1019 — F-1 cap ran when `check_tp_sl()` returned `None` |
| 26196346964 | 2026-05-20 23:39 | 33m4s | Resolve active picks | Same |
| 26194211601 | 2026-05-20 22:42 | 31m28s | Resolve active picks | Same |

**Log excerpt (26199614362):**

```text
if pnl_pct is not None:
   ^^^^^^^
UnboundLocalError: cannot access local variable 'pnl_pct' where it is not associated with a value
```

**Fix already on main:** `bd2014c20be` — `fix(resolver): guard F-1 pnl_pct cap inside check_tp_sl hit branch` (also `18d125eacc2` stack). Doc: `updates/2026-05-21-audit-dashboard-stale-resolver-unboundlocal.md`.

### Run 26202177578 (workflow_dispatch, post-fix)

- **Status at investigation:** in progress (~43 min), past resolver + paper trade sync + stock prices.
- **Confirms:** resolver regression fixed on current `main`.

### Secondary stale-data contributors (not blocking resolver)

1. **`data/goldmine/stock_picks.json`** — Apache HTML 404 body (`Object not found!`) committed; breaks JSON parse / feed health. Fixed to `{"consensus_picks":[]}`.
2. **`kimi-goldmine-collector.yml`** — `curl -s` silently saved HTML on 404. Fixed with `curl -fsS` + inline JSON validator + empty fallbacks.
3. **Long cron backlog** — 15+ consecutive failures left `/audit` banner stale; next successful FTP deploy from a full green run still required.

---

## Fixes applied (this session)

| # | Change | File(s) |
|---|--------|---------|
| 1 | `pip install pymysql -q` **before** resolver (no `\|\| true`) | `.github/workflows/audit-dashboard.yml` |
| 2 | Replace corrupt HTML with valid empty JSON | `data/goldmine/stock_picks.json` |
| 3 | `_load_json_source()` skips HTML/invalid JSON with warning | `audit_trail/universal_pick_resolver.py` |
| 4 | Goldmine collector: `curl -fsS`, empty fallback, JSON validate | `.github/workflows/kimi-goldmine-collector.yml` |

**Not changed:** `dashboard_generator` (do not run locally per charter). **Already on main:** pnl_pct fix `bd2014c20be`.

---

## Verification

```bash
python3 -c "import py_compile; py_compile.compile('audit_trail/universal_pick_resolver.py', doraise=True)"
python3 -c "import yaml; yaml.safe_load(open('.github/workflows/audit-dashboard.yml'))"
```

Watch dispatch runs 26202177578 / 26202182804 through **Commit updated data** + **Deploy to all 3 FTP sites** for live `/audit` freshness.

---

## Recommendations

1. After next green **Unified Audit Dashboard** run, confirm `https://findtorontoevents.ca/audit/` `dashboard_data.json` `generated_at` advances.
2. Restore `findstocks/.../consolidated_picks.php` on server or keep empty `consensus_picks` until API returns JSON.
3. Consider workflow alert when >2 consecutive resolver failures (actions-failure-guardian already logs DEGRADED).
