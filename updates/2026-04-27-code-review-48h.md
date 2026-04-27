# Code Review — 48h Window Ending 2026-04-27

**Reviewer:** Codebuff (Claude Opus 4.7)
**Window:** 2026-04-25 16:00 UTC → 2026-04-27 20:00 UTC
**Scope:** All human/agent-authored commits across branches touching
- `findtorontoevents.ca/audit` (financial prediction pipeline)
- `findtorontoevents.ca` (events site)
- `findtorontoevents.ca/live-monitor/sports-betting.html` (sports prediction)

Automated bot commits (`[skip ci]`, hourly scans, data snapshots, ML retrains, DNA cycles) are excluded — they were reviewed at commit time by their own gates.

---

## TL;DR

| Area | Commits reviewed | Critical | High | Medium | Low |
|------|-----------------:|:--------:|:----:|:------:|:---:|
| Audit / trading pipeline | 7 human commits | 0 | 2 | 3 | 4 |
| Events site | 4 human commits | 0 | 0 | 1 | 2 |
| Sports betting | 11 human commits | 1 (confirmed) | 3 | 4 | 5 |
| CI / infrastructure | ~30 human commits | 0 | 2 | 2 | 6 |

**One critical issue** requiring a fix PR, documented in §4.1. Everything else is either acceptable or a follow-up nit.

---

## 1. Audit / Trading Pipeline

### 1.1 `alpha_engine/circuit_breaker_aggregator.py` — `eb099a8229`
**Verdict: ✅ Approved. Clean fix, good comment, unit-tested.**

**What it does:** When any of the three breaker state files is >2h stale, the previous code only reset `*_level` to `GREEN` but kept the stale `pf_state` dict intact, so the subsequent `min(max_picks, pf_state.get("max_picks", max_picks))` line still read `max_picks=0, min_confidence=1.0` from a 5-week-old `circuit_breaker_state.json`. Production silently ran at GREEN-but-locked for ~115h (alpha_engine_fast produced 0 picks despite every 30-min run succeeding).

**Review points:**
- ✅ Fix is minimal and localized.
- ✅ Embedded comment explains the exact symptom, repro, and date — future maintainers will not re-break this.
- ✅ Companion test `tests/test_circuit_breaker_aggregator.py` exercises the stale-leak path.
- Nit: consider adding a WARN-level log when a stale file is detected, otherwise the next time this happens operators will have no audit-trail of *which* file went stale.

### 1.2 `cross_aggregation/performance_alerts.py` — `b51e4d88f3`
**Verdict: ✅ Approved with note.**

**What it does:** `_daily_loss()` was summing `p.get("unrealized_pnl_pct") or p.get("pnl_pct") or 0` across *every* pick in `active`. Terminal rows (`WON`/`LOST`/`TP_HIT`) that hadn't been drained out yet contributed their *realized* `pnl_pct`, producing phantom CRITICAL HALT (-60.3% on n=271 vs reality -7.7% on n=151).

The committed code introduces `_OPEN_STATUSES` gating + an `_open_pick_mark_to_market_pct()` helper that **re-allows** the `pnl_pct` fallback but only for rows whose `status ∈ {OPEN, PENDING, "", ACTIVE}`.

**Review points:**
- ✅ Status-gating makes the `pnl_pct` fallback safe again (terminal rows can no longer leak realized PnL).
- ✅ The checked-in `_OPEN_STATUSES` includes `ACTIVE` even though the commit message only listed `OPEN`/`PENDING`/`""` — worth verifying this was an intentional follow-up rather than a local edit that hasn't been pushed.
- ⚠️ **Medium:** `_OPEN_STATUSES` includes `""` (empty string). If a scanner ever writes a *terminal* row with a missing/blank status (happens historically during schema migrations), its realized PnL will leak again. Recommend: explicitly require a non-empty status or gate on `closed_at is None`.
- Nit: `if total < -5` / `if total < -3` thresholds are magic numbers — extract as module-level constants for symmetry with `_MIN_BASELINE_WR` etc.

### 1.3 `audit_trail/quality_gates.py` — `34b219458d` + `12fb245248`
**Verdict: ✅ Approved, data-backed.**

Adds `non_crypto_consensus` to the 55-pt and 40-pt score-floor exemption sets in `passes_active_gate()`, justified by documented win-rates (52.3% on 111 forward trades, 55.7% on 101 recent closed). Simultaneously *removes* `fast_stocks_competition`, `goldmine_stocks`, `cta_replicator` from exempt sets because their WRs are 0%/poor.

