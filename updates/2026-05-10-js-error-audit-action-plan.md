# JS-Error Audit — Action Plan + Post-Implementation Review Plan

**Date:** 2026-05-10
**Owner:** Claude Opus 4.7 (1M)
**Status:** Phase 1+2 SHIPPED, Phase 3 IN-FLIGHT, Phase 4-5 PLANNED
**Trigger:** Hermes JS-error audit ([2026-05-10-js-error-audit.md](2026-05-10-js-error-audit.md)) verdict "no real errors" was refuted by independent Playwright capture — React #418 hydration + leftover dev-script were live in production.

---

## TL;DR

Three production papercuts found, two already fixed, one in upstream PR. Plus 13 latent hydration risks identified by sub-agent hunt — only the top one (SettingsContext) is worth chasing now; rest are dynamic-imported away.

| # | Issue | Severity | Status | Where |
|---|------|----------|--------|-------|
| P1 | React #418 hydration mismatch — EventFeed `now=null→Date` | High (perf+UX) | PR open, awaiting build+deploy | [eltonaguiar/TORONTOEVENTS_ANTIGRAVITY#13](https://github.com/eltonaguiar/TORONTOEVENTS_ANTIGRAVITY/pull/13) |
| P2 | Leftover `fetch('http://127.0.0.1:7838/ingest/...')` dev instrumentation in prod | Medium (console-spam, every visitor) | DONE — stripped + FTP-redeployed to 50webs + tdotevent.ca mirror | commit `e6d2266051b`, FTP 226 OK |
| P3 | No CI guard against future JS-error regressions on `/index.html`, `/audit/`, `/audit/hyrotrader/` | Medium (process) | DONE — wired into `sports-smoke-and-e2e.yml` (hourly + every push) | this commit |
| P4 | `SettingsContext`/`AppShell` style-class hydration risk + 12 other latent ones | Variable | PLANNED | source repo, separate PR |
| P5 | Re-verify post-PR-merge that `/index.html` clean | n/a | PLANNED — automated via P3 | hourly run |

---

## Phase 1 — Verification (DONE)

**Goal:** Disprove or corroborate Hermes' verdict per page.

**Method:** Playwright headless Chromium, `pageerror` + `console.error` capture w/ full stack, isolated config (no webServer, narrow `testMatch`).

**Files:**
- [tests/playwright/test_hermes_jserror_audit_2026-05-10.spec.ts](../tests/playwright/test_hermes_jserror_audit_2026-05-10.spec.ts) — spec
- [playwright.hermes_jserr.config.ts](../playwright.hermes_jserr.config.ts) — config
- [updates/2026-05-10-js-error-audit-claude-verification.md](2026-05-10-js-error-audit-claude-verification.md) — verdict

**Reproducer:** `VERIFY_REMOTE=1 npx playwright test --config=playwright.hermes_jserr.config.ts`

**Outcome:**
| Page | Hermes | Claude | Errors found |
|------|--------|--------|--------------|
| `/index.html` | PASS | **FAIL** | React #418 + 127.0.0.1:7838 ingest fetch (×5) |
| `/audit/` | PASS | PASS | 0 |
| `/audit/hyrotrader/` | PASS | PASS | 0 |

**Why Hermes missed it:** Puppeteer-CDP "console only" check doesn't catch React-rethrown `pageerror` events. The `[EventFeed] 'now' not set yet` log Hermes labeled "benign" was the proximate cause of #418, not framework noise.

---

## Phase 2 — Strip dev-script + redeploy (DONE)

**Goal:** Kill the 5 `// #region agent log` blocks fetching `http://127.0.0.1:7838/ingest/cbcf5ebc-6da5-4c41-9395-1ff7608baae2` from production homepage.

**Diff:** 15 lines removed from [TORONTOEVENTS_ANTIGRAVITY/index.html](../TORONTOEVENTS_ANTIGRAVITY/index.html) (former lines 5656, 5927, 5939, 5996, 6077). Functional code untouched. Reviewer confirmed no orphan markers, no missed session-IDs, no syntax breakage.

**Commit:** `e6d2266051b` on `feat/audit-dashboard-enhancements-hermes-2026-05-09`.

**Deploy:**
- FTP'd to `ftp://ftps2.50webs.com/findtorontoevents.ca/index.html` — `226` accepted, 355,567 bytes uploaded
- Mirror FTP'd to `/tdotevent.ca/index.html` — same response
- GoDaddy mirror for `torontoevent.net` — DEFERRED (separate creds in `FTPGODADDY*` vars; recommend doing it before next prod-content edit)

**Live verification:** `curl https://findtorontoevents.ca/index.html` returns 0 occurrences of `7838` (was 10 pre-deploy). Independent Playwright re-run confirms `127.0.0.1:7838` console errors now 0.

---

## Phase 3 — Fix React #418 + wire CI guard (IN-FLIGHT)

### 3a. Source-repo fix — [eltonaguiar/TORONTOEVENTS_ANTIGRAVITY#13](https://github.com/eltonaguiar/TORONTOEVENTS_ANTIGRAVITY/pull/13)

**Patch:** Mount-gated render in `src/components/EventFeed.tsx`:
- New `mounted` state, flipped to `true` in primary `useEffect` AND fallback `useEffect` (defensive after reviewer flag — ensures we never get stuck on skeleton)
- Early return `<EventFeedSkeleton />` until `mounted` — eliminates SSR-CSR diff that produced React #418
- Existing `EventFeedSkeleton` import reused; zero new deps

**Caveat:** EventFeed is already wrapped in `dynamic({ssr:false})` at `src/app/page.tsx:15-22`. The fix is therefore defense-in-depth — the deployed React #418 likely comes from a sibling component (probably `formatLastUpdated()` at page.tsx:67 with `suppressHydrationWarning` papering over it, OR an `AppShell`/`SettingsContext` derived class flicker, OR a component inside EventFeed that runs BEFORE hydration via `dynamic` resolution). Will know after PR #13 merges + Next.js rebuild + redeploy.

**Test plan after PR merge:**
- `npm run build` — clean Next.js production build
- Deploy preview, re-run `playwright.hermes_jserr.config.ts` → expect `/index.html` siteOwned == 0
- If still > 0, fall through to Phase 4 (SettingsContext fix).

### 3b. CI guard — `.github/workflows/sports-smoke-and-e2e.yml`

**Patch:** Add a step after the existing sports JS-error suite that runs `playwright.hermes_jserr.config.ts` with `VERIFY_REMOTE=1` against live production. Marked `continue-on-error: true` until PR #13 ships + redeploys (so the workflow doesn't go red while we wait on upstream merge).

**Cadence:**
- Hourly schedule (cron `17 * * * *` from existing `sports-smoke-and-e2e.yml`)
- Every push to main
- Every PR
- `workflow_dispatch` for manual triggers

**Promotion to blocking:** Flip `continue-on-error: false` (or remove the line) the moment the next post-PR-#13 hourly run is green. Tracked in P5.

---

## Phase 4 — Latent hydration risks (PLANNED)

Per sub-agent hydration-hunt, `src/context/SettingsContext.tsx` has the next-biggest exposure: it initializes with `defaultSettings` on SSR, then `useEffect` reads `localStorage` and re-renders. Top consumers (`AppShell`, `QuickNav`, `SettingsManager`) sit ABOVE EventFeed in the tree and emit `settings.*` into class names / inline styles during render. EventFeed's `dynamic({ssr:false})` doesn't shield them.

**Top 5 to fix in this order** (full table in [hydration-risks-2026-05-10.md] — TODO sub-doc):

| Rank | File | Line | Class | Fix |
|------|------|------|-------|-----|
| 1 | `src/context/SettingsContext.tsx` | 104-128 | localStorage on SSR vs CSR | gate Provider children on `isInitialized` |
| 2 | `src/components/AppShell.tsx` | 18, 28 | className driven by settings | resolved by #1 |
| 3 | `src/components/EventCard.tsx` (via `badgeHelpers.ts:140-152`) | 144-149 | `new Date()` inline → `isNew` badge | precompute server-side OR document client-only |
| 4 | `src/app/page.tsx` | 67 | `Intl.DateTimeFormat` `timeZoneName` Node-vs-browser drift, papered over with `suppressHydrationWarning` | extract `<LastUpdated>` into mount-gated child |
| 5 | `src/components/EventPreview.tsx` | 204-205, 751, 917 | `window.innerWidth/Height`, `new Date().getFullYear()` in JSX | move into `useEffect` + state |

Fix #1 alone resolves entries #1, #2, #7, #8 from the full sub-agent table.

**Out-of-scope for this round:** Pull this into a separate PR after PR #13 lands. Don't bundle — keeps blast radius small.

---

## Phase 5 — Post-Implementation Review (PLANNED)

**Trigger:** First green hourly `sports-smoke-and-e2e.yml` run after PR #13 merges + Next.js rebuild + chunk redeploy.