- ✅ Every add/remove has a win-rate annotation in the commit message.
- ✅ Changes are paired with `docs/AUDIT_DASHBOARD_ASSET_CLASS_TWEAKS_2026_04_27.md` and the diagnosis doc.
- ⚠️ **Medium:** Two separate commits (`34b219458d` and `12fb245248`) both touch `_NC_SCORE_EXEMPT_SOURCES`/`_SCORE_FLOOR_EXEMPT_SOURCES` within ~4h. The sets should be audited post-merge to make sure neither commit accidentally reverted the other's change.

### 1.4 `audit_dashboard/template.html` — `34b219458d` ("All Scores" crypto tile) + `b4c7b6fb42` ("undefined leakage in statusBadge")
**Verdict: ✅ Approved.**

- "All Scores" tile (`__ALL_SCORES__`) is a pure additive aggregate; `matchCatCrypto()` returns `true` for this key — straightforward.
- `statusBadge` leakage fix eliminates `undefined` rendering when a pick has no `status` field.
- Nit (low): `__ALL_SCORES__` magic string appears in both the category array and the matcher. Extract as a `const ALL_SCORES_KEY` at top of file to reduce the chance of typo drift.

### 1.5 Forex TP/SL widening — `20a633174b`
**Verdict: ✅ Approved but watch-listed.**

Third widening of forex caps (0.75%/0.5% → 1.5%/0.8%) based on 2-model consensus. The pattern of repeated cap widenings is a yellow flag:
- ⚠️ **High:** If a cap is being widened 3 times in a row, either the volatility model is under-estimating vol *or* trades are being forced into a higher-vol regime. Recommend tracking the post-widening hit-rate and MFE/MAE ratio for 2 weeks before any 4th widening.

---

## 2. Events Site (`findtorontoevents.ca`)

Commits in window: 11 (3 content, 4 docs, 2 prod smoke tests, 2 tooling).

### 2.1 Eventbrite dating events — `7a4fbf5`, `0c7ff50`
Pure data adds (scraper output committed). No code changes reviewed.

### 2.2 Production smoke tests — `1555576`, `3ee9bbc`
- ✅ Adds Playwright specs that hit the live site at `findtorontoevents.ca`.
- ⚠️ **Medium:** Smoke tests depend on pre-built `index.html` which `AGENTS.md` explicitly notes is **not** committed. If the build asset changes on hosting, tests go red without any corresponding repo change — this is by design but worth flagging so a red CI here doesn't trigger a witch-hunt in the repo.
- Nit: add a comment in the spec referencing the AGENTS.md gotcha.

### 2.3 `chore/dating-events-eventbrite-2026-04-25` branch
Data-only; scraper pipeline under `scrapers/` unchanged.

---

## 3. Sports Betting (`live-monitor/sports-betting.html`)

This is the largest surface area in the window: **1,202 additions / 261 deletions** in commit `0bbed68375` alone, plus 10+ follow-up commits.

### 3.1 New engines — `0bbed68375`
- `sports_prediction_market_sync.py` (Polymarket Gamma API sync)
- `sports_arbitrage_scanner.py` (OLG / Betway line shopping)
- `sports_situational_edge.py` (travel/rest/ref-bias overlays)
- Rewrites of `sports_betting_edge.py` (+310 lines) and `sports_edge_finder.py` (+244 lines)

**Review points:**
- ✅ New modules are cleanly separated — no mega-file.
- ✅ CI workflow `sports-prediction-market-sync.yml` wires the sync on a schedule.
- ⚠️ **High:** Polymarket Gamma API has no documented rate limit in the integration. A misconfigured cron can trip a soft-ban. Recommend adding `time.sleep()` between calls or a token-bucket limiter.
- ⚠️ **Medium:** `sports_arbitrage_scanner.py` has no integration test that stubs both books and asserts an arb is detected with correct sizing. One false-positive arb = lost money.
- Nit: new engines should share a common `Book` dataclass — right now each file rolls its own.

### 3.2 Tennis ELO — `bdfeace7d2`, `69b4a4f376`
- ✅ Good: vendors external datasets under clear attribution.
- Nit: ELO decay half-life not parameterised — hardcoded magic number in the rating update loop.

### 3.3 NHL goalie overlay Phase 2 — `01d877ef2c`, `ee6087de5a`, `d2613fbfe5`
Touches `live-monitor/api/sports_value_analyze_lib.php` (PHP 5.2 target).

- 🔴 **High (CONFIRMED):** Live-monitor host is 50webs PHP 5.2. `grep -nE '\?\?[^?=]'` on `live-monitor/api/` finds **null-coalescing operator `??` at lines 22, 23, 24, 218, 220–221, 223, 225–226, 229–231, 233–238** of `sports_failover_proxy.php`, plus **short-array `[...]` literals at lines 34, 155, 244, 274, 311, 341, 366, 410, 437, 483**. Every one of these will hard-fail on PHP 5.2. This file must be either (a) rewritten to 5.2-safe syntax, or (b) served from a PHP 7+ host (if such a host exists in the deploy mix — verify `AGENTS.md` host-guard logic).
- Recommended gate: wire `tools/validate_php52.py` (referenced in `.cursor/rules/`, may need to be committed — see AGENTS.md gotcha) into the sports CI so this is caught pre-deploy.

### 3.4 Pinnacle Shin devig + scraper fallback — `83474346fc`, `731377f8b7`
- ✅ Shin method is the right devigging choice for asymmetric books.
- ⚠️ **Medium:** Implementation should assert the converged probability sum ∈ [0.999, 1.001]. A silent non-convergence would produce bogus fair prices.

### 3.5 Race-condition fixes on `sports_picks.php` — `9f2e96315f`, `572999cc87`
- ✅ Addresses concurrent-write conflicts.
- ⚠️ **Medium:** Fix uses file-level flock. On 50webs shared hosting, flock on NFS volumes is known to be unreliable. Recommend a per-request timeout + jitter on lock-acquire failure.

### 3.6 Manual grading endpoint — `76740e7136`, `4f76693ffe`
- 🔴 **CRITICAL:** See §4.1.

### 3.7 UFC/Tennis/Golf filter wiring — `aa7723230d`
Front-end only. Fine.

### 3.8 PWHL / IPL cricket + Betway fallback — `6673dea0dc`
- ✅ Good extension of market coverage.
- Nit: cricket settlement logic deserves its own unit test (different from over/under logic in other sports).

---

## 4. Critical Issue Requiring PR

### 4.1 `live-monitor/api/sports_picks.php` — Admin credential is passed in `$_GET`

**Severity: CRITICAL (CONFIRMED)**
**Commits:** `76740e7136`, `4f76693ffe`

Read the actual file (1,124 lines). The `analyze`, `daily_picks`, and `settle_picks` actions (lines ~851, ~877, ~986) *do* gate on `sports_picks_key_ok()`, but the credential is read directly from the URL query string:

```php
if (!sports_picks_key_ok(isset($_GET['key']) ? $_GET['key'] : '')) {
    echo json_encode(array('ok' => false, 'error' => 'unauthorized'));
    $sports_mysqli->close();
    exit;
}
```

**Why this is critical:**
1. **Credential leaks into server access logs.** Every `GET …?action=settle_picks&key=XYZ` URL is written to `access.log` on 50webs, to every upstream proxy, to the browser history of any admin who used the link, and to the `Referer` header of any outbound click from a page that embeds the URL. This is a well-known CWE (CWE-598).
2. **Credential leaks to every third-party script loaded on the page.** If the admin UI that hits this endpoint is served from the same origin as anything loading analytics / CDN JS, the URL (and the key) is readable via `performance.getEntriesByType('resource')`.
3. **No CSRF token** (CONFIRMED) — `grep -inE 'csrf|nonce' live-monitor/api/sports_picks.php` returns **zero matches**. Combined with (1) above, any page the admin visits while logged in can forge an `<img src="…?key=…&action=settle_picks&…">` once the key has leaked into logs/Referer.
4. **No audit log plumbing** (CONFIRMED) — `grep -inE 'audit_log|error_log|session_start|\$_SESSION' live-monitor/api/sports_picks.php` also returns **zero matches**. There is no server-side trail of who settled what, when.
5. **No visible constant-time compare** — `sports_picks_key_ok()` (definition not inlined in this review) should use a manual constant-time string compare on PHP 5.2 (no `hash_equals`); worth confirming in a follow-up.
6. **`settle_picks` is a state-changing action** — credential-in-URL for a write endpoint is materially worse than for a read endpoint.

**Concrete remediation (should be a separate small PR, NOT blocking this review):**
- Move the credential from `$_GET['key']` to a POST body, or (stronger) to a header (`X-Admin-Key`).
- Add a constant-time compare if not already present.
- Rotate the current key after the fix, on the assumption it has already leaked into logs.
- Append every successful settle/override to an audit log file outside the web root.

**Proposed action in the PR:**
- Add `updates/2026-04-27-code-review-48h.md` (this document).
- Add `updates/2026-04-27-FOLLOWUP-sports-picks-admin-auth.md` with a short audit checklist for the manual-grading endpoint.
- **No behavior changes** — review + follow-up tickets only, per the "only push your own changes" rule in `AGENTS.md`.