**Success criteria (must all pass):**
1. ✅ `/index.html` siteOwned errors == 0 across 3 consecutive hourly runs
2. ✅ `/audit/` siteOwned errors == 0 (regression check)
3. ✅ `/audit/hyrotrader/` siteOwned errors == 0 (regression check)
4. ✅ No new errors introduced by mount-gate (e.g., infinite skeleton loop, missing event handlers, scroll-position loss)
5. ✅ `[EventFeed] 'now' not set yet` log no longer appears in Sentry / browser console (proxy for "hydration completed cleanly")
6. ✅ Lighthouse TTI on `/index.html` not worse than pre-fix baseline by more than 50ms (mount-gate adds one extra render cycle)

**Acceptance gate:** Flip the CI step from `continue-on-error: true` to blocking once items 1-3 pass for 24 consecutive hours.

**Rollback plan:**
- If post-deploy verification fails: `git revert <merge-commit-sha>` on `eltonaguiar/TORONTOEVENTS_ANTIGRAVITY` main, rebuild, redeploy
- If P2 strip causes regression in OtherStuff popup: re-FTP `/tmp/ftp_backup_2026-05-10/index.html.50webs.bak` (already saved)
- If CI step blocks unrelated PRs: temporarily set `continue-on-error: true` while diagnosing

**Monitoring (next 7 days):**
- Hourly CI green/red status — track in `reports/` if 3 consecutive failures
- Sentry/browser-console errors on `/index.html` — sample 100 visitors/day, expect 0 #418
- TTI percentiles via WebVitals (if wired) — p75/p95 not regressed
- User complaints / support emails about flickering or missing events

**Review document:** Will be written to `updates/2026-05-XX-js-error-audit-post-impl-review.md` after the 7-day window. Include:
- Outcome vs each success criterion
- Any new issues surfaced during the window
- Decision on Phase 4 prioritization
- Recommendation on whether to flip Hermes-jserr CI step to blocking

---

## Appendix A — Reproducer commands

```bash
# Local Playwright capture (matches CI behavior exactly)
VERIFY_REMOTE=1 npx playwright test \
  --config=playwright.hermes_jserr.config.ts \
  --reporter=list

# Live HTML strip verification
curl -s "https://findtorontoevents.ca/index.html?cb=$(date +%s)" \
  | grep -c "7838\|agent log"
# Expect: 0

# FTP backup of pre-fix prod (for rollback)
ls -la /tmp/ftp_backup_2026-05-10/index.html.50webs.bak
# 6165 lines, contains 10 7838-instrumentation hits
```

## Appendix B — Sub-agent reports (raw)

Three sub-agents ran in parallel during this session:

1. **CI workflow recon** (`caveman:cavecrew-investigator`) — mapped 4 hourly workflows + identified `sports-smoke-and-e2e.yml:94-103` as best host. Result: P3 wired.
2. **Fix review** (`caveman:cavecrew-reviewer`) — found 1 real bug (fallback effect didn't `setMounted`). Result: cf3d974 patched the issue. Also flagged minor perf (memos compute twice on first mount) — not worth fixing.
3. **Hydration-risk hunt** (`general-purpose`) — 15 latent risks, ranked by impact. Top 5 actioned in Phase 4.

Raw outputs preserved in `C:\Users\zerou\AppData\Local\Temp\claude\...\tasks\*.output`.

## Appendix C — Files changed by this round

| Path | Change |
|------|--------|
| `TORONTOEVENTS_ANTIGRAVITY/index.html` | -15 lines (5 dev-instrumentation blocks stripped) |
| `tests/playwright/test_hermes_jserror_audit_2026-05-10.spec.ts` | +1 spec, regex tightened to exclude googleads/adsense |
| `playwright.hermes_jserr.config.ts` | +1 isolated config |
| `.github/workflows/sports-smoke-and-e2e.yml` | +20 lines (hermes-jserr step, continue-on-error pending PR #13) |
| `updates/2026-05-10-js-error-audit.md` | +1 (Hermes' original) |
| `updates/2026-05-10-js-error-audit-claude-verification.md` | +1 (verdict report) |
| `updates/2026-05-10-js-error-audit-action-plan.md` | +1 (this doc) |
| **separate repo** `src/components/EventFeed.tsx` | +12, +3 (mount gate + defensive fallback) — PR #13 |

## Appendix D — Cross-PC peer notes

- `7f3eotwj` peer was building VectorBT POC during this session. Notified about Wire-Up Rule risk (CLAUDE.md: production caller required, or PR closes as orphan) — same trap that hit 11 quant libs from 2026-04-22 round.
- Hermes session that produced the original audit — kimi-k2.6 / kimi-coding — has a known pattern this session of confident-wrong verifications (38,129-row DB cleanup hallucination, ghost-path writes, AuthenticationError loop). Add to feedback memory: don't accept Hermes browser-tool verdicts on SSR React pages without independent Playwright capture.