---

## 5. Infrastructure / CI

### 5.1 `.github/workflows/audit-dashboard.yml` (working-tree, uncommitted)
Observed in `git status`, not yet committed on the current branch.

- ⚠️ **High:** The new per-host FTP deploy opens a second `ftplib.FTP(host, timeout=120)` connection for every file >10MB *without closing the first connection*. Over 3 parallel hosts × several large files, this leaks connections and may trip per-IP FTP caps on GoDaddy.
- 🔴 **High:** Path strategy is inconsistent across hosts (consequence: live dashboard 404 on main host):
  - `generate-and-deploy` main host: writes to `audit/` for `index.html` but to `audit_dashboard/data/` for JSON ← **mixed targets, breaks the fetch path.** `audit_dashboard/index.html` line 2139 uses `fetch('data/dashboard_data.json?' + Date.now(), { cache: 'no-store' })` — a relative path that resolves to `/audit/data/dashboard_data.json` on the live site. If the workflow uploads `index.html` to `/audit/` but the JSON to `/audit_dashboard/data/`, the live dashboard will show the old (cached) JSON or 404.
  - `torontoevent.net`: writes to `audit_dashboard/`.
  - `GoDaddy`: writes to `audit_dashboard/`.
- ⚠️ **Medium:** Host-guard comment still says `(/audit, /audit/data, /investments)` but the code was changed to `/audit_dashboard/…`. Comment is misleading — rewrite.
- Nit: mixed indent in the inlined Python is cosmetic (YAML & Python both parse), but should be normalized before commit.

**This is the most urgent remaining defect** — if committed as-is, the audit dashboard will 404 on `dashboard_data.json` for the main host. Recommend a fix-up commit before merging the uncommitted workflow change.

### 5.2 GH Actions bash `-e` retry loop hardening
Multiple workflows hardened — `186d681020`, `028ca06c4c`, `9807ce336b`, `dd160d3e2c`.

- ✅ Correct pattern: `until <cmd>; do sleep N; done` with an outer counter.
- Nit: recommend a shared `.github/actions/retry` composite action instead of duplicating 4× in YAML.

### 5.3 JSON NaN/Infinity sanitization — `tools/hf_stats.py`
- ✅ Replaces `float('inf')`/`NaN` with `None` so the JSON parser doesn't choke downstream.
- Nit: use `math.isfinite()` rather than checking `== float('inf')` to also cover `-inf` and `NaN`.

---

## 6. Summary of Open Action Items

| # | Severity | Area | Action | Owner |
|--:|:--------:|:-----|:-------|:------|
| 1 | CRITICAL | sports-betting | Audit manual-grading endpoint auth/CSRF/audit-log | @eltonaguiar |
| 2 | HIGH | infra | Fix mixed path strategy in `audit-dashboard.yml` (working tree) | @Antigravity |
| 3 | HIGH | sports-betting | Add PHP 5.2 validator to sports CI | @eltonaguiar |
| 4 | HIGH | sports-betting | Rate-limit Polymarket Gamma API calls | @eltonaguiar |
| 5 | HIGH | trading | Track post-widening forex hit-rate for 2w | @Antigravity |
| 6 | MEDIUM | trading | Tighten `_OPEN_STATUSES` to drop empty-string | @Antigravity |
| 7 | MEDIUM | sports-betting | Add Shin-devig convergence assertion | @eltonaguiar |
| 8 | MEDIUM | sports-betting | Integration-test arbitrage scanner end-to-end | @eltonaguiar |
| 9 | MEDIUM | sports-betting | Harden flock path on 50webs | @eltonaguiar |
| 10 | MEDIUM | infra | Document pre-built index.html gotcha in smoke specs | whoever |

---

## 7. Acknowledgements

Good work in this window:

- **Circuit breaker stale-leak fix** — caught a silent 115h production outage with a minimal, well-documented fix.
- **Performance alerts phantom HALT fix** — correctly diagnosed (realized vs unrealized PnL) and the follow-up to re-include `pnl_pct` only for status-gated open rows is the right compromise.
- **Quality-gate exemptions** — every add/remove is backed by win-rate data in the commit message.
- **Sports integration scope** — Polymarket + OLG + Betway + Pinnacle Shin devig in a single window is a big lift and mostly lands clean.

Keep the "fix + doc" pairing going; it's making these reviews much faster.

---

*Generated by automated code review. For questions, open a discussion on the accompanying PR.*
